<<<<<<< HEAD
<p align="center"><img src="assets/banner.svg" alt="sketchforge" width="720"></p>
=======
﻿# SketchForge
>>>>>>> main

An MCP server that lets **Claude** (or any MCP client) drive **SolidWorks** on Windows. Describe a part, an assembly or a drawing, and Claude builds it in SolidWorks with real features you can edit.

> Independent open-source project. It is not affiliated with, endorsed by, or sponsored by Dassault SystÃ¨mes. SOLIDWORKS is a trademark of Dassault SystÃ¨mes.

## What it can do
| Area | Tools |
|---|---|
| Session & files | connect (attach, headless, visible), new/open/save/export (STEP, IGES, STL, Parasolid, PDF, DXF, DWG…), model info, dimensions, custom properties, rebuild, undo |
| Sketching | lines, polylines, rectangles, circles, arcs, polygons, slots, splines, points, 3D sketches, reference planes |
| Parts | extrude/cut, revolve, sweep (including round sections), loft, fillet, chamfer, shell, holes with counterbores, material, equations |
| Patterns | linear (1D/2D), circular, sketch-driven, mirror. Geometry patterns by default keep files light. |
| Assemblies | insert, mates (coincident, concentric, distance, angle…), fix/float, component patterns, interference check |
| Drawings | standard and isometric views, auto-dimensions, section and detail views, BOM, PDF/DXF/DWG. **Drawing to CAD** via DXF/DWG import. |
| Weldments | profile library, structural members from 2D/3D sketches, cut list |
| Sheet metal | base flange (tab or bent open profile), convert solid, flatten, flat-pattern DXF |
| Surfacing | extruded, revolved, lofted, planar and offset surfaces, knit to solid, thicken |
| Reverse engineering | import STEP, IGES, STL and OBJ (meshes as solids), repair, geometry summary (holes, bosses, planes), feature-tree recipe |
| Add-in (optional) | a **SketchForge** menu and a live log pane inside SolidWorks |

Every tool page lists each tool as **verified** (covered by a passing test against real SolidWorks 2026) or **unverified**. See [docs/](docs/index.md).

## Quick start
```powershell
git clone https://github.com/gazi-faysal-jubayer/sketchforge
cd sketchforge
python -m venv .venv
.venv\Scripts\pip install -e .
claude mcp add sketchforge -- "$PWD\.venv\Scripts\sketchforge.exe"
```
Then ask Claude: *"Make a 100×60×10 mm aluminium plate with four 6.6 mm counterbored holes 10 mm from the corners, then a drawing of it as PDF."*

<<<<<<< HEAD
For Claude Desktop setup, connection modes and every setting, see [Getting started](docs/getting-started.md).

## Design in one paragraph
A Python MCP server drives SolidWorks out of process over COM. It uses early-bound wrappers generated from the installed type libraries, and every call goes through one dedicated COM thread. Each tool returns compact JSON: `{ok:true,…}` or `{ok:false,error,code,hint}`. SolidWorks error codes are decoded to their enum names, and rebuild errors are checked after each feature. Calls time out instead of hanging, and an instance the server launched can be restarted. Lengths are in mm and angles in degrees. Faces and edges are picked by a point on them, and every pick is checked to really land there. See [docs/architecture.md](docs/architecture.md).

## Low cost
- Output is compact, rounded JSON. Big lists (features, components) are paged.
- `SKETCHFORGE_TOOLS=part,drawing` loads only the tool groups you need. All tool schemas go to the model on every turn. The always-on core and sketch tools (17) are about 2.4k tokens; the full set of 60 is about 11k.
- `sw_python` is an escape hatch for anything not wrapped. It's off by default; turn it on with `SKETCHFORGE_ALLOW_CODE=1`.
=======
## Use with Claude Code
```powershell
claude mcp add sketchforge -- "C:\path\to\sketchforge\.venv\Scripts\sketchforge.exe"
```

## Use with Claude Desktop
Add this to `claude_desktop_config.json`:
```json
{ "mcpServers": { "sketchforge": { "command": "C:\\path\\to\\sketchforge\\.venv\\Scripts\\sketchforge.exe" } } }
```

## How it connects
| `SKETCHFORGE_MODE` | Behaviour |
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
| `SKETCHFORGE_TIMEOUT` | `300` | Seconds before a call times out. Raise it for huge assemblies. |
| `SKETCHFORGE_ALLOW_CODE` | off | Set to `1` to enable `run_macro` and `sw_python`, which run arbitrary code. |
| `SKETCHFORGE_TRANSPORT` | `stdio` | Set to `streamable-http` to serve on `127.0.0.1:SKETCHFORGE_PORT`. |
>>>>>>> main

## Tests
```powershell
.venv\Scripts\pytest                    # logic tests, no SolidWorks needed
.venv\Scripts\pytest -m sw tests/smoke  # drives a real headless SolidWorks
```

## License
MIT
