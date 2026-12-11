"""Sketches and reference planes: the base every feature (part, sheet metal, weldment, surface) builds on."""
from __future__ import annotations

from typing import Literal

from .. import com
from ..app import tool
from ..com import SWError, cast
from ..helpers import DEG, MM, Sel, doc, doubles, feat_out, last_feat, select

PLANE_ALIASES = {"front": 0, "xy": 0, "front plane": 0, "top": 1, "xz": 1, "top plane": 1,
                 "right": 2, "yz": 2, "right plane": 2}


def plane_name(model, name: str) -> str:
    """Map front/top/right (or XY/XZ/YZ) to the real plane name, whatever the template language."""
    idx = PLANE_ALIASES.get(name.lower())
    if idx is None:
        return name
    f, planes = model.FirstFeature(), []
    while f is not None and len(planes) < 3:
        f = cast(f, "IFeature")
        if f.GetTypeName2() == "RefPlane":
            planes.append(f.Name)
        f = f.GetNextFeature()
    return planes[idx] if idx < len(planes) else name


def as_sel(model, on: str | Sel) -> Sel:
    if isinstance(on, str):
        return {"name": plane_name(model, on), "type": "PLANE"}
    return on


def _draw(sk, ent: dict, three_d: bool):
    kind, v = next((k, v) for k, v in ent.items() if k not in ("construction", "ccw"))
    v = [float(x) * MM for x in v] if kind not in ("polygon",) else [float(x) * MM for x in v[:3]] + [int(v[3])]
    n = 3 if three_d else 2

    def P(i):  # i-th point as (x, y, z)
        return (v[i * n], v[i * n + 1], v[i * n + 2] if three_d else 0.0)

    if kind in ("line", "centerline"):
        segs = [(sk.CreateLine if kind == "line" else sk.CreateCenterLine)(*P(0), *P(1))]
    elif kind == "polyline":  # connected lines through all points; close by repeating the first point
        segs = [sk.CreateLine(*P(i), *P(i + 1)) for i in range(len(v) // n - 1)]
    elif kind == "rect":
        segs = list(sk.CreateCornerRectangle(v[0], v[1], 0, v[2], v[3], 0) or [])
    elif kind == "crect":
        cx, cy, w, h = v
        segs = list(sk.CreateCenterRectangle(cx, cy, 0, cx + w / 2, cy + h / 2, 0) or [])
    elif kind == "circle":
        segs = [sk.CreateCircleByRadius(v[0], v[1], 0, v[2])]
    elif kind == "arc":
        segs = [sk.CreateArc(v[0], v[1], 0, v[2], v[3], 0, v[4], v[5], 0, 1 if ent.get("ccw", True) else -1)]
    elif kind == "polygon":
        segs = list(sk.CreatePolygon(v[0], v[1], 0, v[0] + v[2], v[1], 0, v[3], True) or [])
    elif kind == "slot":
        segs = [sk.CreateSketchSlot(com.C.swSketchSlotCreationType_line, com.C.swSketchSlotLengthType_CenterCenter,
                                    v[4], v[0], v[1], 0, v[2], v[3], 0, 0, 0, 0, 1, False)]
    elif kind == "spline":
        pts = [c for i in range(len(v) // n) for c in P(i)]
        segs = [sk.CreateSpline2(doubles(pts), True)]
    elif kind == "point":
        segs = [sk.CreatePoint(*P(0))]
    else:
        raise SWError(f"Unknown sketch entity {kind!r}",
                      hint="Use line, polyline, centerline, rect, crect, circle, arc, polygon, slot, spline, point.")
    if any(s is None for s in segs) or not segs:
        raise SWError(f"Could not draw {ent}", hint="Zero-length or self-overlapping geometry?")
    if ent.get("construction"):
        for s in segs:
            cast(s, "ISketchSegment").ConstructionGeometry = True
    return len(segs)


@tool
def sketch(entities: list[dict], on: str | Sel = "front", title: str | None = None) -> dict:
    """Create a sketch and exit it. Returns its name for extrude/revolve/etc.
    on: 'front'|'top'|'right' (or XY/XZ/YZ), a plane/feature name, a face {'type':'FACE','at':[x,y,z]}, or '3D' for a 3D sketch.
    entities (mm, sketch coordinates; 3D sketch: give x,y,z per point), each one key:
      line [x1,y1,x2,y2] · polyline [x1,y1,x2,y2,...] · centerline [x1,y1,x2,y2] · rect [x1,y1,x2,y2] ·
      crect [cx,cy,w,h] · circle [cx,cy,r] · arc [cx,cy,x1,y1,x2,y2] (+'ccw':false) ·
      polygon [cx,cy,r,sides] · slot [x1,y1,x2,y2,width] · spline [x1,y1,x2,y2,...] · point [x,y].
    Add 'construction':true to any entity. Sketch axes: front (x,y)=(X,Y); top (x,y)=(X,-Z); right (x,y)=(-Z,Y).
    The returned frame gives the sketch origin/axes in model mm, useful for sketches on faces."""
    m = doc(title)
    three_d = isinstance(on, str) and on.upper() == "3D"
    sk = m.SketchManager
    if three_d:
        m.ClearSelection2(True)
        sk.Insert3DSketch(True)
    else:
        select(m, [as_sel(m, on)])
        sk.InsertSketch(True)
    active = sk.ActiveSketch
    if active is None:
        raise SWError("Could not start a sketch there", hint="Pick a plane or a planar face.")
    s = cast(active, "ISketch")
    sk.AddToDB, sk.DisplayWhenAdded = True, False  # exact coordinates, no snapping; faster
    try:
        count = sum(_draw(sk, e, three_d) for e in entities)
    finally:
        sk.AddToDB, sk.DisplayWhenAdded = False, True
        sk.Insert3DSketch(True) if three_d else sk.InsertSketch(True)
    out = {"sketch": last_feat(m).Name, "segments": count}
    if not three_d:
        d = s.ModelToSketchTransform.Inverse().ArrayData
        out["frame"] = {"origin_mm": [d[9] / MM, d[10] / MM, d[11] / MM], "x_axis": list(d[0:3]), "y_axis": list(d[3:6])}
    m.ClearSelection2(True)
    return out


@tool
def ref_plane(base: str | Sel, offset: float = 0.0, angle: float | None = None, axis: Sel | None = None,
              flip: bool = False, title: str | None = None) -> dict:
    """Reference plane offset (mm) from a plane/face, or at angle (deg) to it about an axis/edge (axis=Sel)."""
    m = doc(title)
    C = com.C
    items = [as_sel(m, base)]
    if angle is not None:
        if not axis:
            raise SWError("angle needs axis=", hint="e.g. {'type':'EDGE','at':[x,y,z]} or an axis name.")
        items.append(axis)
        c1, v1, c2 = C.swRefPlaneReferenceConstraint_Angle, angle * DEG, C.swRefPlaneReferenceConstraint_Coincident
    else:
        c1, v1, c2 = C.swRefPlaneReferenceConstraint_Distance, abs(offset) * MM, 0
    if flip or offset < 0:
        c1 |= C.swRefPlaneReferenceConstraint_OptionFlip
    select(m, items)
    f = m.FeatureManager.InsertRefPlane(c1, v1, c2, 0, 0, 0)
    return feat_out(m, f, "Reference plane")
