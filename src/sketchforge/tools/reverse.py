"""Reverse engineering: import meshes and neutral CAD, repair, measure what a body is made of,
and dump a native model's feature tree + sketches as a recipe to rebuild or modify."""
from __future__ import annotations

import os
from collections import Counter
from typing import Literal

from .. import com
from ..app import tool
from ..com import SWError, cast
from ..helpers import DEG, MM, decode, doc, to_mm

UNITS = {"mm": "swMM", "cm": "swCM", "m": "swMETER", "in": "swINCHES"}


@tool
def import_model(path: str, mesh_as: Literal["solid", "surface", "graphics"] = "solid",
                 units: Literal["mm", "cm", "m", "in"] = "mm") -> dict:
    """Import STEP/IGES/Parasolid/ACIS/STL/OBJ/3MF/VRML into a new part. Meshes (STL/OBJ/3MF/VRML) become a
    solid (each facet a face; measurable, cut-able), surface, or lightweight graphics body. units: mesh units."""
    app = com.sw()
    path = os.path.realpath(path)
    if not os.path.exists(path):
        raise SWError(f"File not found: {path}")
    C = com.C
    kind = {"solid": C.swImportStlVrmlModelType_Solid, "surface": C.swImportStlVrmlModelType_Surface,
            "graphics": C.swImportStlVrmlModelType_Graphics}[mesh_as]
    app.SetUserPreferenceIntegerValue(C.swImportStlVrmlModelType, kind)
    app.SetUserPreferenceIntegerValue(C.swImportStlVrmlUnits, getattr(C, UNITS[units]))
    app.SetUserPreferenceToggle(C.swVrmlStlImportAsPSMesh, False)
    m, err = app.LoadFile4(path, "r", None, 0)
    if m is None:
        raise SWError(f"Import failed: {decode('swFileLoadError_e', err)}", code=err)
    m = cast(m, "IModelDoc2")
    com.own(m)
    p = cast(m, "IPartDoc") if m.GetType() == 1 else None
    out = {"title": m.GetTitle()}
    if p is not None:
        out["solids"] = len(p.GetBodies2(C.swSolidBody, False) or ())
        out["surfaces"] = len(p.GetBodies2(C.swSheetBody, False) or ())
    return out


@tool
def import_repair(title: str | None = None) -> dict:
    """Run Import Diagnostics: close gaps, fix bad faces of imported geometry."""
    m = doc(title, "part")
    res = cast(m, "IPartDoc").ImportDiagnosis(True, False, True, 0)
    m.EditRebuild3()
    return {"result": res}


def _face_kind(s):
    for k in ("Plane", "Cylinder", "Cone", "Sphere", "Torus"):
        if getattr(s, "Is" + k)():
            return k.lower()
    return "freeform"


def _face_normal(face, surf, q):
    """Outward (material-leaving) normal at q. Measured on SW 2026 over COM: FaceInSurfaceSense() is
    True when the face runs AGAINST the surface normal (hole: True, boss: False, same surface normal)."""
    n = list(surf.EvaluateAtPoint(*q)[0:3])
    return [-v for v in n] if face.FaceInSurfaceSense() else n


def _is_hole(face, surf, c) -> bool:
    """A cylinder face is a hole when its outward normal points toward the axis."""
    o, a = c[0:3], c[3:6]
    q = face.GetClosestPointOn(*o)[:3]
    n = _face_normal(face, surf, q)
    t = sum((q[i] - o[i]) * a[i] for i in range(3))
    radial = [q[i] - o[i] - t * a[i] for i in range(3)]
    return sum(n[i] * radial[i] for i in range(3)) < 0


