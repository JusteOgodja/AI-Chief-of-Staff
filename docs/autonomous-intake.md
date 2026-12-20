# Autonomous intake: eSIM supplier updates

The existing dashboard is unchanged. This optional worker processes new JSON messages in
a dedicated local inbox on its own, extracts claims via a configured model, and records
evidence and review items in SQLite. It does not send email, connect to a mailbox,
or update a catalog. Treat detected differences as candidates, not as established errors.
The offer identifier is provided by the intake adapter, not guessed by the model.

## Run with synthetic inputs

Install the existing backend requirements. By default the worker calls a local Ollama server. Start it with OLLAMA_NO_CLOUD=1 and the local qwen2.5-coder:3b model installed (or choose a local model with --model). For the optional hosted mode, add --provider openai --send-to-openai. Configure your own OPENAI_API_KEY as an
environment variable; never commit it or paste it into the UI. The explicit
--send-to-openai switch enables provider calls with the body of each input message.
Keep only approved data in the inbox. Provider usage can incur charges. The default model
can be overridden with --model.

```powershell
python -m agents.intake run --inbox examples/esim-inbox
python -m agents.intake reviews
python -m agents.intake status
```

With the sample data the expected review is 10 GB versus 5 GB, with quotes and source IDs.
Use --watch to keep the worker running, with a 30-second poll by default; stop with Ctrl+C.
In watch mode use a dedicated directory and write incoming files to a temporary name
before renaming to .json. Files should be immutable; after reviewing a failed job, use a
new filename for controlled retry. The same message ID and content do not create duplicates.
One pass processes up to 20 previously unhandled files; files are taken in lexical order.
Use --db before the subcommand to select a different local database. Keep it private:
it contains source text and quotes.

## Limits and testing

Automated tests substitute model outputs to exercise ingestion, restart, isolation,
evidence validation and failure handling. A live model test is separate. Exact quote
matching does not prove semantic support, so reviews always remain pending for a human.
Comparison is to the latest previously processed claim for the same offer and field;
it does not infer date precedence or choose the correct claim. No persistent service,
authentication, or real mailbox is configured by default.
