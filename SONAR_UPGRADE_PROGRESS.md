# SONAR upgrade progress — 12 November 2026

## Scope and identity
Canonical source: `/Users/ssg/Desktop/Kausen /plugins/kausen-sonar`. Imported the existing registered 0.1.1 source; preserved identity `kausen-sonar@personal`, old source/cache and private data. Initially upgraded to 0.2.0; continued local implementation is 0.2.1. Kausen baseline branch `codex/recovered-source`, commit `9844ab24630cb79f66a82d60e8e426675fd83da2`; pre-existing uncommitted changes preserved. No commit, push, deployment, calls, external audio or weight training.

Reference verified as `CuraFamily-Health/curafamily`, root `/Users/ssg/Documents/ChatGPT/curafamily-production`, branch `codex/parallel-voice-capacity`, commit `e1e9ff493454cf38b2be786a28f4e377114d7deb`, dirty worktree. Not assumed deployed. Source inspection ran through a macOS child sandbox denying reference-subtree writes and all networking. The entire Codex session was unrestricted; no claim of session-wide enforcement. Temporary-fixture write-denial test passed after canonicalizing the macOS /var alias in the test setup.

## Milestones
| Stage | Status | Delivered and remaining |
|---|---|---|
| 02 audit | PASS / historical evidence BLOCKED | Existing source, registration, baseline four tests; source map/index for 13 selected host files. Historical raw media, events, session mapping and deployment unavailable. |
| 03 adapters | PASS for local tested paths / model runs BLOCKED | Bounded network-denied ffprobe/FFmpeg, optional whisper.cpp, optional Silero ONNX, reviewed JiWER; protocol variants. No approved ASR/VAD weights executed; alternative frameworks not integrated. |
| 04 capture | IMPLEMENTED_LOCAL / TESTED_SYNTHETIC | Exact A–E owned-copy Node adapter, inherited-pipe Python collector, encrypted spool, producer-close finalization, incomplete/crash detection, quota, retention lineage and finite shutdown. Local synthetic executable profile only; operator production binding/key custody is not activated. |
| 05 replay | TESTED_LOCAL_REPLAY | Synthetic state harness, pinned paired experiments, original/accelerated exact mock payload replay, signal/format/range checks and measured-event boundary rules; clocks, contradictions and missing evidence reduce certainty. No external replay. |
| 06 host proposal | PASS minimal UNAPPLIED proposal | Exact source-based dormant metadata diff, hashes, integration map, approval/rollback packet; two isolated Node noninterference tests. It is not an exact-content production capture patch. |
| 07 memory/evaluation | IMPLEMENTED_LOCAL / TESTED_SYNTHETIC | Persistent reviewed cases, explicit-source fingerprints, stale/revoked/holdout exclusion, descendant retention. Eight compatibility cases plus 102 checks spanning S01–S36 through hashed bundle import and temporary governance stores. Independent real-incident generalization is NOT_TESTED. |
| 08 PBM | IMPLEMENTED_LOCAL preparation / actual model API BLOCKED | Seven deterministic programs, canonical 36-hour checks, saved-policy corpus/output-scoped dataset exporter, safe numeric features, hashed references and revocation lineage. Eligible export tested only in isolated temporary synthetic fixtures. Real dataset count zero; weights untouched; no compatible evaluated voice MIND API supplied. |
| 09 CLI/MCP/install | PASS local installation / desktop refresh NOT_TESTED | Existing commands preserved, new local workflows, 11 MCP tools; private evidence CLI-only. Codex 0.163.0-alpha.10.2 installed/enabled 0.2.1. Actual installed stdio handshake, 11 tools and bundle invocation passed; runtime source/cache hashes match. Fresh desktop chat delivery not observed. |
| 10 acceptance | PASS local acceptance | 45 Python tests, 5 Node tests, 8/8 compatibility benchmark, 102/102 matrix checks spanning 36 scenarios. Mac only; no live call or production readiness claim. |
| 11 workflow | PASS local report | `report BUNDLE --markdown` uses required one-call structure; private incident report retains INCONCLUSIVE. |
| 12 live validation | BLOCKED, not authorized | No staging/production action performed. |

