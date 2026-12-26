# Guarded local eSIM intake evaluation — 26 December 2026

## Scope and method

A bounded worker polls an approved local inbox, extracts structured supplier
observations, validates exact authored evidence and semantics, and logs changes,
uncertain interpretations or provider failures without contacting a real
mailbox or mutating an external catalog. The existing dashboard is analytical;
the worker is the autonomous intake component. This is **not** an autonomous
production catalog updater or an authenticated email service.

The December 21 run on a 12-message fictional fixture showed unsafe false
observations and transitions. It became regression material. The v2 fixture
contains 18 different synthetic messages on three fictional offers. The
implementer authored and froze the v2 input and manual gold before the guard
changes; there is no independent human annotation or claim of representative
real-world sampling. The first v2 run is reported below without tuning against
its outcomes. No model training, real mailbox, cloud provider or paid service
was used. The model is local Ollama qwen2.5-coder:3b; the benchmark uses the
actual model (not the oracle). Results are observations from these runs, not
a reliability guarantee.

## Results

| Metric | Earlier 12-message real run (21 Dec) | Guarded regression (26 Dec) | Frozen distinct v2 (26 Dec) |
| --- | ---: | ---: | ---: |
| Exact expected processing state | 10/12 | 11/12 | 16/18 |
| Correct facts / emitted (precision) | 10/12 | 11/11 (100%) | 14/14 (100%) |
| Correct facts / expected (recall) | 10/12 | 11/12 (91.7%) | 14/18 (77.8%) |
| Correct transitions / emitted (precision) | 3/6 | 4/4 (100%) | 6/6 (100%) |
| Correct transitions / expected (recall) | 3/5 | 4/5 (80%) | 6/7 (85.7%) |
| Expected pending interpretations detected | 3/4 | 4/4 | 7/7 |
| Correct retained values with allowed source | 5/6 | 5/6 | 6/9 |
| Recorded replay mutations | 0 | 0 | 0 |

All 11 and 14 accepted facts in the guarded runs have exact authored quotes
and gold-evidence support. All 4 and 6 accepted transitions used the correct
previous source. Neither run accepted a forbidden or incorrect extra fact or
transition. Uncertainty was not silently promoted to current facts.

The earlier regression run had one omitted price (sf-ae-b4, GBP 10.50) and
one extra pending interpretation for that same message. The older accepted
value stayed in the store; its review must be resolved rather than claiming
it is current truth. V2 had two state mismatches: c1 failed with the recorded
message "Model unavailable or invalid extraction; review before retrying"
(three missing baseline facts); c3 was explicitly queued with the exact
authored quote "the confirmed regular price is USD 22." (one missing price).
Thus all four missing facts are attributable to an explicit failed job or
pending review, not a silent no-claim; the three missing retained facts are
the same offer's missing values. No false value was substituted. The model
failure was not diagnosed as a particular infrastructure fault, and has not
been deleted from the score.

The separate gold-supplied oracle regression (12/12 states, 12/12 expected
facts, 5/5 expected transitions, 4/4 expected reviews, 6/6 retained, zero replay
mutations) tests the plumbing only; it is **not** AI performance.

## Reproducibility

Use the commands in [autonomous-intake.md](autonomous-intake.md). The actual
benchmark creates a new local SQLite database and JSON report in
`runtime/benchmarks/<fixture>/<run>/`; these generated artifacts are ignored by
Git. Source fixtures and labels are committed. The v2 hashes are:

- Gold: `72f404e3cc23efb183277282f4bf655d6e9f2b2d0f4aa6ad47a694a195114d6a`
- Inbox: `0fb6e2d72b23611f68775a2b5d02f2730400cb7cf170af6d4d6a8bfac19d0911`

The source authority and effective timestamp checks have dedicated regression
tests; the synthetic content benchmark does not authenticate real senders or
measure actual supplier authority. The strict policy requires external adapter
attestation; correct content evidence alone cannot supply it. Future dates,
conflicting equal-date observations, unverified or undated downgrades are
rejected or routed to review. The worker may miss unfamiliar language, queue
valid facts or fail when a model is unavailable. Cancellation remains review-only.
The appropriate portfolio claim is bounded autonomous intake with evidence,
abstention, local persistence, replay protection, and transparent review, not
complete autonomous decision-making or production readiness.
