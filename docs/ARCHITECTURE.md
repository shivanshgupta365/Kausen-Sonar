# SONAR architecture, local 0.2

Kausen source -> existing kausen-sonar personal plugin -> stdio MCP and CLI. No changes to MIND/CREW.

- sonar.py preserves legacy bounded source and metadata tools.
- context_index.py indexes explicit relevant files by canonical repository identity and content hash, outside repositories.
- adapters.py wraps local FFmpeg, whisper.cpp, optional Silero ONNX and JiWER; external replay is absent.
- protocols.py separates documented provider variants and rejects unsupported envelopes.
- capture.py owns bounded copies in a nonwaiting queue; the consumer encrypts append-only records. collector.py is an explicit synthetic process; capture.mjs supplies a dormant metadata observer for Node.
- bundles.py validates supplied contracts, hashes, identity, paths, coverage and retention. Encrypted content remains local.
- investigate.py groups attempt/stream/turn evidence, ranks narrow hypotheses, and provides synthetic state and mock payload replay.
- reporting.py validates diagnosis.schema.json and produces the prompt-11 report structure.
- cases.py persists review state and derived search index in repository-private SQLite; approved synthetic proof and controls precede reuse. Historical causal verification is unavailable.
- evaluate.py keeps labels outside engine input, with grouped fixtures and explicit metric denominators. Eight cases are a regression harness, not generalization evidence.
- pbm.py exposes proposed diagnostic programs and fail-closed preparation using the canonical shared quarantine implementation. No weight executor, promotion, downloads or MIND API invented.

Deployment is not part of this change. There is no active background capture, service connection or production inference. User-facing MCP emits minimized results; private-content import/audio stays CLI-only with scoped authorization.

## 0.2.1 additions

- boundary_capture.mjs is the exact owned-copy Node adapter; inherited-pipe backpressure is handled by drainToCollector outside the media path. The executing profile is local synthetic only.
- finalization.py reconciles versioned producer closes, identities, sequences and boundary counts; collector emits complete only for supported accounting. It never infers delivery from client submission.
- retention.py maintains an explicit file lineage registry outside repositories, with reviewed deletion plans, pre-deletion tombstones and read-time expiry/revocation checks. Unregistered copies are outside its deletion claim.
- boundary_rules.py adds typed measured-event predicates for audio, context, setup/capacity, reconnect, output and post-call cases. scenario_matrix.py generates hashed synthetic bundles and holds labels outside the diagnostic input. Paired controls and missing-evidence variants are validated through the importer.
- experiments.py executes bounded, pinned-input paired mock replays. dataset.py exports approved typed patterns only after the same shared quarantine gate plus saved corpus/output-scoped policy. It never executes a weight trainer. The holdout declaration is harness isolation, not independently blinded validation.
