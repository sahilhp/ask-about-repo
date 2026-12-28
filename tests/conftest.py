import subprocess
import sysconfig
from contextlib import asynccontextmanager
from datetime import timedelta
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
