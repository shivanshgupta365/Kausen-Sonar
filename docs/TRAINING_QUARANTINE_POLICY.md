# Sonar training quarantine policy

The minimum hold is 36 hours (129,600 seconds). Each source capture, review,
and adjudication must independently reach this age from its recorded,
timezone-qualified timestamp. Missing, malformed, timezone-free, or future
timestamps fail closed. Expiry alone grants no permission to prepare a dataset
or train a model.

`src/quarantine_policy.py` is an unchanged copy of Kausen's shared policy at
commit `e9bb67f1fcde28d5297df94959f04c8b5a1b93dc`. `src/pbm.py` loads this
repository-local copy. A missing copy blocks eligibility; an unrelated checkout
or installed plugin cannot silently provide a replacement.

Current consent, rights, sanitization, a second privacy scan, valid lineage,
reviewed claims, scoped preparation approval, and unpaused/unrevoked policy
remain separate requirements. Training scope, case verification, approved reuse,
review references and repository scope must also agree. Holdouts cannot export.
Dataset output additionally requires an owner-only saved policy binding the
input digest, exact output directory, expiry and preparation purpose.

Do not backdate real data, inherit an older capture's age for new content, or
shorten the hold for manual runs, resumes, public data, or a different model.
Only isolated synthetic fixtures may simulate age boundaries. The current
implementation does not execute or promote model weights.
