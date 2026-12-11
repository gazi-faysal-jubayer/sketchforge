"""Drawings (blueprints) from models, and the reverse: DXF/DWG drawings into part sketches."""
from __future__ import annotations

import glob
import os
from typing import Literal

from .. import com
from ..app import tool
from ..com import SWError, cast
from ..helpers import MM, doc, doubles, pt
from .core import NATIVE
from .sketch import as_sel

VIEWS = {"front": "*Front", "back": "*Back", "left": "*Left", "right": "*Right", "top": "*Top",
         "bottom": "*Bottom", "iso": "*Isometric", "trimetric": "*Trimetric", "dimetric": "*Dimetric"}
# Where named views go on the sheet (fractions of width, height); third-angle layout.
SLOTS = {"front": (0.28, 0.45), "top": (0.28, 0.78), "right": (0.60, 0.45), "iso": (0.72, 0.75),
         "left": (0.08, 0.45), "bottom": (0.28, 0.15), "back": (0.85, 0.45), "trimetric": (0.72, 0.75),
         "dimetric": (0.72, 0.75)}


def _model_path(model: str) -> str:
    if os.path.splitext(model)[1].lower() in NATIVE and os.path.exists(model):
        return os.path.realpath(model)  # long form; SolidWorks treats an 8.3 path as another file
    m = doc(model)
    path = m.GetPathName()
    if not path:
        raise SWError(f"{model} has never been saved", hint="doc_save(path=...) the model first; drawings reference files.")
    if m.GetSaveFlag():
        m.Save3(com.C.swSaveAsOptions_Silent, 0, 0)  # drawing shows the saved state
    return path


def _views(drw):
    """(name, IView) for model views on the current sheet (skips the sheet itself)."""
    v = drw.GetFirstView()
    v = cast(v, "IView").GetNextView() if v is not None else None
    while v is not None:
        v = cast(v, "IView")
        yield v.GetName2(), v
        v = v.GetNextView()


def _view(drw, name: str | None):
    for n, v in _views(drw):
        if name is None or n == name:
            return v
    raise SWError(f"No view {name!r}", hint="drawing_info lists views.")


def _to_sheet(view, p_mm):
    """Model point (mm) -> sheet point (m)."""
    mu = cast(com.sw().GetMathUtility(), "IMathUtility")
    xf = view.ModelToViewTransform
    q = cast(cast(mu.CreatePoint(doubles(pt(p_mm))), "IMathPoint").MultiplyTransform(xf), "IMathPoint").ArrayData
    return q[0], q[1]


def _bom_template(app) -> str:
    # GetExecutablePath returns the install folder on SW 2026 (not the exe); also honour the
    # BOM-template locations set in SolidWorks options.
    exe = app.GetExecutablePath() or ""
    roots = [exe, os.path.dirname(exe)]
    roots += (app.GetUserPreferenceStringValue(com.C.swFileLocationsBOMTemplates) or "").split(";")
    for r in filter(None, roots):
        hits = glob.glob(os.path.join(r, "bom-standard.sldbomtbt")) + \
            glob.glob(os.path.join(r, "lang", "*", "bom-standard.sldbomtbt"))
        if hits:
            return hits[0]
    raise SWError("BOM template bom-standard.sldbomtbt not found", hint="Check Tools > Options > File Locations > BOM Templates.")

def _dimension(m, drw) -> int:
    """Model dimensions first; views still bare after that get drawing auto-dimensions (baseline)."""
    C = com.C
    drw.InsertModelAnnotations3(C.swImportModelItemsFromEntireModel,
                                C.swInsertDimensionsMarkedForDrawing | C.swInsertholeCallout, True, False, False, False)
    for name, v in _views(drw):
        if v.GetDimensionCount4() == 0 and v.GetOrientationName() not in ("*Isometric", "*Trimetric", "*Dimetric"):
            drw.ActivateView(name)
            drw.AutoDimension(C.swAutodimEntitiesAll, C.swAutodimSchemeBaseline, C.swAutodimHorizontalPlacementBelow,
                              C.swAutodimSchemeBaseline, C.swAutodimVerticalPlacementLeft)
    m.ClearSelection2(True)
    return sum(v.GetDimensionCount4() for _, v in _views(drw))


