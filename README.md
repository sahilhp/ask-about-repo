# Ask About Repo

Ask About Repo looks up engineering decisions recorded in a Git checkout. It
shows the decision in effect today, its effective date, the recorded reason,
and the source architecture decision record (ADR).

Install the command from this project's checkout with [uv](https://docs.astral.sh/uv/).
Python 3.11 or later and Git are required.

```bash
uv tool install .
```

Run the command from this checkout or any of its subdirectories to try the
sample SQLite ADR.

```bash
ask-repo database
```

Topic matching ignores letter case. An exact topic match takes priority. A partial
topic works when it matches one recorded topic, and the command lists the
choices when several topics match.

The command reads Markdown from `docs/adr/` in the active Git checkout. Once
installed, lookups work offline and require no API keys or CI configuration.
Use the [demo ADR](docs/adr/0001-use-sqlite.md) as a starting point for a record in
your own checkout.

Run the local checks with:

```bash
uv run --locked ruff check
uv run --locked ruff format --check
uv run --locked pytest
```
