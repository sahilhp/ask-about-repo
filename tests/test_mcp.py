import asyncio


def test_installed_mcp_returns_todays_cited_decision(
    current_decision_checkout, mcp_session
):
    checkout, today = current_decision_checkout
    records = checkout / "docs" / "adr"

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
