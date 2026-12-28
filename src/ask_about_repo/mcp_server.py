from datetime import date
from pathlib import Path

from mcp.server.fastmcp import FastMCP
from mcp.types import ToolAnnotations
from pydantic import BaseModel

from .core import lookup


class DecisionAnswer(BaseModel):
    decision: str
    effective_date: date
    reason: str | None
    source: str


def main() -> None:
    working_directory = Path.cwd()
    server = FastMCP("ask-about-repo")

    @server.tool(annotations=ToolAnnotations(readOnlyHint=True, openWorldHint=False))
    def lookup_decision(topic: str) -> DecisionAnswer:
        """Find the decision in effect today for a decision topic in this Git checkout."""
        record = lookup(topic, working_directory)
        return DecisionAnswer(
            decision=record.decision,
            effective_date=record.effective_date,
            reason=record.reason,
            source=record.source.as_posix(),
        )

    server.run(transport="stdio")
