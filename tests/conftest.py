import subprocess
import sysconfig
from contextlib import asynccontextmanager
from datetime import date, timedelta
from pathlib import Path

import pytest
from mcp import ClientSession, StdioServerParameters
from mcp.client.stdio import stdio_client


@pytest.fixture
def ask_repo():
    command = Path(sysconfig.get_path("scripts")) / "ask-repo"

    def ask(checkout, topic, *options):
        return subprocess.run(
            [command, topic, *options],
            cwd=checkout,
            capture_output=True,
            text=True,
            check=False,
        )

    return ask


@pytest.fixture
def mcp_session():
    command = Path(sysconfig.get_path("scripts")) / "ask-repo-mcp"

    @asynccontextmanager
    async def connect(checkout):
        parameters = StdioServerParameters(command=str(command), cwd=checkout)
        async with (
            stdio_client(parameters) as (reader, writer),
            ClientSession(
                reader, writer, read_timeout_seconds=timedelta(seconds=10)
            ) as session,
        ):
            await session.initialize()
            yield session

    return connect


@pytest.fixture
def decision_checkouts(tmp_path):
    demo = Path(__file__).resolve().parents[1]
    mysql = tmp_path / "mysql-checkout"
    mysql.mkdir()
    subprocess.run(["git", "init", "--quiet", mysql], check=True)
    records = mysql / "docs" / "adr"
    records.mkdir(parents=True)
    (records / "0001-use-mysql.md").write_text(
        "# Demo ADR: Adopt MySQL\n\n"
        "Topic: database\n"
        "Effective date: 2026-01-20\n\n"
        "## Decision\n\nUse MySQL as our primary database.\n\n"
        "## Reason\n\nUse the database supported by our hosting provider.\n",
        encoding="utf-8",
    )
    (records / "0002-use-celery.md").write_text(
        "# Demo ADR: Choose Celery\n\n"
        "Topic: task queue\n"
        "Effective date: 2026-01-20\n\n"
        "## Decision\n\nUse Celery for background jobs.\n",
        encoding="utf-8",
    )
    return demo, mysql


@pytest.fixture
def current_decision_checkout(tmp_path):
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
    return checkout, today
