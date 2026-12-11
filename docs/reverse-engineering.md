# Reverse engineering

| Tool | What it does | Status |
|---|---|---|
| `import_model` | Imports STEP, IGES, Parasolid, ACIS, STL, OBJ, 3MF or VRML into a new part. Meshes can come in as a **solid** (each facet becomes a face, so it can be measured, cut and booleaned), as a surface, or as a light graphics body. You set the mesh units. | verified (STEP, STL to solid) |
| `import_repair` | Runs Import Diagnostics: closes gaps and repairs bad faces. | verified (runs) |
| `geometry_summary` | Reports what a body is made of: faces by type, **holes and bosses** (cylinders grouped by diameter and axis), outward plane normals, bounding box and volume. | verified |
| `feature_recipe` | Dumps a native model as a rebuild recipe: every feature in order with its dimensions (mm and degrees), and each sketch's lines, arcs and circles in this server's `sketch()` format. | verified |

## Workflows
**Scan or mesh to clean CAD**
1. `import_model(path="scan.stl", mesh_as="solid")`
2. `geometry_summary(title=...)`: read the overall size, the main plane normals and the hole diameters.
3. Rebuild the part with `sketch`, `extrude`, `holes` and the other part tools, using those numbers.
4. Compare: `geometry_summary` on the new part against the mesh, and `model_info(what=["mass"])`.

**Neutral file (STEP or IGES) to an editable part**
1. `import_model(path="part.step")`, then `import_repair()` if needed.
2. Use `geometry_summary` to get the hole sizes and positions for drawings and changes.

**Understand someone else's native model**
1. `doc_open(path)`, then `feature_recipe()`.
2. Change it with `dim_set` using the dimension names from the recipe, or replay the steps with changes in a new part.

## Notes
- "Hole" means the cylinder's outward normal points at its axis. On SolidWorks 2026 over COM, `FaceInSurfaceSense()` returns True when the face runs *against* its surface normal. The code relies on this measured behaviour, and the smoke test checks it.
- FeatureWorks feature recognition and ScanTo3D mesh fitting depend on the license edition and add-in, so they're not wrapped. On a Premium seat you can reach them through `sw_python`.
