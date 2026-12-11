# Assemblies

| Tool | What it does | Status |
|---|---|---|
| `asm_insert` | Inserts a saved part or assembly at a point (mm). `fix=true` grounds it; do this for the base component. | verified |
| `asm_components` | Lists each component's name, file, origin (mm), fixed and suppressed state. Paged for big assemblies. | verified |
| `mate` | Coincident, concentric, parallel, perpendicular, tangent, distance, angle or lock. Alignment is closest, aligned or anti-aligned. | verified (concentric, coincident, parallel by component reference) |
| `asm_fix` | Fixes or floats a component. | verified |
| `component_pattern` | Linear or circular pattern of components. Instances share one file. | verified |
| `interference` | Lists clashing components and the overlap volume (mmÂ³). | verified (no-clash case) |

## Picking geometry in an assembly
- **Faces and edges by point**, in assembly coordinates: `{"type":"FACE","at":[x,y,z]}`. Use `asm_components` to see where each component's origin is. **Read positions again after each mate**, because mates move parts.
- **Reference geometry by component**: `{"component":"Pin-1","name":"Right Plane","type":"PLANE"}`.
- **Components**: use the name from `asm_insert` or `asm_components`, for example `Pin-1`. The order of `asm_components` is not the insertion order.

## Typical flow
```text
asm_insert(path="plate.SLDPRT", fix=true)                  -> Plate-1
asm_insert(path="pin.SLDPRT", at=[200,50,0])               -> Pin-1
mate(kind="concentric", a={"type":"FACE","at":<hole wall>}, b={"type":"FACE","at":<pin side>})
mate(kind="coincident", a={"type":"FACE","at":<plate top>}, b={"type":"FACE","at":<pin bottom>})
component_pattern(components=["Pin-1"], count=4, spacing=30, direction={"type":"EDGE","at":<plate edge>})
interference()
```

## Large assemblies
- Open with `doc_open(path, mode="lightweight")`. It loads in seconds instead of minutes. Use `ldr` (Large Design Review) for read-only review.
- Use `component_pattern` instead of inserting many copies. Instances share one file and need no mates.
- `asm_components` is paged (`offset` and `limit`). Raise `SKETCHFORGE_TIMEOUT` if rebuilds take longer than 5 minutes.
