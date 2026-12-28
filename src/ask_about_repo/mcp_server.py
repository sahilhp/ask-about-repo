import asyncio
from datetime import date
from pathlib import Path
from typing import Any

from mcp.server import Server
from mcp.server.stdio import stdio_server
from mcp.types import CallToolResult, TextContent, Tool, ToolAnnotations
from pydantic import BaseModel, ConfigDict, Field, ValidationError

from .core import LookupFailure, lookup_in_checkout
from .records import DATE_INPUT_GUIDANCE, CheckoutError, find_checkout, parse_iso_date


class DecisionQuery(BaseModel):
    model_config = ConfigDict(extra="forbid", strict=True)

    topic: str = Field(description="Decision topic to look up.")
    as_of: str | None = Field(
        default=None,
        description="Calendar date in YYYY-MM-DD format. Defaults to today.",
    )


class DecisionAnswer(BaseModel):
    decision: str
    effective_date: date
    reason: str | None = Field(
        description="Recorded reason, or null when the reason was not recorded."
    )
    source: str


def tool_error(diagnostic: str) -> CallToolResult:
    return CallToolResult(
        isError=True, content=[TextContent(type="text", text=diagnostic)]
    )


async def serve() -> None:
    checkout: Path | str
    try:
        checkout = find_checkout(Path.cwd())
    except CheckoutError as exc:
        checkout = str(exc)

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

    @server.call_tool(validate_input=False)
    async def call_tool(
        name: str, arguments: dict[str, Any]
    ) -> dict[str, Any] | CallToolResult:
        if name != tool.name:
            return tool_error(f"Unknown tool: {name}")
        try:
            query = DecisionQuery.model_validate(arguments)
        except ValidationError as exc:
            errors = exc.errors()
            if len(errors) == 1 and errors[0]["loc"] == ("as_of",):
                return tool_error(f"as_of: {DATE_INPUT_GUIDANCE}")
            return tool_error(f"Input validation error: {exc}")
        try:
            query_date = (
                parse_iso_date(query.as_of) if query.as_of is not None else None
            )
        except ValueError:
            return tool_error(f"as_of: {DATE_INPUT_GUIDANCE}")

        if isinstance(checkout, str):
            return tool_error(checkout)
        try:
            record = lookup_in_checkout(query.topic, checkout, query_date)
        except LookupFailure as exc:
            return tool_error(str(exc))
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