## Files/functionality
`src/sonar.py`, `cli.py`, `mcp.py`: retained legacy tools and new bounded local surfaces. New modules: `adapters.py`, `protocols.py`, `audio_checks.py`, `bundles.py`, `capture.py`, `capture.mjs`, `collector.py`, `context_index.py`, `investigate.py`, `reporting.py`, `cases.py`, `evaluate.py`, `pbm.py`. Scripts cover read-only reference inspection, unapplied proposal, registration/rollback, acceptance and benchmarks. Supplied schemas/config templates retained in contracts; synthetic examples isolated in tests/fixtures. Full file list is audit/changed-files.json. No private host source/media in tracked SONAR files.

## Actual commands and results
Working directory for short commands: SONAR source above.
- Baseline: `python3 -m unittest discover -s /Users/ssg/.codex/plugins/kausen-sonar/tests -v`: exit 0, 4 tests.
- `.venv/bin/python scripts/acceptance.py`: exit 0. Exact commands, exit codes and durations in audit/acceptance.json; raw local test logs acceptance-1.log through acceptance-5.log.
- `.venv/bin/python -m unittest discover -s tests -v`: exit 0, 33 tests.
- `node --test tests/capture.test.mjs` under network-denying sandbox: exit 0, 2 tests.
- `.venv/bin/python src/cli.py benchmark`: exit 0, 8/8; claim precision 3/3, abstention 5/5, cited-event validity 8/8. Tiny synthetic denominators, no generalization claim.
- `.venv/bin/python scripts/benchmark_capture.py`: exit 0, interleaved 1/5/20 synthetic producer measurements.
- `node scripts/benchmark_capture.mjs` under network denial: exit 0, 3 repetitions per 1/5/20 synthetic session and enabled/disabled mode; no dropped events. Measured hooks/event-loop/CPU/RSS; live audio latency and disk rate unavailable.
- `python3 scripts/install.py --upgrade`, `codex plugin add kausen-sonar@personal --json`, `codex plugin list --marketplace personal --json`: exit 0; one existing identity installed/enabled at 0.2.0, source points inside Kausen. Other plugin entries retained.
- `scripts/reference_read.py` and `scripts/check_reference.py` ran under host-write/network denial. All 13 selected file hashes unchanged on recheck; revision unchanged. No application scripts or dependencies executed in CuraFamily.

During development a JiWER test failed before dependency installation finished; it passed after the isolated installation. A CLI invocation from the wrong working directory failed and was corrected to its full path. The temporary-path sandbox test initially used /var rather than its canonical /private/var location; the corrected test passes. No remaining failures in the executed final suite.

Dependencies are pinned in requirements.lock. Final jsonschema 4.26.0, cryptography 46.0.5, JiWER 4.0.0; FFmpeg 8.1.2. Python 3.11.9, macOS 15.6.1 arm64, 8 GiB. No model downloaded. ONNX runtime not in the minimal environment.

## Private artifacts
`~/.kausen-sonar/8f2193508547ecaef4b8/selected-index.json`, `architecture-map.md`, `incident-report.md`, `proposals/instrumentation.UNAPPLIED.patch`, `proposals/proposal.json`, `proposals/approval-request.md`. Prompt pack extracted separately under `~/.codex/plugins/data/sonar-upgrade-pack-x_s9ccgo/`; private incident brief is not copied into source.

## Next executable steps and approvals
Run the synthetic first-use report in README. The previously outstanding local matrix, finalization, retention, exact-boundary adapter/pipe integration and broader acceptance work is now implemented and tested. The next executable local step is the complete acceptance command below, or investigation of a separately authorized evidence bundle. For real incident progress, separately supply/authorize exact deployed revision and retained local A/B/C/D/E evidence. For ASR/VAD, select licensed local multilingual model files and authorize their use; no download assumed. Applying instrumentation, staging/live capture, provider replay/calls, MIND training and model promotion each remain separately scoped actions. No approval is requested merely to run the delivered synthetic demonstration.


## Continued implementation — 0.2.1

This section supersedes the earlier 0.2.0 test counts and local gaps. Completed the authorized independent work rather than waiting for production access.

