import asyncio
import subprocess
from datetime import date, timedelta

import pytest

DEMO_HISTORY = {
    "2026-03-14": {
        "decision": "Use SQLite as our primary database.",
        "effective_date": "2026-01-10",
        "reason": "Keep local development self-contained without a separate database server.",
        "source": "docs/adr/0001-use-sqlite.md",
    },
    "2026-03-15": {
        "decision": "Use PostgreSQL as our primary database.",
        "effective_date": "2026-03-15",
        "reason": "Support concurrent background workers.",
        "source": "docs/adr/0002-use-postgresql.md",
    },
}
MYSQL_ANSWER = {
    "decision": "Use MySQL as our primary database.",
    "effective_date": "2026-01-20",
    "reason": "Use the database supported by our hosting provider.",
    "source": "docs/adr/0001-use-mysql.md",
}


def test_installed_cli_keeps_dated_decisions_in_the_active_checkout(
    decision_checkouts, ask_repo
):
    demo, mysql = decision_checkouts

    mysql_history = dict.fromkeys(DEMO_HISTORY, MYSQL_ANSWER)
    for checkout, history in [
        (demo, DEMO_HISTORY),
        (mysql, mysql_history),
        (demo, DEMO_HISTORY),
    ]:
        for query_date, expected in history.items():
            answer = ask_repo(checkout, "database", "--as-of", query_date)
            assert answer.returncode == 0, answer.stderr
            assert answer.stderr == ""
            assert answer.stdout.splitlines() == [
                f"Decision: {expected['decision']}",
                f"Effective date: {expected['effective_date']}",
                f"Reason: {expected['reason']}",
                f"Source: {expected['source']}",
            ], (checkout, query_date)

    answer = ask_repo(mysql, "task queue", "--as-of", "2026-03-15")
    assert answer.returncode == 0, answer.stderr
    assert answer.stderr == ""
    assert answer.stdout.splitlines() == [
        "Decision: Use Celery for background jobs.",
        "Effective date: 2026-01-20",
        "Reason: Reason not recorded",
        "Source: docs/adr/0002-use-celery.md",
    ]

    missing = ask_repo(demo, "task queue", "--as-of", "2026-03-15")
    assert missing.returncode == 1
    assert missing.stdout == ""
    assert missing.stderr == "No matching decision in this repo\n"


@pytest.mark.parametrize(
    "boundary",
    ["nested-directory", "submodule", "symlink-target", "external-directory"],
)
def test_records_stay_in_the_active_checkout_at_nested_boundaries(
    tmp_path, ask_repo, boundary
):
    outer = tmp_path / "outer"
    subprocess.run(["git", "init", "--quiet", outer], check=True)
    adr = outer / "docs" / "adr"
    if boundary != "submodule":
        adr.mkdir(parents=True)

    if boundary == "nested-directory":
        subprocess.run(["git", "init", "--quiet", adr], check=True)
        records = adr
    elif boundary == "submodule":
        submodule = tmp_path / "submodule"
        subprocess.run(["git", "init", "--quiet", submodule], check=True)
        records = submodule / "adr"
        records.mkdir()
    elif boundary == "symlink-target":
        records = outer / "nested"
        subprocess.run(["git", "init", "--quiet", records], check=True)
        (adr / "foreign.md").symlink_to(records / "foreign.md")
    else:
        records = tmp_path / "external"
        records.mkdir()
        adr.rmdir()
        adr.symlink_to(records, target_is_directory=True)

    (records / "foreign.md").write_text(
        "# Foreign decision\n\nTopic: database\nEffective date: 2000-01-01\n"
        "\n## Decision\n\nUse the foreign database.\n",
        encoding="utf-8",
    )
    if boundary == "submodule":
        subprocess.run(["git", "-C", submodule, "add", "adr"], check=True)
        subprocess.run(
            [
                "git",
                "-C",
                submodule,
                "-c",
                "user.name=Test",
                "-c",
                "user.email=test@example.com",
                "commit",
                "--quiet",
                "-m",
                "Add submodule decision",
            ],
            check=True,
        )
        subprocess.run(
            [
                "git",
                "-C",
                outer,
                "-c",
                "protocol.file.allow=always",
                "submodule",
                "add",
                "--quiet",
                submodule,
                "docs",
            ],
            check=True,
        )

    answer = ask_repo(outer, "database", "--as-of", "2026-03-15")

    assert answer.returncode == 1
    assert answer.stdout == ""
    assert "Add a decision record in docs/adr/" in answer.stderr
    assert "foreign.md" not in answer.stderr


