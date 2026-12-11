"""Small shared helpers for tool modules. All run on the COM thread."""
from __future__ import annotations

import math
from contextlib import contextmanager
from typing import TypedDict

import pythoncom
from win32com.client import VARIANT

from . import com
from .com import SWError, cast

MM, DEG = 0.001, math.pi / 180
DOC_KIND = {1: "part", 2: "assembly", 3: "drawing"}


class Sel(TypedDict, total=False):
    """One entity to select. Either name+type, or type+at (a point on the face/edge/vertex, mm).
    type: PLANE, FACE, EDGE, VERTEX, SKETCH, SKETCHSEGMENT, BODYFEATURE, COMPONENT, AXIS,
    SOLIDBODY, SURFACEBODY, DATUMPOINT, EXTSKETCHPOINT, DRAWINGVIEW. mark: selection mark some features need."""
    name: str
    type: str
    at: list[float]
    mark: int
    component: str


def pt(p) -> list[float]:
    return [float(v) * MM for v in p]


def to_mm(p) -> list[float]:
    return [v / MM for v in p]


def doc(title: str | None = None, kind: str | None = None):
    """IModelDoc2 for title (or the active doc). kind='part'|'assembly'|'drawing' checks the type."""
    app = com.sw()
    if title:
        m = app.GetOpenDocumentByName(title)
        if m is None:  # allow titles without extension
            m = next((d for d in _docs(app) if d.GetTitle().rsplit(".", 1)[0].lower() == title.rsplit(".", 1)[0].lower()), None)
        if m is None:
            raise SWError(f"No open document named {title!r}", hint="Call doc_list.")
    else:
        m = app.ActiveDoc
        if m is None:
            raise SWError("No active document", hint="Call doc_new or doc_open first.")
    m = cast(m, "IModelDoc2")
    if kind and DOC_KIND.get(m.GetType()) != kind:
        raise SWError(f"{m.GetTitle()} is a {DOC_KIND.get(m.GetType())}, need a {kind}")
    return m


def _docs(app):
    d = app.GetFirstDocument()
    while d is not None:
        d = cast(d, "IModelDoc2")
        yield d
        d = d.GetNext()


def docs():
    return list(_docs(com.sw()))


RAY_TYPES = {"FACE": ("swSelFACES", "IFace2"), "EDGE": ("swSelEDGES", "IEdge"), "VERTEX": ("swSelVERTICES", "IVertex")}
DIRS = [(0, 1, 0), (0, -1, 0), (1, 0, 0), (-1, 0, 0), (0, 0, 1), (0, 0, -1)]


def _on_point(sm, typ: str, p) -> bool:
    """Is the most recently selected entity really at p (within 0.01 mm)?"""
    n = sm.GetSelectedObjectCount2(-1)
    ent = cast(sm.GetSelectedObject6(n, -1), RAY_TYPES[typ][1])
    comp = sm.GetSelectedObjectsComponent4(n, -1)
    if comp is not None:  # in an assembly, entity geometry is in its component's own coordinates
        mu = cast(com.sw().GetMathUtility(), "IMathUtility")
        xf = cast(cast(comp, "IComponent2").Transform2, "IMathTransform").Inverse()
        p = cast(cast(mu.CreatePoint(doubles(p)), "IMathPoint").MultiplyTransform(xf), "IMathPoint").ArrayData
    q = ent.GetPoint() if typ == "VERTEX" else ent.GetClosestPointOn(*p)
    return q is not None and sum((q[i] - p[i]) ** 2 for i in range(3)) <= 1e-10


def _select_by_ray(model, typ: str, p, append: bool, mark: int) -> bool:
    """Fallback for point picks SelectByID2 misses (it ray-picks along the view, which headless
    instances don't really have). Shoot short rays at p from 6 sides; keep a hit that lies on p."""
    ext, sm = model.Extension, cast(model.SelectionManager, "ISelectionMgr")
    for d in DIRS:
        start = [p[i] + d[i] * 1e-3 for i in range(3)]
        if not ext.SelectByRay(*start, -d[0], -d[1], -d[2], 2e-4, getattr(com.C, RAY_TYPES[typ][0]), append, mark, 0):
            continue
        if _on_point(sm, typ, p):
            return True
        sm.DeSelect2(sm.GetSelectedObjectCount2(-1), -1)
    return False


