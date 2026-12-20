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
python -m scripts.evaluate_apache data/processed/apache-eval unique-run-id
```