@tool
def geometry_summary(title: str | None = None, max_items: int = 30) -> dict:
    """What a body is made of: face counts by type, holes and bosses (cylinders grouped by diameter,
    with axis and count), planar face normals, bounding box, volume. Use it to rebuild an imported or
    scanned part as clean features."""
    m = doc(title, "part")
    p = cast(m, "IPartDoc")
    bodies = [cast(b, "IBody2") for b in p.GetBodies2(com.C.swAllBodies, True) or ()]
    if not bodies:
        raise SWError("No bodies", hint="Graphics-only imports have no faces; re-import with mesh_as='solid'.")
    kinds, cyl, planes = Counter(), Counter(), Counter()
    for b in bodies:
        for f in b.GetFaces() or ():
            f = cast(f, "IFace2")
            s = cast(f.GetSurface(), "ISurface")
            k = _face_kind(s)
            kinds[k] += 1
            if k == "cylinder":
                c = s.CylinderParams  # origin(3), axis(3), radius
                axis = tuple(round(abs(a), 3) for a in c[3:6])
                hole = _is_hole(f, s, c)
                cyl[("hole" if hole else "boss", round(2 * c[6] / MM, 3), axis)] += 1
            elif k == "plane":
                n = s.PlaneParams[0:3]
                if f.FaceInSurfaceSense():  # same convention as _face_normal
                    n = [-v for v in n]
                planes[tuple(round(v, 3) for v in n)] += 1
    box = p.GetPartBox(True)
    out = {"bodies": len(bodies), "faces": dict(kinds), "bbox_mm": [to_mm(box[:3]), to_mm(box[3:])],
           "size_mm": [(box[i + 3] - box[i]) / MM for i in range(3)],
           "cylinders": [{"kind": k, "diameter_mm": d, "axis": list(a), "faces": n}
                         for (k, d, a), n in cyl.most_common(max_items)],
           "plane_normals": [{"normal": list(n), "faces": c} for n, c in planes.most_common(max_items)]}
    mp = m.Extension.CreateMassProperty()
    if mp is not None:
        out["volume_mm3"] = cast(mp, "IMassProperty").Volume / MM ** 3
    return out


def _sketch_entities(f) -> list[dict]:
    s = cast(f.GetSpecificFeature2(), "ISketch")
    out = []
    for seg in s.GetSketchSegments() or ():
        g = cast(seg, "ISketchSegment")
        t = g.GetType()
        e = {"construction": True} if g.ConstructionGeometry else {}
        try:
            if t == com.C.swSketchLINE:
                ln = cast(seg, "ISketchLine")
                a, b = cast(ln.GetStartPoint2(), "ISketchPoint"), cast(ln.GetEndPoint2(), "ISketchPoint")
                e["line"] = [a.X / MM, a.Y / MM, b.X / MM, b.Y / MM]
            elif t == com.C.swSketchARC:
                arc = cast(seg, "ISketchArc")
                c = cast(arc.GetCenterPoint2(), "ISketchPoint")
                if arc.IsCircle():
                    e["circle"] = [c.X / MM, c.Y / MM, arc.GetRadius() / MM]
                else:
                    a, b = cast(arc.GetStartPoint2(), "ISketchPoint"), cast(arc.GetEndPoint2(), "ISketchPoint")
                    e["arc"] = [c.X / MM, c.Y / MM, a.X / MM, a.Y / MM, b.X / MM, b.Y / MM]
            else:
                e[decode("swSketchSegments_e", t)] = {"length_mm": g.GetLength() / MM}
        except Exception:  # an exotic segment must not sink the whole recipe
            e["segment"] = {"type": decode("swSketchSegments_e", t), "length_mm": g.GetLength() / MM}
        out.append(e)
    return out


@tool
def feature_recipe(title: str | None = None, sketches: bool = True, limit: int = 200) -> dict:
    """Dump a native model as a rebuild recipe: every feature in order with its type and dimensions
    (mm/deg), and each sketch's entities in this server's sketch() format. Use it to understand, copy,
    or re-parameterise someone else's model."""
    m = doc(title)
    from .core import SKIP_FEATS
    steps, f, planes = [], m.FirstFeature(), 0
    while f is not None and len(steps) < limit:
        f = cast(f, "IFeature")
        t = f.GetTypeName2()
        planes += t == "RefPlane"
        if t not in SKIP_FEATS and not (t == "RefPlane" and planes <= 3):  # skip the 3 default planes
            step = {"name": f.Name, "type": t}
            dims, dd = {}, f.GetFirstDisplayDimension()
            while dd is not None:
                d = cast(cast(dd, "IDisplayDimension").GetDimension2(0), "IDimension")
                ang = d.GetType() == com.C.swDimensionParamTypeDoubleAngular
                dims[d.FullName] = d.SystemValue / (DEG if ang else MM)
                dd = f.GetNextDisplayDimension(dd)
            if dims:
                step["dims"] = dims
            if sketches and t in ("ProfileFeature", "3DProfileFeature"):
                step["entities"] = _sketch_entities(f)
            steps.append(step)
        f = f.GetNextFeature()
    return {"title": m.GetTitle(), "steps": steps}
