"""Local, deterministic voice evidence inspection. No provider access or training."""
from __future__ import annotations

import hashlib
import json
import os
from pathlib import Path
import re
import subprocess
import wave
from datetime import datetime, timezone

VERSION = "0.2.1"
MAX_FILES = 2000
MAX_SOURCE_BYTES = 2_000_000
MAX_FILE_BYTES = 128_000
STAGES = ("scheduler", "telephony", "media", "asr", "inference", "tts", "post_call")
PATTERNS = {
    "vobiz": r"\bvobiz\b", "twilio": r"\btwilio\b", "sarvam": r"\bsarvam\b",
    "xai_realtime": r"\bxai\b|api\.x\.ai", "websocket": r"\bwebsocket\b|\bws\b",
    "scheduler": r"\bcron\b|\bschedul(?:e|er|ed)\b", "media": r"\bmedia.stream\b|\baudio\b",
    "asr": r"\btranscri(?:be|pt)|\basr\b|\bstt\b", "tts": r"\btts\b|\bsynthesi[sz]",
    "post_call": r"\bpost.call\b|\bcall.summary\b",
}
DENY_PARTS = {".git", "node_modules", "vendor", "dist", "build", ".venv", "venv", "coverage", "__pycache__", "recordings", "transcripts", "logs", "tests", "test", "fixtures"}
CODE_SUFFIXES = {".py", ".ts", ".tsx", ".js", ".mjs", ".cjs", ".go", ".rs", ".java", ".cs", ".json", ".toml", ".yaml", ".yml"}


class SonarError(Exception):
    def __init__(self, code: str, message: str):
        self.code, self.message = code, message
        super().__init__(message)


def _git(root: Path, *args: str) -> str | None:
    try:
        p = subprocess.run(["git", "-C", str(root), *args], capture_output=True, text=True, timeout=5, check=True)
        return p.stdout.strip()
    except (OSError, subprocess.SubprocessError):
        return None


def repo_root(path: str) -> Path:
    requested = Path(path).expanduser().resolve(strict=True)
    root = _git(requested, "rev-parse", "--show-toplevel")
    if not root:
        raise SonarError("NOT_GIT_REPO", "Path is not inside an accessible Git repository")
    return Path(root).resolve(strict=True)


def identity(root: Path) -> dict:
    remote = _git(root, "remote", "get-url", "origin")
    # Remote can contain credentials; never expose or persist it.
    repo_id = hashlib.sha256((str(root) + "\0" + (remote or "")).encode()).hexdigest()[:20]
    return {"repo_id": repo_id, "root": str(root), "revision": _git(root, "rev-parse", "HEAD"), "branch": _git(root, "branch", "--show-current")}


def _allowed(rel: Path) -> bool:
    name = rel.name.lower()
    if any(p.lower() in DENY_PARTS for p in rel.parts):
        return False
    if name.startswith(".env") or any(x in name for x in ("secret", "credential", "private", "token", "keyfile")):
        return False
    return rel.suffix.lower() in CODE_SUFFIXES and name not in {"package-lock.json", "yarn.lock", "pnpm-lock.yaml"}


def scan(root: Path) -> dict:
    tracked = _git(root, "ls-files", "--cached", "--others", "--exclude-standard", "-z")
    if tracked is None:
        raise SonarError("SCAN_FAILED", "Could not enumerate repository files")
    refs, hashes, total = [], {}, 0
    for name in tracked.split("\0"):
        if not name:
            continue
        rel = Path(name)
        if not _allowed(rel):
            continue
        path = (root / rel).resolve()
        if (root / rel).is_symlink() or not path.is_relative_to(root) or not path.is_file() or path.stat().st_size > MAX_FILE_BYTES:
            continue
        if len(hashes) >= MAX_FILES or total + path.stat().st_size > MAX_SOURCE_BYTES:
            break
        data = path.read_bytes()
        total += len(data)
        hashes[name] = hashlib.sha256(data).hexdigest()
        try:
            lines = data.decode("utf-8").splitlines()
        except UnicodeError:
            continue
        for number, line in enumerate(lines, 1):
            if len(line) > 1000:
                continue
            for component, pattern in PATTERNS.items():
                if re.search(pattern, line, re.IGNORECASE):
                    refs.append({"component": component, "path": name, "line": number})
                    if len(refs) >= 500:
                        break
            if len(refs) >= 500:
                break
    return {"files_scanned": len(hashes), "bytes_scanned": total, "file_hashes": hashes, "references": refs, "truncated": len(hashes) >= MAX_FILES or total >= MAX_SOURCE_BYTES or len(refs) >= 500}


def inspect(path: str) -> dict:
    root = repo_root(path)
    result = scan(root)
    components = sorted({r["component"] for r in result["references"]})
    return {"repository": identity(root), "components": components, "references": result["references"], "scan": {k: result[k] for k in ("files_scanned", "bytes_scanned", "truncated")}, "engine": "deterministic_static", "limitation": "Lexical matches indicate candidate components, not verified runtime flow"}


def _store_dir(repo_id: str) -> Path:
    base = Path(os.environ.get("KAUSEN_SONAR_DATA", Path.home() / ".kausen-sonar")).expanduser().resolve()
    return base / repo_id