Changed/new modules: `boundary_capture.mjs`, `finalization.py`, `retention.py`, `boundary_rules.py`, `scenario_matrix.py`, `experiments.py`, `dataset.py`; extended collector/capture, bundle validation, CLI, diagnosis, media/retention gates and explicit-path case fingerprints. Updated supplied synthetic normalized events with hashes derived from their existing synthetic messages and the explicit mock application contract; raw messages preserved. Existing legacy index now uses a unique atomic temporary file.

Actual local verification:
- `.venv/bin/python scripts/acceptance.py`: PASS. 45 Python tests; 5 Node tests; eight-case compatibility benchmark; 102/102 matrix checks over all S01–S36. Detailed logs and exit codes in audit/acceptance.json and acceptance-1 through acceptance-6.log.
- Node-to-Python inherited-pipe capture: exact A/B/C/D/E bytes preserved after producer buffer mutation; encrypted originals; complete bundle import after matching close/count/sequence checks.
- Crash/slow/down/full/lost pipe controls: bounded failure; killed collector recovers retained records as incomplete; no clean close fabricated. Metadata excludes content; mismatched calls rejected; concurrent synthetic identities stay separate.
- Retention: reviewed plan hash, expiry/revocation, descendant deletion, changed-file/symlink/path-escape refusal and retryable tombstones. No actual user evidence was deleted. This only manages explicitly registered files, not unknown copies or trained weights.
- Dataset: pause and independent quarantine gates, scoped saved approval, minimal technical export and descendant revocation. Only isolated synthetic fixtures were exported and automatically removed with their temporary directories. Real dataset count remains zero; weights/training/promotion untouched.
- `.venv/bin/python src/cli.py matrix`: 25/25 claimed synthetic boundaries matched expected labels, 75/75 no-claim controls abstained, 110/110 cited event IDs existed. These small hand-authored tests are functional coverage, not calibrated or independently blinded accuracy. Gold labels/family splits are withheld from diagnostic inputs; no matrix case enters retrieval/training.
- `node scripts/benchmark_exact.mjs` under network denial: three repeats each at 1/5/20 interleaved synthetic streams, off/on; zero drops. Enabled callback hook p99 ranged 21.708–94.208 microseconds in this run. Event-loop/CPU/RSS and same synthetic audio-callback timing recorded. No predeclared performance threshold or live capacity claim.
- `.venv/bin/python scripts/benchmark_storage.py`: all 25/125/500 records recovered at 1/5/20 synthetic spool workloads; measured disk bytes/rate, CPU/RSS in audit/storage-benchmark.json. Storage is off the media callback.
- Reference recheck under enforced child write/network denial: same e1e9ff49… revision, 13/13 selected files unchanged, 57 pre-existing dirty-tree entries; same working-tree status SHA256 `17a1b0373a5595e40e68df3a123347d1b3e24e59cdc503c05863fddec25b76e4`.

Development failures corrected: macOS temporary-directory alias initially hit the deliberate symlink refusal; canonicalized the temporary fixture root. A misspelled test data-directory override created two synthetic case stores outside the temp root; identified their exact synthetic-only contents, removed only those test artifacts, corrected the override, and reran successfully. No private/customer records were read or affected. Final suites have no remaining failures.

Version 0.2.1 preserves `kausen-sonar@personal`. Installed-cache hash comparison and MCP handshake/tool invocation are recorded in audit/installed-verification.json. A fresh desktop chat loading the new version remains NOT_TESTED; an already-running server does not hot-reload Python source.

Remaining evidence/authorization boundaries: real historical deployment/audio/events; local selected ASR/VAD model files; application/deployment-specific production capture binding and key custody; applying the unchanged UNAPPLIED host metadata proposal; provider replay/live calls; independent real-case evaluation; actual MIND inference/training/promotion. Windows remains NOT_TESTED. No prompt-12 operation has run. These are not represented as implemented live capabilities.

Next executable command (from this SONAR source): `.venv/bin/python scripts/acceptance.py`. For daily use: `.venv/bin/python src/cli.py report tests/fixtures/synthetic_event_only --markdown`. No additional permission is needed for these synthetic local commands. Real/private bundles require actual scoped evidence authorization and `--authorized-private`; the flag itself is not consent.
