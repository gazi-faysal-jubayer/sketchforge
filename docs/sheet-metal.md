# Sheet metal

| Tool | What it does | Status |
|---|---|---|
| `sheet_metal_base` | Base flange from a sketch. A closed profile makes a flat tab, with holes kept. An open profile (lines and arcs) makes a bent part extruded by `depth`, such as an L, U or Z section. Bend radius defaults to the thickness; K-factor is 0.5. | verified |
| `convert_to_sheet_metal` | Converts a shelled solid into sheet metal. You pick the fixed face. | verified (base converts; see note) |
| `flatten` | Unfolds or refolds the part and returns its size. | verified |
| `flat_pattern_dxf` | Exports the flat pattern to DXF or DWG for laser, plasma or waterjet. Bend lines are optional. | verified |

## Typical flow
```text
sketch(on="front", entities=[{"polyline":[0,30, 0,0, 50,0, 50,30]}])   # open U profile
sheet_metal_base(thickness=1.5, depth=200)                             # 200 mm long channel
holes(...) / extrude(cut=True, ...)                                    # cut-outs, from the part tools
flatten()                                                              # check the blank size
flatten(flat=false)
doc_save(path="channel.SLDPRT")
flat_pattern_dxf(path="channel_flat.dxf")
```

## Notes
- **Edge flanges are not a tool yet.** The SolidWorks API needs its own profile sketch for every flange edge. Model flanges into an open-profile base flange instead, or convert a shelled solid.
- `convert_to_sheet_metal` finds bends where walls meet through **round** edges. Fillet a box's edges before shelling if its walls must unfold. Sharp corners need rips.
- `flatten` works by unsuppressing the Flat-Pattern feature, the reliable route over COM.
- `ExportToDWG2` throws inside SolidWorks when it's driven out-of-process, so the export uses `ExportFlatPatternView`.