@tool
def drawing_create(model: str, views: list[Literal["front", "back", "left", "right", "top", "bottom", "iso",
                                                   "trimetric", "dimetric"]] | None = None,
                   sheet: Literal["A4", "A3", "A2", "A1", "A0", "A", "B", "C", "D", "E"] = "A3",
                   scale: str | None = None, dimensions: bool = True, bom: bool = False,
                   template: str | None = None) -> dict:
    """Make a drawing of a saved part/assembly (path or open title). Default views: aligned front/top/right
    (third angle) + isometric. scale like '1:2' (default: SolidWorks picks). dimensions imports the model's
    dimensions; bom adds a BOM + balloons (assemblies). Title block fields come from the model's custom
    properties (doc_props). Export with doc_save(path='x.pdf'|'x.dxf'|'x.dwg')."""
    app = com.sw()
    path = _model_path(model)
    template = template or app.GetUserPreferenceStringValue(com.C.swDefaultTemplateDrawing)
    d = app.NewDocument(template, getattr(com.C, f"swDwgPaper{sheet}size"), 0, 0)
    if d is None:
        raise SWError("Could not create drawing", hint="Check the drawing template.")
    m = cast(d, "IModelDoc2")
    com.own(m)
    drw = cast(d, "IDrawingDoc")
    sh = cast(drw.GetCurrentSheet(), "ISheet")
    _, w, h = sh.GetSize(0.0, 0.0)
    if scale:
        num, den = (float(x) for x in scale.split(":"))
        sh.SetScale(num, den, True, False)
    views = views or ["front", "top", "right", "iso"]
    standard = {"front", "top", "right"} <= set(views)
    if standard and not drw.Create3rdAngleViews2(path):
        raise SWError("Could not create standard views", hint="Is the model file valid and saved?")
    for v in views:
        if standard and v in ("front", "top", "right"):
            continue
        x, y = SLOTS[v]
        if drw.CreateDrawViewFromModelView3(path, VIEWS[v], x * w, y * h, 0) is None:
            raise SWError(f"Could not create {v} view")
    out = {"title": m.GetTitle(), "sheet": sheet, "views": [n for n, _ in _views(drw)]}
    if dimensions:
        out["dimensions"] = _dimension(m, drw)
    if bom:
        if os.path.splitext(path)[1].lower() != ".sldasm":
            raise SWError("bom=True needs an assembly")
        first = _view(drw, None)
        t = first.InsertBomTable4(False, 0.01, h - 0.01, com.C.swBOMConfigurationAnchor_TopLeft,
                                  com.C.swBomType_TopLevelOnly, "", _bom_template(app), False,
                                  com.C.swNumberingType_Detailed, False)
        if t is None:
            raise SWError("BOM insert failed")
        out["bom"] = True
        drw.AutoBalloon5(drw.CreateAutoBalloonOptions())
    m.EditRebuild3()
    out["scale"] = "{:g}:{:g}".format(*sh.GetProperties2()[2:4])
    return out


@tool
def drawing_info(title: str | None = None) -> dict:
    """Sheets, scale and views (name, referenced model, view scale, sheet position mm) of a drawing."""
    m = doc(title, "drawing")
    drw = cast(m, "IDrawingDoc")
    sh = cast(drw.GetCurrentSheet(), "ISheet")
    views = [{"name": n, "model": os.path.basename(v.GetReferencedModelName() or ""), "scale": v.ScaleDecimal,
              "at_mm": [c / MM for c in v.Position]} for n, v in _views(drw)]
    return {"sheets": list(drw.GetSheetNames()), "size_mm": [s / MM for s in sh.GetSize(0.0, 0.0)[1:]], "views": views}


@tool
def section_view(view: str, through: list[float], label: str = "A", title: str | None = None) -> dict:
    """Section view cut along a line through the model. through = [x1,y1,z1,x2,y2,z2] in model mm
    (both points in the view's plane, e.g. across the part in the front view). Placed beside the parent."""
    m = doc(title, "drawing")
    drw = cast(m, "IDrawingDoc")
    v = _view(drw, view)
    drw.ActivateView(view)
    (x1, y1), (x2, y2) = _to_sheet(v, through[:3]), _to_sheet(v, through[3:])
    dx, dy = x2 - x1, y2 - y1
    k = 0.005 / max((dx * dx + dy * dy) ** 0.5, 1e-9)  # stick out 5 mm past each end
    sk = m.SketchManager
    seg = sk.CreateLine(x1 - dx * k, y1 - dy * k, 0, x2 + dx * k, y2 + dy * k, 0)
    if seg is None:
        raise SWError("Could not draw the section line")
    m.ClearSelection2(True)
    cast(seg, "ISketchSegment").Select4(False, None)
    px, py = v.Position
    sv = drw.CreateSectionViewAt5(px + 0.12, py, 0, label, 0, None, 0)
    if sv is None:
        raise SWError("Section view failed", hint="The line must cross the part in that view.")
    m.EditRebuild3()
    return {"view": cast(sv, "IView").GetName2()}


@tool
def detail_view(view: str, center: list[float], radius: float, scale: float = 2.0, label: str = "B",
                title: str | None = None) -> dict:
    """Enlarged detail of a circular region: center [x,y,z] model mm, radius mm (model size), scale vs parent."""
    m = doc(title, "drawing")
    drw = cast(m, "IDrawingDoc")
    v = _view(drw, view)
    drw.ActivateView(view)
    cx, cy = _to_sheet(v, center)
    seg = m.SketchManager.CreateCircleByRadius(cx, cy, 0, radius * MM * v.ScaleDecimal)
    if seg is None:
        raise SWError("Could not draw the detail circle")
    m.ClearSelection2(True)
    cast(seg, "ISketchSegment").Select4(False, None)
    vs = v.ScaleDecimal * scale
    dv = drw.CreateDetailViewAt4(cx + 0.12, cy, 0, com.C.swDetViewSTANDARD, vs, 1.0, label, 0, True, False, False, 5)
    if dv is None:
        raise SWError("Detail view failed")
    m.EditRebuild3()
    return {"view": cast(dv, "IView").GetName2()}


@tool
def dxf_import(path: str, on: str | dict = "front", title: str | None = None) -> dict:
    """Drawing -> CAD: import a DXF/DWG into a part as a sketch on a plane/face (then extrude/revolve it).
    For image blueprints, read the image and use sketch(...) with the dimensions you see instead."""
    m = doc(title, "part")
    path = os.path.realpath(path)
    if not os.path.exists(path):
        raise SWError(f"File not found: {path}")
    from ..helpers import last_feat, select
    select(m, [as_sel(m, on)])
    before = last_feat(m).Name
    f = m.FeatureManager.InsertDwgOrDxfFile(path)
    after = last_feat(m)
    if not f and after.Name == before:
        raise SWError("DXF/DWG import failed", hint="Check the file opens in SolidWorks; layers may be empty.")
    return {"sketch": after.Name, "type": after.GetTypeName2()}
