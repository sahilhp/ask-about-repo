import asyncio
import subprocess

import pytest
from mcp.types import TextContent


@pytest.fixture
def checkout(tmp_path):
    subprocess.run(["git", "init", "--quiet", tmp_path], check=True)
    return tmp_path


def write_record(checkout, name, text):
    path = checkout / "docs" / "adr" / name
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text, encoding="utf-8")


def assert_tool_error(result, diagnostic):
    assert result.isError, result.content
    assert result.structuredContent is None
    assert result.content == [TextContent(type="text", text=diagnostic)]


@pytest.fixture
def lookup_diagnostic(ask_repo, mcp_session):
    def lookup(checkout, topic, query_date="2026-03-15"):
        cli = ask_repo(checkout, topic, "--as-of", query_date)
        assert cli.returncode == 1
        assert cli.stdout == ""
        diagnostic = cli.stderr.removesuffix("\n")

        async def call():
            async with mcp_session(checkout) as session:
                return await session.call_tool(
                    "lookup_decision", {"topic": topic, "as_of": query_date}
                )

        assert_tool_error(asyncio.run(call()), diagnostic)
        return diagnostic

    return lookup


def test_mcp_lookup_before_the_first_effective_date_reports_missing_history(
    decision_checkouts, lookup_diagnostic
):
    demo, _ = decision_checkouts

    diagnostic = lookup_diagnostic(demo, "database", "2026-01-09")

    assert diagnostic == "No recorded decision for this date"


def test_mcp_ambiguous_lookup_lists_matching_decision_topics(
    checkout, lookup_diagnostic
):
    write_record(
        checkout,
        "recovery.md",
        "# Recovery\n\nTopic: Database recovery\nEffective date: 2026-01-10\n"
        "\n## Decision\n\nRestore from replicated snapshots.\n",
    )
    write_record(
        checkout,
        "backups.md",
        "# Backups\n\nTopic: database backups\nEffective date: 2026-01-10\n"
        "\n## Decision\n\nTake nightly snapshots.\n",
    )

    diagnostic = lookup_diagnostic(checkout, "data")

    assert diagnostic.splitlines() == [
        "Several decision topics match. Pass one of these topics.",
        "- database backups",
        "- Database recovery",
    ]


@pytest.mark.parametrize("incompatible", [False, True], ids=["absent", "incompatible"])
def test_mcp_lookup_with_no_usable_records_shows_setup_guidance(
    checkout, lookup_diagnostic, incompatible
):
    if incompatible:
        write_record(checkout, "legacy.md", "# Database\n\nWe use SQLite.\n")

    diagnostic = lookup_diagnostic(checkout, "database")

    assert "Add a decision record in docs/adr/ using this Markdown format" in diagnostic
    assert "Topic: database\nEffective date: 2026-01-10\n\n## Decision" in diagnostic
    if incompatible:
        assert "docs/adr/legacy.md: Add a Topic." in diagnostic


def test_mcp_reports_an_initial_record_with_a_broken_supersession_reference(
    checkout, lookup_diagnostic
):
    write_record(
        checkout,
        "sqlite.md",
        "# Adopt SQLite\n\nTopic: database\nEffective date: 2026-01-10\n"
        "Supersedes: missing.md\n\n## Decision\n\nUse SQLite.\n",
    )

    diagnostic = lookup_diagnostic(checkout, "database")

    assert "docs/adr/sqlite.md has an unresolved Supersedes reference" in diagnostic
    assert "(missing.md)" in diagnostic
    assert (
        "Supply the earlier record for the same topic and name its file" in diagnostic
    )


@pytest.mark.parametrize(
    ("effective_date", "supersedes", "correction"),
    [
        ("2026-03-15", "", "has Supersedes set to no file. Use sqlite.md"),
        (
            "2026-03-15",
            "Supersedes: missing.md\n",
            "has Supersedes set to missing.md. Use sqlite.md",
        ),
        ("2026-01-10", "", "Correct the Effective dates"),
    ],
    ids=["missing-reference", "broken-reference", "same-effective-date"],
)
def test_mcp_reports_the_files_and_correction_for_a_conflicting_history(
    checkout, lookup_diagnostic, effective_date, supersedes, correction
):
    write_record(
        checkout,
        "sqlite.md",
        "# Adopt SQLite\n\nTopic: database\nEffective date: 2026-01-10\n"
        "\n## Decision\n\nUse SQLite.\n",
    )
    write_record(
        checkout,
        "postgresql.md",
        f"# Adopt PostgreSQL\n\nTopic: database\nEffective date: {effective_date}\n"
        f"{supersedes}\n## Decision\n\nUse PostgreSQL.\n",
    )

    diagnostic = lookup_diagnostic(checkout, "database")

    assert "Conflicting decision records" in diagnostic
    assert "docs/adr/sqlite.md" in diagnostic
    assert "docs/adr/postgresql.md" in diagnostic
    assert correction in diagnostic


def test_mcp_server_stays_in_its_checkout_and_recovers_after_a_missing_topic(
    decision_checkouts, ask_repo, mcp_session
):
    demo, _ = decision_checkouts
    cli = ask_repo(demo, "task queue", "--as-of", "2026-03-15")
    assert cli.returncode == 1
    assert cli.stderr == "No matching decision in this repo\n"

    async def lookup():
        async with mcp_session(demo) as session:
            missing = await session.call_tool(
                "lookup_decision", {"topic": "task queue", "as_of": "2026-03-15"}
            )
            answer = await session.call_tool(
                "lookup_decision", {"topic": "database", "as_of": "2026-03-15"}
            )
            return missing, answer

    missing, answer = asyncio.run(lookup())

    assert_tool_error(missing, cli.stderr.removesuffix("\n"))
    assert not answer.isError, answer.content
    assert answer.structuredContent["source"] == "docs/adr/0002-use-postgresql.md"


def test_mcp_without_a_launch_checkout_reports_setup_guidance(tmp_path, mcp_session):
    async def lookup():
        async with mcp_session(tmp_path) as session:
            assert [tool.name for tool in (await session.list_tools()).tools] == [
                "lookup_decision"
            ]
            return await session.call_tool("lookup_decision", {"topic": "database"})

    assert_tool_error(asyncio.run(lookup()), "Run ask-repo from inside a Git checkout.")