def select(model, items: list[Sel] | None, clear: bool = True, append: bool = False):
    """Select items in order. Raises with the item that failed."""
    if clear and not append:
        model.ClearSelection2(True)
    ext = model.Extension
    for i, it in enumerate(items or []):
        x, y, z = pt(it.get("at", (0, 0, 0)))
        typ, add, mark = it.get("type", "").upper(), append or i > 0, int(it.get("mark", 0))
        ok = ext.SelectByID2(it.get("name", ""), typ, x, y, z, add, mark, None, 0)
        if "at" in it and typ in RAY_TYPES:
            # Headless SelectByID2 can report success on the wrong entity (e.g. the opposite edge of a
            # tube, seen along the view): verify the pick and fall back to rays.
            sm = cast(model.SelectionManager, "ISelectionMgr")
            if ok and not _on_point(sm, typ, (x, y, z)):
                sm.DeSelect2(sm.GetSelectedObjectCount2(-1), -1)
                ok = False
            ok = ok or _select_by_ray(model, typ, (x, y, z), add, mark)
        if not ok:
            raise SWError(f"Could not select {dict(it)}",
                          hint="Check the name with model_info, or that the point lies on the entity (mm).")


def sel_count(model) -> int:
    return cast(model.SelectionManager, "ISelectionMgr").GetSelectedObjectCount2(-1)


def _as_feature(obj):
    """The returned object as an IFeature, or None if it is something else (IRefPlane, ...), which a
    relabelled dispatch can't call. Don't fall back to "last feature" first: sheet metal keeps FlatPattern last."""
    try:
        f = cast(obj, "IFeature")
        return f if isinstance(f.Name, str) and isinstance(f.GetTypeName2(), str) else None
    except Exception:
        return None


def feat_out(model, feat, what: str) -> dict:
    """Turn a created feature (or None) into a result, with the feature's own error code if any."""
    if feat is None:
        model.ClearSelection2(True)
        raise SWError(f"{what} failed (SolidWorks returned nothing)",
                      hint="Usually wrong/missing selections or geometry that can't be built. Check model_info(errors).")
    f = _as_feature(feat) or last_feat(model)
    code, warn = f.GetErrorCode2()
    out = {"feature": f.Name, "type": f.GetTypeName2()}
    if code:
        out["error" if not warn else "warning"] = com.ENUMS.get("swFeatureError_e", {}).get(code, code)
    model.ClearSelection2(True)
    return out


def whats_wrong(model) -> list[dict]:
    ext = model.Extension
    if not ext.GetWhatsWrongCount():
        return []
    _, feats, codes, warns = ext.GetWhatsWrong()
    names = com.ENUMS.get("swFeatureError_e", {})
    return [{"feature": cast(f, "IFeature").Name, "error": names.get(c, c), "warning": bool(w)}
            for f, c, w in zip(feats or (), codes or (), warns or ())]


@contextmanager
def fast(model):
    """Suspend graphics and feature-tree updates during batch work (big speed-up on large models)."""
    view = model.ActiveView
    fm = model.FeatureManager
    try:
        if view is not None:
            cast(view, "IModelView").EnableGraphicsUpdate = False
        fm.EnableFeatureTree = False
        yield
    finally:
        fm.EnableFeatureTree = True
        if view is not None:
            cast(view, "IModelView").EnableGraphicsUpdate = True


def doubles(vals):
    """SAFEARRAY of doubles (SolidWorks rejects VARIANT arrays of variants for numeric input)."""
    return VARIANT(pythoncom.VT_ARRAY | pythoncom.VT_R8, [float(v) for v in vals])


def dispatches(objs):
    return VARIANT(pythoncom.VT_ARRAY | pythoncom.VT_DISPATCH, [getattr(o, "_oleobj_", o) for o in objs])


def last_feat(model):
    """Newest feature. Sheet metal keeps Flat-Pattern last and inserts new features above it."""
    f = model.FeatureByPositionReverse(0)
    if f is not None and cast(f, "IFeature").GetTypeName2() == "FlatPattern":
        f = model.FeatureByPositionReverse(1)
    return cast(f, "IFeature") if f is not None else None


def new_feat(model, before, what: str):
    """For API calls that return nothing: the newest feature, if it changed."""
    f = last_feat(model)
    if f is None or (before is not None and f.Name == before.Name):
        return feat_out(model, None, what)
    return feat_out(model, f, what)


def decode(enum: str, value: int) -> list[str] | str | int:
    """Name of value in a swconst enum; bitmask enums decode to a list of flag names."""
    names = com.ENUMS.get(enum, {})
    if value in names:
        return names[value]
    flags = [n for v, n in names.items() if v and v & (v - 1) == 0 and value & v]
    return flags or value
