"""Read-only reference data the client can attach to a conversation."""

from mcp.server import MCPServer

from . import categories, cities, guide


def register(mcp: MCPServer) -> None:
    """Register every resource on the server."""
    mcp.resource("cinematicket://guide", name="guide", title="Cinematicket MCP guide", mime_type="text/markdown")(
        guide.read
    )
    mcp.resource(
        "cinematicket://categories", name="categories", title="Cinematicket categories", mime_type="application/json"
    )(categories.read)
    mcp.resource("cinematicket://cities", name="cities", title="Cinematicket cities", mime_type="application/json")(
        cities.read
    )
