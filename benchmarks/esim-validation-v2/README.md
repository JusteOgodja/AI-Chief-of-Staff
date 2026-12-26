# Frozen eSIM validation fixture (v2)

18 fictional, independently constructed cases on three fictional offers, separate
from the earlier regression fixture. Manual expectations were authored by the
implementer before modifying the guard and frozen using the SHA-256 manifests
alongside these files. This is not independent human annotation or a
representative sample of real supplier mail. The first real model run must be
reported even if it fails; tuning against this fixture makes it regression data.

It covers confirmed terms, provisional changes, disputed terms, historical
quotes, mixed messages, equivalent units, ancillary fees and cancellations.
No real email, organization or credentials are included. No model is trained
on this fixture.

Run `python -m scripts.evaluate_esim_review_holdout --fixture benchmarks/esim-validation-v2 --check-fixture`
to check the frozen expectations and inputs; then run the same command with
`--ollama qwen2.5-coder:3b` instead of `--check-fixture` for the real local model.
Generated SQLite databases and reports stay outside version control.
