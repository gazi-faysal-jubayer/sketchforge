# Drawings and blueprints

| Tool | What it does | Status |
|---|---|---|
| `drawing_create` | Makes a drawing of a saved part or assembly. By default it places aligned front, top and right views (third angle) plus an isometric. Takes `sheet` (A4–A0, A–E) and `scale` (`"1:2"`). Dimensions come in automatically (see below). `bom=true` adds a BOM and balloons for assemblies. | verified (views, dimensions); BOM unverified |
| `drawing_info` | Lists sheets, sheet size, and each view's name, model, scale and position. | verified |
| `section_view` | Section through a line given in model mm, placed beside the parent view. | verified |
| `detail_view` | Enlarged view of a circular region (centre and radius in model mm). | verified |
| `dxf_import` | **Drawing to CAD.** Imports a DXF or DWG into a part as a sketch on a plane or face. Extrude or revolve it afterwards. | verified |

Export with the core tool: `doc_save(path="part.pdf" | "part.dxf" | "part.dwg", copy=true)`.

## Dimensions
1. The model's own dimensions are imported first: feature and sketch dimensions marked for drawing, plus hole callouts.
2. Any orthographic view still bare after that gets SolidWorks auto-dimensioning (baseline scheme). Isometric views get none.

For clean, intentional blueprints, dimension the model's sketches. The auto-dimension pass is a fallback.

## Title block
Sheet formats read custom properties from the model, such as `$PRPSHEET:"Description"`. Set them before you create the drawing:
```text
doc_props(set={"Description": "L bracket", "PartNo": "BR-001", "Material": "6061-T6"})
```

## Drawing to CAD
- **DXF/DWG:** `dxf_import(path, on="front")` puts the geometry into one sketch. A DXF of a single profile works best. A full drawing sheet also brings in the border and title block, which you'd then delete or crop.
- **Image or PDF blueprints:** no tool needed. Give Claude the image. It reads the dimensions and rebuilds the part with `sketch`, `extrude` and the other part tools.
