# Kausen Sonar

![Kausen Sonar — Local voice diagnostics](assets/brand/sonar-banner.png)

**Local voice diagnostics, evidence capture, and deterministic replay.**

Sonar 0.2.1 brings its Python engine, Node capture adapters, CLI, MCP plugin,
contracts, synthetic tests, and benchmark records together in one repository.
It investigates explicitly supplied evidence and reports what is observed,
what is missing, and which hypotheses still need testing.

Extracted from [Kausen](https://github.com/shivanshgupta365/Kausen) with the
existing `kausen-sonar@personal` identity. It works without MIND or CREW.
The older standalone 0.1.1 implementation remains on its
[preservation branch](https://github.com/shivanshgupta365/Kausen/tree/codex/sonar-standalone-recovered).
See [source provenance and publication checks](docs/PUBLICATION.md).

## What is included

![Concept illustration of a continuous audio waveform crossing distinct evidence boundaries](assets/brand/sonar-concept.png)

*Concept artwork for correlated voice evidence; not a measured signal or pipeline diagram.*

- Bounded Python and Node capture adapters, encrypted local spooling, and
  producer-close coverage checks.
- Correlated evidence bundles, deterministic diagnosis, and local mock replay.
- Reviewed case memory, retention and revocation, and gated dataset preparation.
- Optional local FFmpeg, whisper.cpp, ONNX VAD, and JiWER adapters.
- A CLI, stdio MCP tools, and the existing personal plugin installer.
- Synthetic evaluation across 36 scenarios, controls, and missing-evidence cases.

No provider calls, remote audio processing, background capture, model training,
or production activation is enabled by installation. Synthetic checks do not
establish real-call accuracy; [current limits](docs/STATUS.md) remain explicit.

```mermaid
flowchart LR
    A[Authorized local evidence] --> B[Identity and integrity checks]
    B --> C[Correlated evidence bundle]
    C --> D[Deterministic diagnosis]
    C --> E[Local mock replay]
    D --> F[Evidence-linked report]
    E --> F
    F --> G[Human-reviewed case memory]
```

## Quick start

Use Python 3.11+ and Node.js 22+. The tested platform is macOS; subprocess
audio adapters require macOS `sandbox-exec`. Optional model files and media
binaries are not bundled or downloaded automatically.

```sh
git clone https://github.com/shivanshgupta365/Kausen-Sonar.git
cd Kausen-Sonar
python3 -m venv .venv
.venv/bin/python -m pip install -r requirements.lock
.venv/bin/python src/cli.py doctor
.venv/bin/python src/cli.py diagnose tests/fixtures/synthetic_event_only
.venv/bin/python src/cli.py replay tests/fixtures/synthetic_event_only
.venv/bin/python src/cli.py benchmark
.venv/bin/python src/cli.py pbm-status
.venv/bin/python -m unittest discover -s tests -v
node --test tests/capture.test.mjs tests/boundary_capture.test.mjs
```

The supplied synthetic example reproduces a partial/final commit divergence. It does not diagnose the historical CuraFamily call. For a separately authorized local private bundle use `diagnose /absolute/bundle --authorized-private`. Consent is not supplied by a flag; the invocation must be within an actual user-approved evidence scope. Imports require checksums, identity, completeness and retention metadata. Private content must already be encrypted; no encrypted content is returned through MCP.

## Verified results

On 23 December 2026, the independently packaged repository passed **47 Python
tests and 5 Node tests**. Its synthetic benchmark passed **8/8 cases**, and the
scenario matrix passed **102/102 checks across 36 scenarios**. These fixtures
do not measure real-call accuracy or model quality.

See [publication checks](docs/PUBLICATION.md),
[fresh results](audit/publication-2026-12-23/), and
[historical audit records](audit/).

## Repository layout

| Path | Contents |
|---|---|
| `src/` | Python engine, CLI/MCP entry points, Node adapters, shared quarantine policy |
| `contracts/` | Versioned schemas and examples |
| `tests/` | Synthetic fixtures and Python/Node regression tests |
| `scripts/` | Local installation, acceptance checks, and benchmarks |
| `skills/` | Personal plugin guidance |
| `docs/` | Architecture, policy, limits, and publication provenance |
| `audit/` | Historical and current synthetic evaluation records |

## Commands

Existing commands remain: `inspect REPO`, `index REPO`, `status REPO`, `analyze REPO EVENTS --call-id ID`, `audio WAV --authorized`. The generic legacy scanner is lexical and bounded; use explicit-file onboarding for a sensitive reference.

New: `report DIRECTORY --markdown`, `check-payload FILE --encoding pcm_s16le --rate 16000 --authorized`, `compare-ranges JSON`, `onboard REPO --files RELATIVE...`, `bundle DIRECTORY`, `diagnose DIRECTORY`, `replay DIRECTORY`, `probe FILE --authorized`, `decode FILE NEW_WAV --authorized`, `transcribe WAV --model LOCAL_MULTILINGUAL_BIN --authorized`, `vad WAV --disabled` or `vad WAV --model LOCAL_ONNX --authorized`, `compare REVIEWED_JSON`, `normalize PROTOCOL JSON`, `memory-add REPO BUNDLE --split development`, `memory-review REPO CASE STATE --reviewer REVIEW_REF --approval REUSE_REF`, `memory-list REPO`, `memory-delete REPO CASE`, `training-plan REPO`, `doctor`, `benchmark`, `pbm-status`.

`replay` is the synthetic event state harness. Exact local mock payload replay is `investigate.replay_payload` over decrypted local records; it preserves chunks and supports original/accelerated timing, with no provider target. The CLI exposes `replay-payload SPOOL --key-file OWNER_ONLY_KEY --boundary B --timing accelerated --authorized`; only local mock summaries are returned. Original timing is bounded to 60 seconds.

Read-only reference indexing on macOS:

```sh
.venv/bin/python scripts/reference_read.py /path/to/authorized-repository --files path/to/voice-engine.mjs
```

This child process denies writes to the reference subtree and all network access. It does not restrict the whole Codex session. The index is private under `~/.kausen-sonar/<repo-id>/`, stores hashes/line references without source text, updates changed files, and invalidates removed references. Different clones/worktrees are isolated; aliases are not inferred.

## Installation and rollback

Python 3.11+; create `.venv` with `python3 -m venv .venv`, then `.venv/bin/python -m pip install -r requirements.lock`. No model weights are bundled or downloaded. FFmpeg/whisper.cpp are optional local binaries. Mac sandbox-exec is required for subprocess audio adapters; other operating systems have not been tested and fail closed for those adapters.

`python3 scripts/install.py --upgrade` updates only the SONAR entry in the existing personal marketplace to the canonical Kausen source. It preserves other entries, old distribution/cache and private data, saves a receipt under `~/.kausen-sonar/installation/`, and writes SONAR's private interpreter reference. Then `codex plugin add kausen-sonar@personal --json` uses Codex's installer. Restart/new chat is needed for the desktop to load updated tools. CLI/stdin handshake tests are not proof that an already-open desktop chat refreshed.

Rollback: restore only the previous SONAR marketplace entry recorded in the installation receipt, then reinstall that version through Codex. Do not replace the whole marketplace or reset other plugins. `codex plugin remove kausen-sonar@personal` removes installation; private evidence remains. Data deletion is separate and explicit. `memory-delete` removes a case and its derived search/history rows, not its independently retained source bundle or any model weights.

## Support and limits

Implemented locally: versioned schemas; bundle integrity/correlation/coverage checks; opt-in bounded synthetic capture; encrypted append-only spool with corruption detection; collector process; deterministic replay and competing hypotheses; optional FFmpeg/whisper.cpp/ONNX VAD/JiWER adapters; private reviewed case store; grouped evaluation harness; proposed PBM programs and training-preparation gate; 11 MCP tools.

No approved ASR/VAD model was run. The executable collector profile is local synthetic only. Exact-boundary Node-to-Python pipe integration and finalization are tested locally; server deployment, operator key custody and real host activation require their separate review. The private host patch is dormant metadata instrumentation only and remains UNAPPLIED. The eight-case compatibility benchmark and 102 checks spanning S01–S36 pass. These synthetic tests do not establish real-call accuracy. PBM program execution is deterministic fallback, not MIND inference. Actual weight execution and promotion are disabled. See SONAR_UPGRADE_PROGRESS.md and audit/ for actual results and remaining work.

## Capture and retention additions in 0.2.1

`src/boundary_capture.mjs` provides a bounded, owned-copy A–E adapter. `drainToCollector` runs separately from the media callback and sends framed records over an inherited child-process stdin pipe; it never opens a network listener. Capture is off by default. The executable profile accepts explicitly granted **local synthetic** calls only. It is not enabled in CuraFamily. The old minimal host metadata patch remains UNAPPLIED.

`src/collector.py --grant GRANT.json --key-file KEY --spool NEW_SPOOL --finalize NEW_BUNDLE` consumes records and a producer close from stdin. Use a locally generated Fernet key in an owner-only file. Do not put keys in source, arguments, manifests or MCP output. Five-boundary coverage is complete only when declared instrumentation, producer counts, sequence numbers, close identity, and retained records agree. Lost IPC, missing close, drops or corruption cannot become complete. Complete capture does not prove provider receipt or caller hearing. The adapter copies raw C messages and D input into the encrypted payload, with technical fields only in normalized events. This is the adapter contract; a separately reviewed host binding must supply the actual boundary bytes and identities.

Demonstrated exact capture across processes, without any external network:

```sh
.venv/bin/python -m unittest discover -s tests -p test_finalization.py -v
.venv/bin/python src/cli.py matrix
.venv/bin/python src/cli.py timeline tests/fixtures/synthetic_event_only
.venv/bin/python src/cli.py program first_boundary tests/fixtures/synthetic_event_only
.venv/bin/python scripts/acceptance.py
```

`experiment MANIFEST.json` runs paired, bounded synthetic state replays with one changed variable, `final_only`. Manifest keys: `version:1`, `bundle`, its `bundle_sha256`, `target:"synthetic_state_harness"`, `variable:"final_only"`, Boolean `baseline`/`candidate`, `repetitions` (1–20), `seed`, `stop_after_seconds` (0–10). Negative trials are retained. No external target is accepted.

Retention is manual and limited to registered files in an owner-only data root outside source repositories:

```text
retention-register DATA_ROOT RELATIVE_FILE --expires TIMEZONE_QUALIFIED_EXPIRY --kind artifact --parents PARENT_ID
retention-plan DATA_ROOT --revoke ARTIFACT_ID
retention-apply DATA_ROOT --revoke ARTIFACT_ID --plan-sha256 REVIEWED_PLAN_HASH
```

The plan makes no deletion. Apply tombstones the selected originals and registered descendants before deleting hash-matched files; it rejects symlinks, changed files, path escapes and stale plans. Failed deletions stay tombstoned and can be retried. Bundle loading, local media use, spool recovery and case retrieval honor registered revocation/expiry. Existing independently stored bundles must be explicitly registered; this does not claim discovery or deletion of unknown copies, secure SSD erasure, or model unlearning.

`dataset-prepare REQUEST.json --output NEW_PRIVATE_DIRECTORY --policy OWNER_ONLY_POLICY.json` requires saved approval binding the request SHA256, exact output, expiry and preparation purpose, plus every consent/rights/privacy/review/36-hour gate. Paused or held-out cases cannot export. Only bounded technical features, hashed references and approved labels are exported; derivatives are registered for revocation. It never trains. Only temporary synthetic tests have exercised an eligible export; no real corpus is currently approved.