def test_undated_query_uses_today(tmp_path, ask_repo):
    subprocess.run(["git", "init", "--quiet", tmp_path], check=True)
    records = tmp_path / "docs" / "adr"
    records.mkdir(parents=True)
    today = date.today()
    yesterday = today - timedelta(days=1)
    tomorrow = today + timedelta(days=1)
    (records / "sqlite.md").write_text(
        f"# Adopt SQLite\n\nTopic: database\nEffective date: {yesterday}\n\n"
        "## Decision\n\nUse SQLite.\n",
        encoding="utf-8",
    )
    (records / "postgresql.md").write_text(
        f"# Adopt PostgreSQL\n\nTopic: database\nEffective date: {today}\n"
        "Supersedes: sqlite.md\n\n## Decision\n\nUse PostgreSQL.\n",
        encoding="utf-8",
    )
    (records / "mysql.md").write_text(
        f"# Adopt MySQL\n\nTopic: database\nEffective date: {tomorrow}\n"
        "Supersedes: postgresql.md\n\n## Decision\n\nUse MySQL.\n",
        encoding="utf-8",
    )

    answer = ask_repo(tmp_path, "database")

    assert answer.returncode == 0, answer.stderr
    assert answer.stdout.splitlines() == [
        "Decision: Use PostgreSQL.",
        f"Effective date: {today}",
        "Reason: Reason not recorded",
        "Source: docs/adr/postgresql.md",
    ]


def test_installed_mcp_keeps_dated_decisions_in_the_launch_checkout(
    decision_checkouts, mcp_session
):
    demo, mysql = decision_checkouts

    async def assert_history(session, history):
        for query_date, expected in history.items():
            answer = await session.call_tool(
                "lookup_decision", {"topic": "database", "as_of": query_date}
            )
            assert not answer.isError, answer.content
            assert answer.structuredContent == expected, query_date

    async def lookup():
        async with mcp_session(demo) as demo_session:
            await assert_history(demo_session, DEMO_HISTORY)
            async with mcp_session(mysql) as mysql_session:
                await assert_history(
                    mysql_session, dict.fromkeys(DEMO_HISTORY, MYSQL_ANSWER)
                )
                await assert_history(demo_session, DEMO_HISTORY)

    asyncio.run(lookup())


def test_installed_mcp_rejects_a_checkout_argument(decision_checkouts, mcp_session):
    demo, mysql = decision_checkouts

    async def lookup():
        async with mcp_session(demo) as session:
            answer = await session.call_tool(
                "lookup_decision",
                {"topic": "database", "as_of": "2026-03-14", "checkout": str(mysql)},
            )
            assert answer.isError, answer.content
            assert answer.structuredContent is None
            tools = (await session.list_tools()).tools
            schema = tools[0].inputSchema
            assert set(schema["properties"]) == {"topic", "as_of"}
            assert schema["required"] == ["topic"]
            assert schema["additionalProperties"] is False

    asyncio.run(lookup())


def test_installed_mcp_does_not_coerce_a_date_string_to_an_omitted_date(
    decision_checkouts, mcp_session
):
    demo, _ = decision_checkouts

    async def lookup():
        async with mcp_session(demo) as session:
            return await session.call_tool(
                "lookup_decision", {"topic": "database", "as_of": "null"}
            )

    answer = asyncio.run(lookup())

    assert answer.isError, answer.content
    assert "Use a valid calendar date in YYYY-MM-DD format." in answer.content[0].text
