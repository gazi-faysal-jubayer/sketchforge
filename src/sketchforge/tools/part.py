"""Part features: extrude, revolve, sweep, loft, fillet, chamfer, shell, holes, material, equations."""
from __future__ import annotations

from typing import Literal

from .. import com
from ..app import tool
from ..com import SWError, cast
from ..helpers import DEG, MM, Sel, doc, doubles, feat_out, last_feat, new_feat, pt, select

END = {"blind": "swEndCondBlind", "through_all": "swEndCondThroughAll", "mid_plane": "swEndCondMidPlane",
       "up_to_next": "swEndCondUpToNext", "through_all_both": "swEndCondThroughAllBoth"}


def _sketch_sel(m, name: str | None) -> Sel:
    if not name:  # only the newest feature is a safe default
        f = last_feat(m)
        if f is None or f.GetTypeName2() not in ("ProfileFeature", "3DProfileFeature"):
            raise SWError("No sketch given and the last feature is not a sketch", hint="Pass sketch='Sketch1'.")
        name = f.Name
    return {"name": name, "type": "SKETCH"}


@tool
def extrude(depth: float = 10.0, sketch: str | None = None, cut: bool = False,
            end: Literal["blind", "through_all", "mid_plane", "up_to_next", "through_all_both"] = "blind",
            reverse: bool = False, depth2: float | None = None, draft: float = 0.0, merge: bool = True,
            title: str | None = None) -> dict:
    """Extrude a sketch (default: the last one) as a boss, or cut=True to remove material. mm/deg.
    reverse flips direction; depth2 extrudes the other way too; draft tapers the walls."""
    m = doc(title, "part")
    select(m, [_sketch_sel(m, sketch)])
    t1 = getattr(com.C, END[end])
    sd = depth2 is None
    d1, d2, dr = depth * MM, (depth2 or 0) * MM, draft * DEG
    fm = m.FeatureManager
    if cut:
        f = fm.FeatureCut4(sd, False, reverse, t1, 0, d1, d2, bool(draft), False, False, False, dr, 0,
                           False, False, False, False, False, True, True, True, True, False, 0, 0, False, False)
    else:
        f = fm.FeatureExtrusion3(sd, False, reverse, t1, 0, d1, d2, bool(draft), False, False, False, dr, 0,
                                 False, False, False, False, merge, True, True, 0, 0, False)
    return feat_out(m, f, "Cut" if cut else "Extrude")


@tool
def revolve(angle: float = 360.0, sketch: str | None = None, cut: bool = False, axis: Sel | None = None,
            reverse: bool = False, title: str | None = None) -> dict:
    """Revolve a sketch about its centerline (or axis=Sel, e.g. an axis/edge). angle in degrees."""
    m = doc(title, "part")
    items = [_sketch_sel(m, sketch)]
    if axis:
        items.append({**axis, "mark": axis.get("mark", 4)})
    select(m, items)
    f = m.FeatureManager.FeatureRevolve2(True, True, False, cut, reverse, False, 0, 0, angle * DEG, 0,
                                         False, False, 0, 0, 0, 0, 0, True, True, True)
    return feat_out(m, f, "Revolve")


@tool
def sweep(path: str, profile: str | None = None, circular_diameter: float | None = None, cut: bool = False,
          title: str | None = None) -> dict:
    """Sweep a profile sketch along a path sketch. Or skip profile and give circular_diameter (mm)
    for a round section (pipes, wires, springs)."""
    m = doc(title, "part")
    if not profile and not circular_diameter:
        raise SWError("Give profile= or circular_diameter=")
    items = [{"name": path, "type": "SKETCH", "mark": 4}]
    if profile:
        items.insert(0, {"name": profile, "type": "SKETCH", "mark": 1})
    select(m, items)
    circ, dia = bool(circular_diameter and not profile), (circular_diameter or 0) * MM
    fm = m.FeatureManager
    if cut:
        f = fm.InsertCutSwept5(False, True, 0, False, False, 0, 0, False, 0, 0, 0, 0, True, True, 0, True,
                               True, True, False, circ, dia, 0)
    else:
        f = fm.InsertProtrusionSwept4(False, True, 0, False, False, 0, 0, False, 0, 0, 0, 0, True, True, True, 0,
                                      True, circ, dia, 0)
    return feat_out(m, f, "Sweep")


@tool
def loft(profiles: list[str], guides: list[str] | None = None, cut: bool = False, closed: bool = False,
         title: str | None = None) -> dict:
    """Loft through profile sketches in order (each on its own plane; see ref_plane). Optional guide curve sketches."""
    m = doc(title, "part")
    if len(profiles) < 2:
        raise SWError("A loft needs at least 2 profiles")
    select(m, [{"name": p, "type": "SKETCH", "mark": 1} for p in profiles] +
              [{"name": g, "type": "SKETCH", "mark": 2} for g in guides or ()])
    fm = m.FeatureManager
    if cut:
        f = fm.InsertCutBlend(closed, True, False, 1.0, 0, 0, False, 0, 0, 0, True, True)
    else:
        f = fm.InsertProtrusionBlend2(closed, True, False, 1.0, 0, 0, 1, 1, True, True, False, 0, 0, 0, True, True, True, 0)
    return feat_out(m, f, "Loft")


