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


def select(model, items: list[Sel] | None, clear: bool = True, append: bool = False):
    """Select items in order. Raises with the item that failed."""
    if clear and not append:
        model.ClearSelection2(True)
    ext = model.Extension
    for i, it in enumerate(items or []):
        x, y, z = pt(it.get("at", (0, 0, 0)))
        ok = ext.SelectByID2(it.get("name", ""), it.get("type", "").upper(), x, y, z,
                             append or i > 0, int(it.get("mark", 0)), None, 0)
        if not ok:
            raise SWError(f"Could not select {dict(it)}",
                          hint="Check the name with model_info, or that the point lies on the entity (mm).")


def sel_count(model) -> int:
    return cast(model.SelectionManager, "ISelectionMgr").GetSelectedObjectCount2(-1)


def feat_out(model, feat, what: str) -> dict:
    """Turn a created feature (or None) into a result, with the feature's own error code if any."""
    if feat is None:
        model.ClearSelection2(True)
        raise SWError(f"{what} failed (SolidWorks returned nothing)",
                      hint="Usually wrong/missing selections or geometry that can't be built. Check model_info(errors).")
    # Creation APIs return varied objects (IRefPlane, ...) that can't be recast; the new feature is last.
    f = last_feat(model)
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
    f = model.FeatureByPositionReverse(0)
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
