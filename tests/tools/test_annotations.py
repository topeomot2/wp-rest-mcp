"""Every registered tool must declare whether it is read-only or destructive."""

from mcp import Client

from tests.conftest import Server


async def test_every_tool_declares_its_safety(server: Server) -> None:
    async with Client(server) as mcp_client:
        tools = (await mcp_client.list_tools()).tools

        assert tools
        for tool in tools:
            annotations = tool.annotations
            assert annotations is not None, f"{tool.name} has no annotations"
            if annotations.read_only_hint is True:
                continue
            # Writing tools must say explicitly whether they can overwrite or remove data.
            assert annotations.destructive_hint is not None, (
                f"{tool.name} writes but does not set destructive_hint"
            )
