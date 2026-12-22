# Contract scope
These schemas and templates are **proposed SONAR v1 integration contracts**, not an official provider protocol or a verified existing SONAR/MIND API. Codex should adapt/migrate them deliberately to the actual codebase.

- `event.schema.json`: bounded normalized technical event; original permitted payloads remain referenced artifacts.
- `bundle.schema.json`: call/revision/provenance, artifacts and explicit A–E coverage.
- `diagnosis.schema.json`: scoped observations, cause status, evidence and real engine attribution.
- `verified_case.schema.json`: review/permission gates for a learning candidate.
- `config.example.yaml`: all external and host-changing operations denied; not an authorization record.
- `diagnostic_program.example.yaml`: proposed PBM-facing task specification; runtime capability initially unverified.

JSON Schema enforces shape and some gates, not real authorization, consent, truthful evidence or secure filesystem access. Implement those checks in policy/validation code. Verify artifact hashes/paths, source revisions, event IDs, tenant/call boundaries, evidence attribution, sensitive-field policy, clock domains and numeric-confidence calibration.

`training_eligible` in the case schema means approved for the documented dataset task; it does not authorize a training job. Holdout records must never be used as gradient/retrieval inputs. A reviewed inconclusive incident can eventually be eligible for an evidence-sufficiency task, but not a confirmed root-cause target.

A diagnostic event with `attributes` is not permission to put private text into model context. Actual raw content is stored and exposed only under the relevant policy. Use synthetic examples to test, not to claim the original customer call was diagnosed.
