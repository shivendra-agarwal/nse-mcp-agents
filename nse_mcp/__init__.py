"""nse-mcp-agents: a dependency-free toolkit for NSE's public MCP servers.

Unofficial. Not affiliated with or endorsed by NSE. Information and education only;
not investment advice.
"""
from .client import SERVERS, Client, MCPError

__version__ = "0.1.0"
__all__ = ["Client", "MCPError", "SERVERS", "__version__"]
