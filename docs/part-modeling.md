# Part modeling

All lengths are in mm and all angles are in degrees. Features use the last sketch unless you pass `sketch=`.

| Tool | What it does | Status |
|---|---|---|
| `extrude` | Boss or cut (`cut=true`). End conditions are `blind`, `through_all`, `mid_plane`, `up_to_next` and `through_all_both`. Also takes `depth2` and `draft`. Cuts go into the material by default. | verified |
| `revolve` | Revolves about the sketch's centerline, or about `axis=`. Boss or cut. | verified |
| `sweep` | Sweeps a profile along a path, or a round section with `circular_diameter` (good for pipes and wires). Boss or cut. | verified (circular) |
| `loft` | Lofts through two or more profile sketches on separate planes. Optional guide curves. Boss or cut. | verified |
| `fillet` | Constant radius on edges or faces picked by point. Tangent edges are included. | verified |
| `chamfer` | Distance and angle, or two distances. | verified |
| `shell` | Hollows the part, removing the faces you pick. | verified |
| `holes` | Round holes at model points on a planar face. Through or blind, with an optional counterbore. | verified |
| `material` | Assigns a material from the SolidWorks library, for example `AISI 304` or `6061-T6 (SS)`. | verified |
| `equations` | Adds global variables and equations (`"W" = 50`, `"D1@Boss-Extrude1" = "W"/2`) and lists them. | verified |

"Verified" means `tests/smoke/test_part.py` exercises the tool against real SolidWorks 2026 and checks the resulting volume.

## Picking geometry
Faces, edges and vertices are picked by a point on them, in model mm:
`{"type": "FACE", "at": [50, 20, -30]}`.

Avoid points that sit exactly on an edge when you mean a face. A revolve, for example, leaves its sketch line as an edge on the end cap.

## Example: a plate with counterbored holes
```text
sketch(on="top", entities=[{"rect":[0,0,100,60]}])          # top plane: sketch y = -Z
extrude(depth=10)
holes(face={"type":"FACE","at":[10,10,-10]}, at=[[10,10,-10],[90,10,-50]], diameter=6.6, cbore=[11,6.5])
fillet(radius=3, edges=[{"type":"EDGE","at":[100,5,0]}])
material(name="6061-T6 (SS)")
```

## Not covered
Hole Wizard (thread callouts), countersinks and thin-feature extrudes have no tools yet. With `SKETCHFORGE_ALLOW_CODE=1` you can reach them through `sw_python`.
