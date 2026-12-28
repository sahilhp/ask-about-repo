import asyncio
import subprocess
from datetime import date, timedelta


def test_installed_mcp_returns_todays_cited_decision(tmp_path, mcp_session):
    checkout = tmp_path / "checkout"
    subprocess.run(["git", "init", "--quiet", checkout], check=True)
    records = checkout / "docs" / "adr"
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
        "Supersedes: sqlite.md\n\n## Decision\n\nUse PostgreSQL.\n"
        "\n## Reason\n\nSupport concurrent workers.\n",
        encoding="utf-8",
    )
    (records / "mysql.md").write_text(
        f"# Adopt MySQL\n\nTopic: database\nEffective date: {tomorrow}\n"
        "Supersedes: postgresql.md\n\n## Decision\n\nUse MySQL.\n",
        encoding="utf-8",
    )

    def checkout_contents():
        return {
            path: path.read_bytes() for path in checkout.rglob("*") if path.is_file()
        }

    before = checkout_contents()

    async def lookup():
        async with mcp_session(records) as session:
            tools = (await session.list_tools()).tools
            assert [tool.name for tool in tools] == ["lookup_decision"]
            assert tools[0].annotations is not None
            assert tools[0].annotations.readOnlyHint is True
            return await session.call_tool("lookup_decision", {"topic": "database"})

    answer = asyncio.run(lookup())

    assert not answer.isError, answer.content
    assert answer.structuredContent == {
        "decision": "Use PostgreSQL.",
        "effective_date": today.isoformat(),
        "reason": "Support concurrent workers.",
        "source": "docs/adr/postgresql.md",
    }
    assert checkout_contents() == before
