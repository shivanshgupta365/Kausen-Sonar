# Sonar public repository — 23 December 2026

This repository packages Sonar 0.2.1 as one self-contained source tree: Python
engine and CLI, Node capture adapters, MCP plugin, contracts, tests, documentation,
and synthetic evaluation results.

## Provenance

The initial 92 Sonar files were extracted from `plugins/kausen-sonar/` at
[Kausen commit e9bb67f](https://github.com/shivanshgupta365/Kausen/commit/e9bb67f1fcde28d5297df94959f04c8b5a1b93dc).
That source was merged into Kausen main through
[pull request 1](https://github.com/shivanshgupta365/Kausen/pull/1).

The shared quarantine implementation was copied unchanged from
`plugins/kausen-crew/hooks/quarantine_policy.py` at the same revision to
`src/quarantine_policy.py`. Its SHA-256 is
`054d792a6581624b29a1ac23815f6ab972d2e8bf2e6632921b7ee4c1d2033c07`.
The Sonar loader now uses that local file and fails closed if it is missing;
it no longer depends on a parent Kausen checkout or saved user runtime path.
Two additional tests cover portability and missing-policy rejection.

README setup instructions now use this repository's clone URL and paths.
The README includes a rendered architecture diagram. No existing image assets
were present in the source. No screenshots, weights, private recordings,
training corpus, or user runtime state are included.

The older standalone Sonar 0.1.1 history remains separate on
[`codex/sonar-standalone-recovered`](https://github.com/shivanshgupta365/Kausen/tree/codex/sonar-standalone-recovered).
It was not merged into this repository. Historical audit files retain their
original dates, source paths and limitations; those paths are provenance,
not current installation instructions.

## Verification

A fresh Python 3.11 virtual environment was created and all dependencies were
installed from `requirements.lock` on macOS Apple Silicon.

| Check | Result |
|---|---|
| `.venv/bin/python -m pip check` | No broken requirements |
| `.venv/bin/python -m unittest discover -s tests -v` | 47 passed |
| `node --test tests/capture.test.mjs tests/boundary_capture.test.mjs` | 5 passed |
| `.venv/bin/python src/cli.py benchmark` | 8/8 synthetic cases passed |
| `.venv/bin/python src/cli.py matrix` | 102/102 checks across 36 scenarios passed |

Fresh [environment diagnostics](../audit/publication-2026-12-23/doctor.json),
[evaluation output](../audit/publication-2026-12-23/evaluation.json), and
[scenario results](../audit/publication-2026-12-23/scenario-matrix.json) are
versioned separately from the historical audit records.

These are synthetic and local functional checks, not independent evidence of
real-call accuracy. ONNX Runtime and approved speech-model weights were not
available; no live call, production capture, provider replay, model inference,
or training was performed. The optional adapters remain subject to those limits.
