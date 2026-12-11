# Patterns and mirrors

| Tool | What it does | Status |
|---|---|---|
| `linear_pattern` | A 1D or 2D grid of features. Directions are edges, axes or planes. `count` includes the seed. | verified |
| `circular_pattern` | Copies features around an axis, cylindrical face or circular edge. Equal spacing over `angle`, or a fixed step. | verified |
| `sketch_pattern` | Puts a copy of the features at every sketch point. Use it for any layout: table-style, fill-style or irregular. | verified |
| `mirror` | Mirrors features, or whole bodies by name, about a plane or planar face. | verified |

Component patterns in assemblies are in the assembly tools.

## Keeping files light
- **Geometry patterns are on by default** (`geometry=true`). SolidWorks copies the faces rather than re-solving every instance's end condition, so it rebuilds much faster with the same result. Pass `geometry=false` only when instances must re-solve against varying geometry, for example "up to next".
- **Pattern features, not bodies.** One cut patterned 500 times is one feature. 500 copied bodies make a heavy file.
- **Use one `sketch_pattern` for irregular layouts** instead of many patterns or many sketches. The sketch points carry the layout.
- Batch pattern calls run with graphics and feature-tree updates paused (`helpers.fast`).
- In assemblies, pattern components (assembly tools) rather than inserting copies. Open huge assemblies with `doc_open(mode="lightweight")`.

## Gotchas
- An edge has no sign. If a pattern's instances land off the part, the volume barely changes. Re-run it with `flip` or `flip2`.
- A mirrored feature has to touch existing material, unless you mirror whole bodies with `bodies=[...]`.

## Not covered
There are no tools yet for curve-driven, table-driven or fill patterns. A sketch pattern covers most table and fill layouts.
