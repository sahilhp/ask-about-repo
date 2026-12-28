# Ask About Repo

Ask About Repo looks up engineering decisions recorded in a Git checkout. It
shows the decision in effect on your query date, its effective date, the recorded reason,
and the source architecture decision record (ADR).

Install the command from this project's checkout with [uv](https://docs.astral.sh/uv/).
Python 3.11 or later and Git are required.

```bash
uv tool install .
```

Run the command from this checkout or any of its subdirectories to look up the
decision in effect today. The demo switches from SQLite to PostgreSQL on
March 15, 2026. Use `--as-of YYYY-MM-DD` to see the decision and citation for
a specific date.

```bash
ask-repo database
ask-repo database --as-of 2026-03-14  # SQLite
ask-repo database --as-of 2026-03-15  # PostgreSQL
```

Topic matching ignores letter case. An exact topic match takes priority. A partial
topic works when it matches one recorded topic, and the command lists the
choices when several topics match.

The command reads Markdown from `docs/adr/` in the active Git checkout. Once
installed, lookups work offline and require no API keys or CI configuration.
Use the [SQLite demo ADR](docs/adr/0001-use-sqlite.md) as a template. Each
record needs a `Topic`, an `Effective date` in YYYY-MM-DD format, and a
`## Decision` section. You can also record a `Decision date` and a
`## Reason` section. When replacing a decision, keep the earlier record and
name its file in `Supersedes`, as in the
[PostgreSQL demo ADR](docs/adr/0002-use-postgresql.md).

## Set up the local MCP server

The same `uv tool install .` command installs `ask-repo-mcp` in a local Python
environment. Configure your coding agent to launch `ask-repo-mcp` over stdio with
its working directory inside the Git checkout you want to query. If your client
needs an absolute command path, use the path reported by
`command -v ask-repo-mcp` after installation.

Call `lookup_decision` with a required `topic` string and an optional `as_of`
date in YYYY-MM-DD format. Omit `as_of` to look up the decision in effect today.
Launch a separate server from each checkout you want to query.

This dated call returns the SQLite decision from the demo checkout.

```json
{"topic": "database", "as_of": "2026-03-14"}
```

A successful lookup returns `decision`, `effective_date` in YYYY-MM-DD format,
`reason` (or `null` when the record has no reason), and `source` relative to the
checkout root. Unsuccessful lookups return `isError: true` with a text
diagnostic. The diagnostic explains how to correct an invalid date, lists the
choices for an ambiguous topic, or reports gaps and conflicts in the records.
Lookups use local ADRs and work offline without API keys once installed.

## Run the checks

The suite exercises the installed CLI and MCP server in local Git checkouts.

```bash
uv sync --locked --no-editable
uv run --no-sync ruff check
uv run --no-sync ruff format --check
uv run --no-sync pytest
```
