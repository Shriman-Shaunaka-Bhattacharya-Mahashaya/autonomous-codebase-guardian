# server.py
import os
import subprocess
import sys
import argparse
from mcp.server.mcpserver import MCPServer
from rag import search_codebase

# Parse command line arguments
parser = argparse.ArgumentParser()
parser.add_argument("--allowed-dir", default=".", help="Allowed directory for the agent to access")
args = parser.parse_args()

ALLOWED_DIR = os.path.abspath(args.allowed_dir)

def is_safe_path(target_path: str) -> bool:
    """Ensure the target path resolves to a location within the allowed directory."""
    target_abs = os.path.abspath(target_path)
    return target_abs.startswith(ALLOWED_DIR)

# Initialize the MCP Server
mcp = MCPServer(name="CodeGuardian_Server")

@mcp.tool()
def rag_search(query: str) -> str:
    """Search the indexed codebase vector database for relevant code, logic, or variables."""
    return search_codebase(query)

@mcp.tool()
def read_file(file_path: str) -> str:
    """Read the exact contents of a specific file."""
    if not is_safe_path(file_path):
        return f"Error: Access denied. Cannot read files outside of {ALLOWED_DIR}"
    if not os.path.exists(file_path):
        return f"Error: File {file_path} does not exist."
    with open(file_path, "r", encoding="utf-8") as f:
        return f.read()

@mcp.tool()
def write_file(file_path: str, content: str) -> str:
    """Overwrites a file with new code content to apply fixes."""
    if not is_safe_path(file_path):
        return f"Error: Access denied. Cannot modify files outside of {ALLOWED_DIR}"
    try:
        with open(file_path, "w", encoding="utf-8") as f:
            f.write(content)
        return f"Successfully updated {file_path}."
    except Exception as e:
        return f"Failed to write file: {e}"

@mcp.tool()
def run_command(command: str) -> str:
    """Run a terminal command (e.g., 'pytest', 'python app.py') and return the output."""
    try:
        result = subprocess.run(
            command, shell=True, text=True, capture_output=True, timeout=15, cwd=ALLOWED_DIR
        )
        output = result.stdout if result.stdout else result.stderr
        return f"Command Output:\n{output}"
    except subprocess.TimeoutExpired:
        return "Error: Command timed out after 15 seconds."
    except Exception as e:
        return f"Error executing command: {e}"

if __name__ == "__main__":
    # When executed, this runs the MCP server over standard input/output
    mcp.run(transport="stdio")