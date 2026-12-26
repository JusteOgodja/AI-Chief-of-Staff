# Public-mail evaluation: Apache release votes

This pilot tests the autonomous intake on archived public messages, not on live
mail and not on the eSIM scenario. Enable the local-only release-vote profile.
A negative vote by one person is not an official result. A passed vote is not a
publication. The project/candidate key is assigned by the evaluation dataset;
entity resolution is outside this test. A change is recorded for human review,
not applied as an authoritative decision.

The messages are not included in Git. Use the [ASF public mail archives](https://lists.apache.org/)
to obtain the messages locally and keep them under data/processed. The evaluated
cases include the [Superset launch of the vote](https://lists.apache.org/thread/7r7h4syo6kl9o9o9tcscr4o4yhk469vh),
the [Polaris individual negative vote](https://lists.apache.org/thread/ojhmmqc6wg86wcn95r8mlqtsy1szcqw6),
the [official cancellation](https://lists.apache.org/thread/y5qs9omxb6cv368nsxvvnpvd7t9nyo74)
and the [later vote result on a different candidate](https://lists.apache.org/thread/4pdw79ckcqf3ttyvzhotot28w1yjohb4).
See scripts/evaluate_apache.py for the sample IDs and expected labels. Inputs for
this replay use the archive thread JSON, or an equivalent record with subject,
body and public message identifier for the optional Polaris opening. When building
a larger evaluation set, do not use the same messages for prompt tuning and final
scoring. Label independently and include cases that should not raise alerts.

Run a new isolated database for each replay. Start Ollama in local-only mode
(OLLAMA_NO_CLOUD=1 before startup). The replay prints labels and source IDs, not
email contents, and does not send mail or update any external system.

```powershell
python -m scripts.evaluate_apache runtime/processed/apache-eval unique-run-id
```

## Pilot on 2026-12-20

Local Ollama, qwen2.5-coder:3b, seven public messages (Superset and Polaris).
Three expected labels were matched: two vote openings and one cancellation.
Two individual negative votes were incorrectly labeled as vote openings; a
positive individual vote and the official result did not produce a valid
extraction. One human review was recorded for the Polaris cancellation, but it
cited an individual reply instead of the original opening as its previous
source. Replaying the same inputs created no duplicates. The 10 automated
tests passed. This was a small diagnostic set, not a general accuracy estimate.

The most important follow-up is to distinguish formal announcements and
results from participant votes before writing a status. Then measure the same
criteria on an independent set, including the correctness of both linked
sources, not only the presence of an alert.

## Validation after separating formal decisions and ballots

On the same seven-message development set, classifications improved from
3/7 to 7/7. The Polaris cancellation now links to the original opening
rather than to an individual ballot. The independent replay covered seven
additional messages from Airflow, Karaf, NetBeans and ZooKeeper: 5/7 correct,
with both individual ballots ignored and no false state changes. Airflow's
opening and approval matched their original source IDs. One NetBeans
approval and one ZooKeeper opening were missed because their wording did
not match the permitted evidence rules. Replays created no duplicates.

The post-fix Apache samples used the explicit rules or abstained; they do not
establish LLM accuracy on new ambiguous wording. The LLM fallback and rejection
of unsupported evidence are covered with unit tests. The backend suite passed
20 tests. These results apply to the limited pilot and do not warrant a broad
reliability claim for arbitrary email input.

Run the independent replay against the separate, locally downloaded inputs:

```powershell
python -m scripts.evaluate_apache runtime/processed/apache-eval independent-run-id --holdout
```

## Review-queue verification

The two prior misses now appear in Needs review. A local model proposed
approval for NetBeans with exact authored evidence. ZooKeeper remained visible
without a suggested status when no usable evidence was returned. Neither was
automatically added to the facts table. The API returned both items when
explicitly configured for the local proof database; duplicate replay did not
create new items.

A separate 41-message Apache set covered 40 release-candidate scopes:
29 annotated decisions and 12 non-decisions. In the resilience pass with
the model deliberately disabled, 14 decisions were classified correctly
automatically, 11 were held for review, and 4 still passed silently.
No incorrect automatic status, false automatic alert or off-topic queue
item was observed in that pass. All 14 automatic quotations matched the
authored input literally. Manual verification found 10 direct citations
and 4 whose support was clear in the surrounding voting context. The automated
reference-excerpt overlap was 7/14; it is not a semantic accuracy score.
This pass evaluates the offline safety net, not the LLM accuracy on 41 messages.

The raw mail and annotation excerpts remain local and excluded from Git.
