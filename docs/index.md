# solidworks-mcp documentation

- [Getting started](getting-started.md): install, connect Claude Code or Claude Desktop, settings
- [Headless use and large files](headless-and-large-files.md)
- [Errors and recovery](errors.md)
- [Architecture](architecture.md)

## Tool reference
| Group (`SWMCP_TOOLS` name) | Page |
|---|---|
| `core`, always loaded | below |
| `sketch`, always loaded | below |
| `part` | [Part modeling](part-modeling.md) |
| `patterns` | [Patterns and mirrors](patterns.md) |
| `assembly` | [Assemblies](assembly.md) |
| `drawing` | [Drawings and blueprints](drawings.md) |
| `weldment` | [Weldments](weldments.md) |
| `sheetmetal` | [Sheet metal](sheet-metal.md) |
| `surfacing` | [Surfacing](surfacing.md) |
| `reverse` | [Reverse engineering](reverse-engineering.md) |
| add-in | [SolidWorks add-in](addin.md) |

### Core (verified)
| Tool | What it does |
|---|---|
| `sw_status` | Connection state and open documents. It never starts SolidWorks. |
| `sw_connect` | `auto`, `attach`, `headless`, `visible` or `restart` (restart only applies to an instance the server launched). |
| `doc_new`, `doc_open`, `doc_save`, `doc_close`, `doc_list`, `doc_activate` | File handling. `doc_open` has `mode=lightweight`, `ldr` and `viewonly` for large files and imports neutral formats. `doc_save(path=…)` exports by file extension. |
| `model_info` | Summary, paged feature tree, dimension names and values, rebuild errors, mass, configurations, properties. |
| `dim_set`, `doc_props`, `rebuild`, `undo` | Edit dimensions (mm or deg), set custom properties, rebuild, undo. |
| `run_macro`, `sw_python` | Run a `.swp` macro, or Python against the API. Both need `SWMCP_ALLOW_CODE=1`. |

### Sketch (verified)
| Tool | What it does |
|---|---|
| `sketch` | Sketches on `front`, `top` or `right`, on a plane name, on a face picked by point, or in `3D`. Entities: line, polyline, centerline, rect, crect, circle, arc, polygon, slot, spline, point; any can be construction. Returns the sketch frame. |
| `ref_plane` | Plane offset from a plane or face, or at an angle about an axis or edge. |

Sketch axes: on **front**, (x, y) = (X, Y). On **top**, (x, y) = (X, −Z). On **right**, (x, y) = (−Z, Y). The smoke tests check these.
