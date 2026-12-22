import json
import os
from pathlib import Path
import struct
import subprocess
import sys
import tempfile
import unittest
import wave

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))
from sonar import SonarError, inspect, index, status, analyze, audio

ROOT = Path(__file__).resolve().parents[1]


def git(*args):
    subprocess.run(["git", *map(str, args)], check=True, capture_output=True)


class SonarTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.old_data = os.environ.get("KAUSEN_SONAR_DATA")
        os.environ["KAUSEN_SONAR_DATA"] = str(Path(self.tmp.name) / "data")
        self.addCleanup(self.restore_env)
        self.a = Path(self.tmp.name) / "a"
        self.b = Path(self.tmp.name) / "b"
        for root, text in ((self.a, "const voice = 'Vobiz Sarvam WebSocket';\n"), (self.b, "const voice = 'Twilio xAI realtime';\n")):
            root.mkdir()
            git("init", "-q", root)
            (root / "voice.ts").write_text(text)
            (root / ".env").write_text("SARVAM_SECRET=never-index\n")

    def restore_env(self):
        if self.old_data is None: os.environ.pop("KAUSEN_SONAR_DATA", None)
        else: os.environ["KAUSEN_SONAR_DATA"] = self.old_data

    def test_two_repos_and_incremental_index(self):
        a, b = inspect(str(self.a)), inspect(str(self.b))
        self.assertIn("vobiz", a["components"])
        self.assertNotIn("vobiz", b["components"])
        self.assertIn("twilio", b["components"])
        self.assertNotIn("never-index", json.dumps(a))
        self.assertEqual(index(str(self.a))["changed_files"], 1)
        self.assertEqual(index(str(self.a))["changed_files"], 0)
        self.assertFalse(status(str(self.a))["stale"])
        self.assertFalse(status(str(self.b))["indexed"])
        (self.a / "voice.ts").write_text("const voice = 'Twilio';\n")
        self.assertTrue(status(str(self.a))["stale"])
        self.assertEqual(index(str(self.a))["changed_files"], 1)
        self.assertEqual((self.a / "voice.ts").read_text(), "const voice = 'Twilio';\n")

    def test_call_correlation_and_abstention(self):
        events = [
            {"call_id": "a", "stage": "telephony", "outcome": "failed", "timestamp": "2026-01-01T00:00:02Z", "evidence_id": "ev2"},
            {"call_id": "b", "stage": "media", "outcome": "ok", "timestamp": "2026-01-01T00:00:01Z", "evidence_id": "other"},
            {"call_id": "a", "stage": "scheduler", "outcome": "ok", "timestamp": "2026-01-01T00:00:00Z", "evidence_id": "ev1"},
        ]
        result = analyze(str(self.a), events, "a")
        self.assertEqual(result["status"], "NEEDS_MORE_EVIDENCE")
        self.assertEqual(result["last_confirmed_healthy"]["evidence_id"], "ev1")
        self.assertEqual(len(result["timeline"]), 2)
        self.assertNotIn("other", json.dumps(result))
        self.assertEqual(analyze(str(self.a), [], "a")["status"], "NEEDS_MORE_EVIDENCE")

    def test_audio_requires_authorization_and_reports_signal(self):
        path = Path(self.tmp.name) / "test.wav"
        with wave.open(str(path), "wb") as out:
            out.setnchannels(1); out.setsampwidth(2); out.setframerate(8000)
            out.writeframes(struct.pack("<8000h", *([0] * 4000 + [32767] * 4000)))
        with self.assertRaises(SonarError): audio(str(path), False)
        result = audio(str(path), True)
        self.assertEqual(result["duration_seconds"], 1)
        self.assertEqual(result["sample_rate"], 8000)
        self.assertAlmostEqual(result["clipped_sample_fraction"], 0.5)

    def test_mcp_stdio_handshake_and_tool_call(self):
        requests = [
            {"jsonrpc": "2.0", "id": 1, "method": "initialize", "params": {"protocolVersion": "2025-06-18", "capabilities": {}, "clientInfo": {"name": "test", "version": "1"}}},
            {"jsonrpc": "2.0", "method": "notifications/initialized"},
            {"jsonrpc": "2.0", "id": 2, "method": "tools/list"},
            {"jsonrpc": "2.0", "id": 3, "method": "tools/call", "params": {"name": "sonar_inspect_repo", "arguments": {"repo": str(self.a)}}},
        ]
        p = subprocess.run([sys.executable, str(ROOT / "src/mcp.py")], input="\n".join(json.dumps(r) for r in requests) + "\n", text=True, capture_output=True, check=True, timeout=10)
        replies = [json.loads(line) for line in p.stdout.splitlines()]
        self.assertEqual([r["id"] for r in replies], [1, 2, 3])
        self.assertIn("sonar_inspect_repo", [t["name"] for t in replies[1]["result"]["tools"]])
        self.assertEqual(replies[2]["result"]["structuredContent"]["repository"]["root"], str(self.a.resolve()))


if __name__ == "__main__": unittest.main()
