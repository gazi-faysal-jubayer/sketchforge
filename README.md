# solidworks-mcp

An MCP server that lets Claude (or any MCP client) drive **SolidWorks** on Windows. Claude can model parts, build assemblies, make drawings, and import and export files.

> Independent open-source project. It is not affiliated with, endorsed by, or sponsored by Dassault Systèmes. SOLIDWORKS is a trademark of Dassault Systèmes.

## Requirements
- Windows with a licensed SolidWorks install. It is tested on SolidWorks 2026.
- Python 3.10 or newer.

## Install
```powershell
git clone https://github.com/gazi-faysal-jubayer/solidworks-mcp
cd solidworks-mcp
python -m venv .venv
.venv\Scripts\pip install -e .
```

## Use with Claude Code
```powershell
claude mcp add solidworks -- "C:\path\to\solidworks-mcp\.venv\Scripts\solidworks-mcp.exe"
```

## Use with Claude Desktop
Add this to `claude_desktop_config.json`:
```json
{ "mcpServers": { "solidworks": { "command": "C:\\path\\to\\solidworks-mcp\\.venv\\Scripts\\solidworks-mcp.exe" } } }
```

## How it connects
| `SWMCP_MODE` | Behaviour |
|---|---|
| `auto` (default) | Attaches to a running SolidWorks. If none is running, it starts one headless. |
| `attach` | Only uses a running SolidWorks. |
| `headless` | Starts an invisible SolidWorks, unless one is already running. |
| `visible` | Starts a visible SolidWorks. |

"Headless" means SolidWorks runs invisibly. It still needs a license and a logged-in Windows desktop session, because SolidWorks has no true server mode.

The server never closes documents you opened, unless you pass `force=True`. It only kills a SolidWorks instance that it started itself.

## Environment variables
| Variable | Default | Purpose |
|---|---|---|
| `SWMCP_TIMEOUT` | `300` | Seconds before a call times out. Raise it for huge assemblies. |
| `SWMCP_ALLOW_CODE` | off | Set to `1` to enable `run_macro` and `sw_python`, which run arbitrary code. |
| `SWMCP_TRANSPORT` | `stdio` | Set to `streamable-http` to serve on `127.0.0.1:SWMCP_PORT`. |

## Tests
```powershell
.venv\Scripts\pytest                    # logic tests, no SolidWorks needed
.venv\Scripts\pytest -m sw tests/smoke  # drives a real headless SolidWorks
```

## License
MIT
