# Errors and recovery

Every tool returns one compact JSON object:
```json
{"ok": true, "feature": "Boss-Extrude1", "type": "Extrusion"}
{"ok": false, "error": "Open failed: swFileNotFoundError", "code": 2, "hint": "swFileNotFoundError: check path."}
```
A tool never throws past the server. A bad call can't take the MCP connection down.

## Where errors come from
| Source | What you see |
|---|---|
| SolidWorks error out-parameters (open, save, mates…) | The decoded enum name, e.g. `swFutureVersion`, `swFileSaveWithRebuildError`, `swAddMateError_OverDefinedAssembly`. Bitmask codes decode to a list. |
| A feature call that returns nothing | `"<Feature> failed (SolidWorks returned nothing)"` with a hint, usually about selections or geometry. |
| A feature that builds with a problem | The result carries `"error"` or `"warning"` with the `swFeatureError_e` name. Undo it or fix the inputs. |
| Rebuild errors | `model_info(what=["errors"])` and `dim_set` list What's Wrong items per feature. |
| Selections | `Could not select {…}` names the item that failed. A point must lie on the face, edge or vertex (mm). |
| COM type errors | `COM: Type mismatch` with a hint to check units and types. The full traceback goes to the log. |
| A stuck dialog or very long op | `Timed out after Ns` (code `timeout`). The next call says `SolidWorks is still busy` until it frees up. |
| SolidWorks crashed or was closed | `Lost connection to SolidWorks`. The next call reconnects on its own. |

## Recovery checklist
1. Read the `hint`.
2. Run `model_info(what=["errors","features"])` to see what's broken.
3. Run `undo()` to step back, or fix the cause with `dim_set`.
4. Busy or timed out: close any dialog in SolidWorks. If the server launched SolidWorks, `sw_connect(mode="restart")`.
5. Check the details in `%LOCALAPPDATA%\solidworks-mcp\server.log`, or in the add-in's task pane.
