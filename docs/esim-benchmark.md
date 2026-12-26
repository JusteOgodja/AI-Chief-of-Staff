# Fictional eSIM intake benchmark

A local replay of supplier emails for the three-field eSIM intake profile. All
provider names, domains, plan names, terms, prices and correspondence in
`benchmarks/esim-benchmark` are fictional. No mailbox or external service is needed.
The approved dimensions are price with currency, data allowance and validity.

## Contents

- **26 inbox files** in fixed chronological order: 25 unique messages, one exact
  resend (same ID and bytes), and six independently scoped offers.
- **34 expected supported fact occurrences** with human-written evidence snippets,
  **11 expected transitions**, and **13 retained-observation checkpoints**.
- The benchmark covers corrected quota, validity, amount or currency; repeated
  but unchanged terms; same marketing name under different suppliers; sibling
  plans from the same supplier; a draft price; historical quote-only messages;
  explicit unchanged scope; and one multi-field change.
- There are **two lifecycle-gap cases**: a withdrawal and a cancellation.
  The schema has no offer-status field. Not raising a price/quota/validity
  transition for those messages is not evidence of withdrawal detection.
  In particular, retained historic terms are observations, not evidence that a
  withdrawn offer remains on sale.

Chronology and scoped IDs are supplied by the fixture; this is not an entity
resolution or identity-verification benchmark. The gold file was authored
separately from the inbox messages and specifies explicit evidence, allowed
previous sources and legitimate transitions, without taking labels from model
output. A tentative or quoted value is not a current fact. A currency change
is a real transition even if the number remains the same; zero-padding a decimal
is not. Repeated explicit current facts are extraction targets but should
not generate new alerts.

## Run offline

From the repository root:

```powershell
python -m scripts.evaluate_esim_benchmark --oracle
```

The oracle supplies the gold responses. It tests parsing, storage, duplicate
suppression, source links, partial-update retention and replay. Oracle results
are **not accuracy of an AI model**.

For a separate model evaluation, start an existing local Ollama installation with
`OLLAMA_NO_CLOUD=1`, then select a locally installed model explicitly:

```powershell
python -m scripts.evaluate_esim_benchmark --ollama qwen2.5-coder:3b --port 11434
```

Both paths use a fresh isolated database, copied synthetic fixtures and a JSON
report under the Git-ignored `runtime/benchmarks/esim-benchmark/` directory.
Optional `--limit N` is only for a prefix smoke test; it does not permit
reporting the complete benchmark's score or retention checkpoints.
The evaluator reports semantic-value matching separately from exact quotation
and conservative overlap with manually marked evidence; a non-overlapping
alternative quote requires review before calling it incorrect.

## Observed offline replay

The full 26-file benchmark was run once with local `qwen2.5-coder:3b` and no
remote model. The result is for this fixed synthetic sample, not a production
accuracy estimate. No cases, labels, or model settings were tuned after the
run began.

| Diagnostic | Oracle (preauthored model output) | Local model |
|---|---:|---:|
| Supported fact matches | 34 / 34 expected | 20 / 34 expected |
| Correct facts among emitted | 34 / 34 | 20 / 24 |
| Literal citations for emitted facts | 34 / 34 | 24 / 24 |
| Correct facts overlapping labeled evidence | 34 / 34 | 19 / 20 |
| Correct change alerts | 11 / 11 expected | 3 / 11 expected |
| Correct alerts among emitted | 11 / 11 | 3 / 7 |
| Correct previous citation among correct alerts | 11 / 11 | 3 / 3 |
| Retained-observation checkpoints | 13 / 13 | 7 / 13 |

Both passes suppressed the byte-identical duplicate and did no work on replay.
The local model returned one rejected extraction. The lifecycle cases are not
included in supported metrics. A verbatim quote is **not** necessarily
appropriate evidence: the model used a proposed allowance as current, causing
a false increase and reversal, and later used quoted historical terms as if
they were current. Some genuine updates were missed or were noticed only in a
later reminder, which does not count as a correct transition at the original
source. These findings make the local extraction configuration unsuitable
for unsupervised catalogue updates.
