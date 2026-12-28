import asyncio
from datetime import date
from pathlib import Path
from typing import Any

from mcp.server import Server
from mcp.server.stdio import stdio_server
from mcp.types import Tool, ToolAnnotations
from pydantic import BaseModel, ConfigDict, Field

from .core import lookup
from .records import parse_iso_date


class DecisionQuery(BaseModel):
    model_config = ConfigDict(extra="forbid")

    topic: str = Field(description="Decision topic to look up.")
    as_of: str | None = Field(
        default=None,
        description="Calendar date in YYYY-MM-DD format. Defaults to today.",
    )


class DecisionAnswer(BaseModel):
    decision: str
    effective_date: date
    reason: str | None
    source: str


async def serve() -> None:
    working_directory = Path.cwd()
    server = Server("ask-about-repo")
    tool = Tool(
        name="lookup_decision",
        description="Find the decision in effect for a topic in this Git checkout.",
        inputSchema=DecisionQuery.model_json_schema(),
        outputSchema=DecisionAnswer.model_json_schema(),
        annotations=ToolAnnotations(readOnlyHint=True, openWorldHint=False),
    )

    @server.list_tools()
    async def list_tools() -> list[Tool]:
        return [tool]

    @server.call_tool()
    async def call_tool(name: str, arguments: dict[str, Any]) -> dict[str, Any]:
        if name != tool.name:
            raise ValueError(f"Unknown tool: {name}")
        query = DecisionQuery.model_validate(arguments)
        try:
            query_date = (
                parse_iso_date(query.as_of) if query.as_of is not None else None
            )
        except ValueError as exc:
            raise ValueError("Use a valid calendar date in YYYY-MM-DD format.") from exc

        record = lookup(query.topic, working_directory, query_date)
        return DecisionAnswer(
            decision=record.decision,
            effective_date=record.effective_date,
            reason=record.reason,
            source=record.source.as_posix(),
        ).model_dump(mode="json")

    async with stdio_server() as (reader, writer):
        await server.run(reader, writer, server.create_initialization_options())


def main() -> None:
    asyncio.run(serve())