def index(path: str) -> dict:
    root = repo_root(path)
    info = identity(root)
    scanned = scan(root)
    directory = _store_dir(info["repo_id"])
    if directory.is_relative_to(root):
        raise SonarError("UNSAFE_STORAGE", "SONAR data must be outside the host repository")
    directory.mkdir(parents=True, exist_ok=True, mode=0o700)
    target = directory / "index.json"
    previous = json.loads(target.read_text()) if target.exists() else {}
    old = previous.get("file_hashes", {})
    changed = sum(old.get(k) != v for k, v in scanned["file_hashes"].items()) + len(set(old) - set(scanned["file_hashes"]))
    payload = {"schema": 1, "repository": info, **scanned}
    import tempfile
    fd, temp = tempfile.mkstemp(dir=directory,prefix=".index-")
    with os.fdopen(fd,"w") as f: json.dump(payload,f,separators=(",", ":"))
    os.replace(temp,target)
    return {"repository": info, "changed_files": changed, "files_scanned": scanned["files_scanned"], "references": len(scanned["references"]), "storage": str(target), "source_text_stored": False}


def status(path: str) -> dict:
    root = repo_root(path)
    info = identity(root)
    target = _store_dir(info["repo_id"]) / "index.json"
    if not target.exists():
        return {"repository": info, "indexed": False}
    saved = json.loads(target.read_text())
    current = scan(root)
    return {"repository": info, "indexed": True, "stale": saved.get("file_hashes") != current["file_hashes"], "indexed_revision": saved["repository"]["revision"], "files_scanned": current["files_scanned"]}


def analyze(path: str, events: list[dict], call_id: str) -> dict:
    if not isinstance(events, list) or len(events) > 500 or not isinstance(call_id, str) or not call_id:
        raise SonarError("INVALID_INPUT", "Provide a call ID and at most 500 events")
    repo = identity(repo_root(path))
    timeline = []
    for event in events:
        if not isinstance(event, dict) or event.get("call_id") != call_id:
            continue
        stage, outcome, evidence_id = event.get("stage"), event.get("outcome"), event.get("evidence_id")
        if stage not in STAGES or outcome not in {"ok", "failed", "missing"} or not isinstance(evidence_id, str) or not evidence_id or len(evidence_id) > 100:
            raise SonarError("INVALID_EVENT", "Matching events require a known stage, outcome, and bounded evidence_id")
        timestamp = event.get("timestamp")
        if timestamp is not None:
            try:
                parsed = datetime.fromisoformat(timestamp.replace("Z", "+00:00"))
                if parsed.tzinfo is None:
                    raise ValueError("timezone required")
            except (AttributeError, ValueError):
                raise SonarError("INVALID_EVENT", "timestamp must be ISO 8601")
        timeline.append({"stage": stage, "outcome": outcome, "timestamp": timestamp, "evidence_id": evidence_id})
    timeline.sort(key=lambda e: (e["timestamp"] is None, datetime.fromisoformat(e["timestamp"].replace("Z", "+00:00")).astimezone(timezone.utc) if e["timestamp"] else datetime.max.replace(tzinfo=timezone.utc)))
    failed = [e for e in timeline if e["outcome"] == "failed"]
    if failed:
        first = failed[0]
        candidate = {"failure_boundary": first["stage"], "status": "NEEDS_MORE_EVIDENCE", "supporting_evidence": [first["evidence_id"]], "verification": f"Inspect source and provider/application events around {first['stage']}"}
        state = "NEEDS_MORE_EVIDENCE"
    else:
        candidate = None
        state = "NEEDS_MORE_EVIDENCE"
    healthy = next((e for e in reversed(timeline[:timeline.index(failed[0])] if failed else timeline) if e["outcome"] == "ok"), None)
    missing = [s for s in STAGES if s not in {e["stage"] for e in timeline}]
    return {"repository": repo, "call_id": call_id, "engine": "deterministic_trace", "evidence_kind": "supplied_metadata", "timeline": timeline, "last_confirmed_healthy": healthy, "first_observed_failure": failed[0] if failed else None, "candidate": candidate, "status": state, "unobserved_stages": missing, "request_proof": [f"Provide an event or authorized trace for {s}" for s in missing[:3]], "limitation": "A failing stage is not a confirmed root cause; timestamps may be skewed or events missing"}


def audio(path: str, authorized: bool) -> dict:
    if authorized is not True:
        raise SonarError("AUTHORIZATION_REQUIRED", "Explicit recording authorization is required")
    file = Path(path).expanduser().resolve(strict=True)
    if not file.is_file() or file.stat().st_size > 32_000_000:
        raise SonarError("INVALID_AUDIO", "Expected a WAV file up to 32 MB")
    try:
        with wave.open(str(file), "rb") as wav:
            channels, rate, width, frames = wav.getnchannels(), wav.getframerate(), wav.getsampwidth(), wav.getnframes()
            if width not in (1, 2) or channels not in (1, 2) or frames > 16_000_000:
                raise SonarError("UNSUPPORTED_AUDIO", "Only mono/stereo 8-bit or 16-bit PCM WAV is supported")
            raw = wav.readframes(frames)
    except (wave.Error, EOFError) as exc:
        raise SonarError("INVALID_AUDIO", str(exc)) from exc
    import array
    samples = array.array("h" if width == 2 else "B")
    samples.frombytes(raw)
    if width == 2 and samples.itemsize == 2 and __import__("sys").byteorder != "little":
        samples.byteswap()
    center = 0 if width == 2 else 128
    peak = max((abs(s - center) for s in samples), default=0)
    clip = sum(abs(s - center) >= (32767 if width == 2 else 127) for s in samples)
    silence = sum(abs(s - center) <= (320 if width == 2 else 1) for s in samples)
    return {"evidence_kind": "actual_audio_signal", "format": "PCM_WAV", "duration_seconds": round(frames / rate, 3), "sample_rate": rate, "channels": channels, "bit_depth": width * 8, "peak_fraction": round(peak / (32768 if width == 2 else 128), 4), "clipped_sample_fraction": round(clip / len(samples), 4) if samples else 0, "near_silent_sample_fraction": round(silence / len(samples), 4) if samples else 0, "engine": "deterministic_pcm", "limitation": "Sample statistics do not establish speech content, perceptual quality, or call causality"}
