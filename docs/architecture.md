# Architecture

```
Claude / MCP client ──stdio──> sketchforge (Python, MCPServer)
                                  │  one COM thread (job queue, timeout)
                                  ▼
                           SLDWORKS.exe (COM, out of process)  <──  optional add-in (menu + log pane)
```

| File | Role |
|---|---|
| `server.py` | Entry point. Loads `tools/*` (filtered by `SKETCHFORGE_TOOLS`) and runs stdio or HTTP. Logs never go to stdout. |
| `app.py` | The `MCPServer` instance and the `@tool` decorator: run on the COM thread, catch every error, return compact JSON. |
| `com.py` | The COM thread, typelib wrappers (`gencache` from `sldworks.tlb`/`swconst.tlb`, version read from the registry), enum decoding, connect, restart, kill, and document ownership by COM identity. |
| `helpers.py` | Units, `doc()`, selection with verified point picks, feature result and error checks, `fast()` (pause graphics), arrays. |
| `tools/*.py` | One module per area. Each registers its own tools, so areas ship and load independently. |

## Lessons the code encodes
Each of these was measured on SolidWorks 2026 over pywin32:
- SolidWorks objects expose no IDispatch type info, so `CastTo` fails. `com.cast` QIs by IID. A call still goes to the object's *primary* dispatch, so `ISketch` can't be turned into `IFeature`; get features from APIs that return them.
- Several feature APIs return void or non-feature objects. Results are resolved to the actual feature, and sheet metal keeps FlatPattern last, so "newest feature" isn't always right.
- Object-valued properties (`D1Axis`, `Edges`) silently don't take a value over pywin32. Use selection marks or methods instead. Component patterns read the direction at mark 2 and the seeds at mark 1. Knit and thicken use mark 1.
- Headless `SelectByID2` can return True for the wrong entity, so picks are verified. In assemblies the check happens in component coordinates.
- `FaceInSurfaceSense()` is True when a face runs against its surface normal (a hole's cylinder), and `EvaluateAtPoint` returns the normal first.
- Some calls need `pythoncom.Empty` or real helper objects where C# passes `null`: a bend allowance for base flanges, and an alignment array for exports.
