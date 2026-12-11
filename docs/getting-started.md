# Getting started

## Requirements
- Windows with a **licensed** SolidWorks. Developed and tested on SolidWorks 2026 SP5.2. Other versions with the same API should work, but they're unverified.
- Python 3.10 or newer. Tested on 3.14 with pywin32 312 and mcp 2.3.

## Install
```powershell
git clone https://github.com/gazi-faysal-jubayer/sketchforge
cd sketchforge
python -m venv .venv
.venv\Scripts\pip install -e .
```
On first use, the server generates Python wrappers from the installed SolidWorks type libraries. This takes about a minute and is cached afterwards.

## Connect a client
**Claude Code**
```powershell
claude mcp add sketchforge -- "C:\path\to\sketchforge\.venv\Scripts\sketchforge.exe"
```
**Claude Desktop**: add this to `%APPDATA%\Claude\claude_desktop_config.json`:
```json
{
  "mcpServers": {
    "sketchforge": {
      "command": "C:\\path\\to\\sketchforge\\.venv\\Scripts\\sketchforge.exe",
      "env": { "SKETCHFORGE_MODE": "auto", "SKETCHFORGE_TOOLS": "part,patterns,assembly,drawing" }
    }
  }
}
```
If you install the [add-in](addin.md), its **SketchForge > Copy Claude config** menu item produces this snippet with your path filled in.

## Settings (environment variables)
| Variable | Default | Meaning |
|---|---|---|
| `SKETCHFORGE_MODE` | `auto` | `auto` attaches to a running SolidWorks, otherwise starts one headless. Also `attach`, `headless` or `visible`. |
| `SKETCHFORGE_TOOLS` | all | Comma-separated groups to load: `part,patterns,assembly,drawing,weldment,sheetmetal,surfacing,reverse`. `core` and `sketch` always load. |
| `SKETCHFORGE_TIMEOUT` | `300` | Seconds before a call times out. |
| `SKETCHFORGE_ALLOW_CODE` | off | `1` enables `run_macro` and `sw_python`. |
| `SKETCHFORGE_WELDMENT_PROFILES` | SolidWorks setting | Weldment profile folder. |
| `SKETCHFORGE_TRANSPORT` / `SKETCHFORGE_PORT` | `stdio` / `8765` | `streamable-http` serves on `127.0.0.1`. |
| `SKETCHFORGE_LOG` | `INFO` | Log level. The log is at `%LOCALAPPDATA%\sketchforge\server.log`. |

## First conversation
1. *"What's open in SolidWorks?"* runs `sw_status` and connects.
2. *"Make a 50 mm cube with a 20 mm through hole in the middle, then export it as STEP to C:\temp\cube.step."*
3. *"Show me its features and dimensions."* runs `model_info(what=["features","dims"])`.
4. *"Make the hole 25 mm."* runs `dim_set`.

## Using your own SolidWorks session
In `auto` or `attach` mode, the server works in the SolidWorks window you already have open:
- It never closes documents you opened (`doc_close` refuses unless you pass `force=true`).
- It never kills or restarts your SolidWorks. Only an instance it launched itself can be restarted.
