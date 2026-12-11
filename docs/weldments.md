# Weldments

| Tool | What it does | Status |
|---|---|---|
| `weldment_profiles` | Browses the profile library: standards, then types, then sizes. | verified |
| `structural_member` | Runs one profile along the lines of a 2D or 3D sketch. One call makes one group, and its corners are trimmed together. You can choose `segments`, `rotation` and a `coped` corner cut. | verified |
| `weldment_cutlist` | Updates and reads the cut list: each item's quantity, plus `LENGTH`, `DESCRIPTION` and the other properties. | verified |

## Typical flow
```text
weldment_profiles()                                   -> standards: ansi inch, iso, DIN, ...
weldment_profiles(standard="iso", type="square tube") -> sizes: "20 x 20 x 2", ...
sketch(on="front", entities=[{"polyline":[0,0, 400,0, 400,300, 0,300, 0,0]}])   -> Sketch1
structural_member(sketch="Sketch1", standard="iso", type="square tube", size="40 x 40 x 4")
sketch(on="3D", entities=[{"line":[0,0,0, 0,0,-200]}])                          -> 3DSketch1
structural_member(sketch="3DSketch1", standard="iso", type="pipe", size="26.9 x 3.2")
weldment_cutlist()
```

## Notes
- The profile folder comes from the SolidWorks file-location setting. Override it with `SKETCHFORGE_WELDMENT_PROFILES`.
- Each group is one feature, whatever its length, which keeps frames light. Use one 3D sketch for the whole frame and several `structural_member` calls with `segments=[...]` for different profiles.
- The cut list feeds weldment drawings and BOMs.

## Not covered
There are no tools yet for gussets, end caps, trim/extend between groups, or fillet beads. They're reachable through `sw_python`.
