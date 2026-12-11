# Surfacing

| Tool | What it does | Status |
|---|---|---|
| `surface_extrude` | Extruded surface from an open or closed sketch. `both=true` extrudes symmetrically. | verified |
| `surface_revolve` | Revolved surface about the sketch's centerline. | verified |
| `surface_loft` | Lofted surface through profile curves. | verified |
| `surface_planar` | Planar surface from a closed sketch, or from boundary edges picked by point (to cap an open end). | verified |
| `surface_offset` | Offsets faces or surfaces (0 = copy). | verified |
| `knit` | Knits surface bodies into one. `to_solid=true` fills the enclosed volume to make a solid. | verified |
| `thicken` | Thickens a surface into a solid, on one side, the other, or both. | verified |

## Example: a closed can built from surfaces
```text
sketch(on="top", entities=[{"circle":[0,0,20]}])
surface_extrude(depth=50)                                        -> Surface-Extrude1
surface_planar(boundary=[{"type":"EDGE","at":[20,0,0]}])         -> Surface-Plane1
surface_planar(boundary=[{"type":"EDGE","at":[20,50,0]}])        -> Surface-Plane2
knit(surfaces=["Surface-Extrude1","Surface-Plane1","Surface-Plane2"])   # solid, volume pi*r^2*h
```

## Notes
- Surfaces are named by body, which is usually the feature name. `knit` and `thicken` select them at mark 1, as SolidWorks expects.
- A knit's "try to form solid" option leaves a surface when it's driven over COM. `knit(to_solid=true)` instead adds a fill-volume thicken on the closed knit, which is reliable. The knit has to be watertight.
- `thicken` follows the surface normal. If it went the wrong way, undo and use `side="other"`.