@tool
def fillet(radius: float, edges: list[Sel], title: str | None = None) -> dict:
    """Constant-radius fillet (mm) on edges, or on all edges of faces. Pick by point:
    {'type':'EDGE','at':[x,y,z]} or {'type':'FACE','at':[x,y,z]}. Tangent edges propagate."""
    m = doc(title, "part")
    select(m, edges)
    C = com.C
    f = m.FeatureManager.FeatureFillet3(C.swFeatureFilletPropagate | C.swFeatureFilletUniformRadius, radius * MM,
                                        0, 0, 0, 0, 0, None, None, None, None, None, None, None)
    return feat_out(m, f, "Fillet")


@tool
def chamfer(distance: float, edges: list[Sel], angle: float = 45.0, distance2: float | None = None,
            title: str | None = None) -> dict:
    """Chamfer edges: distance x angle (deg), or distance x distance2 (mm)."""
    m = doc(title, "part")
    select(m, edges)
    C = com.C
    kind = C.swChamferDistanceDistance if distance2 is not None else C.swChamferAngleDistance
    f = m.FeatureManager.InsertFeatureChamfer(C.swFeatureChamferTangentPropagation, kind, distance * MM,
                                              angle * DEG, (distance2 or 0) * MM, 0, 0, 0)
    return feat_out(m, f, "Chamfer")


@tool
def shell(thickness: float, open_faces: list[Sel] | None = None, outward: bool = False,
          title: str | None = None) -> dict:
    """Hollow the part to a wall thickness (mm), removing open_faces (picked by point)."""
    m = doc(title, "part")
    select(m, open_faces or [])
    before = last_feat(m)
    m.InsertFeatureShell(thickness * MM, outward)
    return new_feat(m, before, "Shell")


@tool
def holes(face: Sel, at: list[list[float]], diameter: float, depth: float | None = None,
          cbore: list[float] | None = None, title: str | None = None) -> dict:
    """Round holes in a planar face at model points (mm, [x,y,z] on that face). depth None = through all.
    cbore=[diameter, depth] adds a counterbore. Light-weight: one sketch + one cut per step."""
    m = doc(title, "part")
    app = com.sw()
    mu = cast(app.GetMathUtility(), "IMathUtility")
    ext = m.Extension
    select(m, [face])
    # The pick point may be a hole centre, which the first cut removes: remember the face itself.
    pid = ext.GetPersistReference3(cast(m.SelectionManager, "ISelectionMgr").GetSelectedObject6(1, -1))

    def cut_circles(dia, dep):
        obj, _ = ext.GetObjectByPersistReference3(pid)
        m.ClearSelection2(True)
        if obj is None or not cast(obj, "IEntity").Select4(False, None):
            raise SWError("Lost the hole face after the previous cut")
        sk = m.SketchManager
        sk.InsertSketch(True)
        s = cast(sk.ActiveSketch, "ISketch")
        if s is None:
            raise SWError("Could not sketch on that face", hint="The face must be planar; check the point.")
        xf = s.ModelToSketchTransform
        sk.AddToDB = True
        try:
            for p in at:
                q = cast(cast(mu.CreatePoint(doubles(pt(p))), "IMathPoint").MultiplyTransform(xf), "IMathPoint").ArrayData
                sk.CreateCircleByRadius(q[0], q[1], 0, dia * MM / 2)
        finally:
            sk.AddToDB = False
            sk.InsertSketch(True)
        name = last_feat(m).Name
        select(m, [{"name": name, "type": "SKETCH"}])
        t1 = com.C.swEndCondThroughAll if dep is None else com.C.swEndCondBlind
        f = m.FeatureManager.FeatureCut4(True, False, False, t1, 0, (dep or 0) * MM, 0, False, False, False, False, 0, 0,
                                         False, False, False, False, False, True, True, True, True, False, 0, 0, False, False)
        return feat_out(m, f, "Hole cut")

    out = {"holes": cut_circles(diameter, depth)}
    if cbore:
        out["counterbore"] = cut_circles(cbore[0], cbore[1])
    return out


@tool
def material(name: str, database: str = "SOLIDWORKS Materials", title: str | None = None) -> dict:
    """Assign a material, e.g. 'AISI 304', '6061-T6 (SS)', 'ABS', 'Plain Carbon Steel'. Affects mass."""
    m = doc(title, "part")
    p = cast(m, "IPartDoc")
    p.SetMaterialPropertyName2("", database, name)
    got = p.GetMaterialPropertyName2("")
    got = got[0] if isinstance(got, tuple) else got
    if not got or got.lower() != name.lower():
        raise SWError(f"Material {name!r} not found in {database!r}",
                      hint="Names are exact, e.g. 'AISI 1020', '6061 Alloy', 'Brass'.")
    return {"material": got}


@tool
def equations(add: list[str] | None = None, title: str | None = None) -> dict:
    """Add equations / global variables, then list all. Examples: '"W" = 50',
    '"D1@Boss-Extrude1" = "W" / 2'. Values use document units (mm)."""
    m = doc(title)
    eqm = m.GetEquationMgr()
    bad = []
    for e in add or ():
        if eqm.Add2(-1, e, True) < 0:  # Add3 rejects everything via COM here
            bad.append(e)
    m.EditRebuild3()
    out = {"equations": [{"eq": eqm.Equation(i), "value": eqm.Value(i)} for i in range(eqm.GetCount())]}
    if bad:
        out["rejected"] = bad
    return out
