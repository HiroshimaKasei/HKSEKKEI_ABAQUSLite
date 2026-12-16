"""Local stdio MCP server for the running Abaqus-Lite application.

The tools live in the modules beside this file; importing them registers them.
"""

import library_tools  # noqa: F401
import model_tools  # noqa: F401
import result_tools  # noqa: F401
import run_tools  # noqa: F401
from bench import mcp

if __name__ == "__main__":
    mcp.run(transport="stdio")
