"""Session and document tools: connect, new/open/save/export/close, model info, dimensions, properties."""
from __future__ import annotations

import os
from typing import Literal

from .. import com
from ..app import tool
from ..com import SWError, cast
from ..helpers import DOC_KIND, MM, DEG, decode, doc, docs, to_mm, whats_wrong

NATIVE = {".sldprt": 1, ".sldasm": 2, ".slddrw": 3}
SKIP_FEATS = {"HistoryFolder", "SelectionSetFolder", "SensorFolder", "DocsFolder", "DetailCabinet", "EqnFolder",
              "MaterialFolder", "CommentsFolder", "FavoriteFolder", "SurfaceBodyFolder", "SolidBodyFolder",
              "InkMarkupFolder", "EnvFolder", "AmbientLight", "DirectionLight", "MateReferenceGroupFolder",
              "BlockFolder", "LiveSectionFolder", "MBDViewFolder", "DisplayStateFolder", "OriginProfileFeature"}


def _info(app) -> dict:
    return {"version": app.RevisionNumber(), "pid": com.state.pid, "mode": com.state.mode,
            "launched_by_server": com.state.launched}


def _doc_brief(m) -> dict:
    return {"title": m.GetTitle(), "kind": DOC_KIND.get(m.GetType(), m.GetType()), "path": m.GetPathName() or None,
            "dirty": bool(m.GetSaveFlag())}


@tool
def sw_status() -> dict:
    """Connection state and open documents. Does not start SolidWorks."""
    if com.state.app is None:
        return {"connected": False, "hint": "Any tool connects on first use (SWMCP_MODE, default auto)."}
    app = com.state.app
    active = app.ActiveDoc
    return {"connected": True, **_info(app), "docs": [_doc_brief(m) for m in docs()],
            "active": cast(active, "IModelDoc2").GetTitle() if active else None}


@tool(com_thread=False)
def sw_connect(mode: Literal["auto", "attach", "headless", "visible", "restart"] = "auto") -> dict:
    """Connect to SolidWorks. auto: attach to a running instance, else start one headless (invisible).
    attach: only a running instance. headless/visible: start one if none is running.
    restart: kill and restart the instance this server started (recovers from a stuck dialog)."""
    if mode == "restart":
        if not com.force_kill():
            raise SWError("Only an instance this server launched can be restarted", hint="Close dialogs in SolidWorks yourself.")
        com.wait_idle()
    return com.run(lambda: _info(com.connect(mode)))


@tool
def doc_new(kind: Literal["part", "assembly", "drawing"] = "part", template: str | None = None,
            sheet: Literal["A4", "A3", "A2", "A1", "A0", "A", "B", "C", "D", "E"] = "A3") -> dict:
    """Create a new document from the default (or given) template. sheet applies to drawings only."""
    app = com.sw()
    pref = {"part": com.C.swDefaultTemplatePart, "assembly": com.C.swDefaultTemplateAssembly,
            "drawing": com.C.swDefaultTemplateDrawing}[kind]
    template = template or app.GetUserPreferenceStringValue(pref)
    if not template or not os.path.exists(template):
        raise SWError(f"Template not found: {template!r}", hint="Pass template= a .prtdot/.asmdot/.drwdot path.")
    paper = getattr(com.C, f"swDwgPaper{sheet}size")
    m = app.NewDocument(template, paper, 0, 0)
    if m is None:
        raise SWError("NewDocument failed", hint="Check the template path and that SolidWorks has a valid license.")
    m = cast(m, "IModelDoc2")
    com.state.ours.add(m.GetTitle())
    return _doc_brief(m)


@tool
def doc_open(path: str, mode: Literal["full", "lightweight", "ldr", "viewonly"] = "full",
             readonly: bool = False, config: str = "") -> dict:
    """Open a document. Large files: assemblies with mode='lightweight' load far faster; 'ldr' (Large Design Review)
    and 'viewonly' are fastest but read-only. Non-native files (STEP, IGES, STL, Parasolid, DXF, ...) are imported."""
    app = com.sw()
    path = os.path.abspath(path)
    if not os.path.exists(path):
        raise SWError(f"File not found: {path}")
    ext = os.path.splitext(path)[1].lower()
    if ext not in NATIVE:
        m, err = app.LoadFile4(path, "r", None, 0)
        if m is None:
            raise SWError(f"Import failed: {decode('swFileLoadError_e', err)}", code=err)
        m = cast(m, "IModelDoc2")
        com.state.ours.add(m.GetTitle())
        return {**_doc_brief(m), "imported": True}
    C = com.C
    opts = C.swOpenDocOptions_Silent | (C.swOpenDocOptions_ReadOnly if readonly else 0)
    opts |= {"full": C.swOpenDocOptions_OverrideDefaultLoadLightweight, "lightweight": C.swOpenDocOptions_LoadLightweight,
             "ldr": C.swOpenDocOptions_ViewOnly, "viewonly": C.swOpenDocOptions_ViewOnly}[mode]
    already = app.GetOpenDocumentByName(path) is not None
    m, err, warn = app.OpenDoc6(path, NATIVE[ext], opts, config, 0, 0)
    if m is None:
        raise SWError(f"Open failed: {decode('swFileLoadError_e', err)}", code=err,
                      hint="swFutureVersion: file is from a newer SolidWorks. swFileNotFoundError: check path." if err else None)
    m = cast(m, "IModelDoc2")
    if not already:
        com.state.ours.add(m.GetTitle())
    out = _doc_brief(m)
    if warn:
        out["warnings"] = decode("swFileLoadWarning_e", warn)
    return out


@tool
def doc_save(path: str | None = None, title: str | None = None, copy: bool = False) -> dict:
    """Save the document. With path, save as / export by extension:
    .sldprt/.sldasm/.slddrw, .step/.stp, .igs/.iges, .x_t, .stl, .3mf, .obj, .pdf, .dxf, .dwg, .eprt/.edrw, .png/.jpg.
    copy=True keeps the open document pointing at its current file."""
    m = doc(title)
    C = com.C
    if not path:
        if not m.GetPathName():
            raise SWError("Document has never been saved", hint="Pass path=.")
        ok, err, warn = m.Save3(C.swSaveAsOptions_Silent, 0, 0)
    else:
        path = os.path.abspath(path)
        os.makedirs(os.path.dirname(path), exist_ok=True)
        opts = C.swSaveAsOptions_Silent | (C.swSaveAsOptions_Copy if copy else 0)
        old = m.GetTitle()
        ok, err, warn = m.Extension.SaveAs(path, 0, opts, None, 0, 0)
        if ok and old in com.state.ours:
            com.state.ours.add(m.GetTitle())
    if not ok:
        raise SWError(f"Save failed: {decode('swFileSaveError_e', err)}", code=err,
                      hint="swFileSaveWithRebuildError: fix errors from model_info first. Format errors: wrong doc type for that extension.")
    out = {"saved": path or m.GetPathName()}
    if out["saved"] and os.path.exists(out["saved"]):
        out["bytes"] = os.path.getsize(out["saved"])
    if warn:
        out["warnings"] = decode("swFileSaveWarning_e", warn)
    return out


@tool
def doc_close(title: str | None = None, save: bool = False, force: bool = False) -> dict:
    """Close a document (default: active). Refuses documents the user opened unless force=True."""
    m = doc(title)
    t = m.GetTitle()
    if t not in com.state.ours and not force:
        raise SWError(f"{t} was opened by the user, not by this server", hint="Pass force=True to close it anyway.")
    if save and m.GetPathName():
        m.Save3(com.C.swSaveAsOptions_Silent, 0, 0)
    elif m.GetSaveFlag() and not save:
        com.sw().QuitDoc(t)  # discard changes without a prompt
        com.state.ours.discard(t)
        return {"closed": t, "discarded_changes": True}
    com.sw().CloseDoc(t)
    com.state.ours.discard(t)
    return {"closed": t}


@tool
def doc_list() -> dict:
    """Open documents."""
    return {"docs": [_doc_brief(m) for m in docs()]}


@tool
def doc_activate(title: str) -> dict:
    """Make a document active."""
    m, err = com.sw().ActivateDoc3(title, False, 0, 0)
    if m is None:
        raise SWError(f"Could not activate {title}: {decode('swActivateDocError_e', err)}")
    return _doc_brief(cast(m, "IModelDoc2"))


def _features(m, offset: int, limit: int):
    out, f, i = [], m.FirstFeature(), 0
    while f is not None:
        f = cast(f, "IFeature")
        t = f.GetTypeName2()
        if t not in SKIP_FEATS:
            if offset <= i < offset + limit:
                row = {"name": f.Name, "type": t}
                if f.IsSuppressed():
                    row["suppressed"] = True
                out.append(row)
            i += 1
        f = f.GetNextFeature()
    return out, i


def _dims(m, limit: int = 200):
    out, f = {}, m.FirstFeature()
    while f is not None and len(out) < limit:
        f = cast(f, "IFeature")
        dd = f.GetFirstDisplayDimension()
        while dd is not None:
            d = cast(cast(dd, "IDisplayDimension").GetDimension2(0), "IDimension")
            if d is not None:
                v = d.SystemValue
                out[d.FullName] = v / DEG if d.GetType() == com.C.swDimensionParamTypeDoubleAngular else v / MM
            dd = f.GetNextDisplayDimension(dd)
        f = f.GetNextFeature()
    return out


@tool
def model_info(title: str | None = None,
               what: list[Literal["summary", "features", "dims", "errors", "mass", "configs", "props"]] | None = None,
               offset: int = 0, limit: int = 100) -> dict:
    """Inspect a model. Default what=['summary','errors']. features is paged (offset/limit).
    dims gives full names like 'D1@Boss-Extrude1' with mm/deg values for dim_set. mass in g, mm, mm^3."""
    m = doc(title)
    what = what or ["summary", "errors"]
    out = _doc_brief(m)
    kind = out["kind"]
    if "summary" in what:
        out["config"] = cast(m.GetActiveConfiguration(), "IConfiguration").Name if m.GetActiveConfiguration() else None
        if kind == "part":
            box = cast(m, "IPartDoc").GetPartBox(True)
            bodies = cast(m, "IPartDoc").GetBodies2(com.C.swAllBodies, True) or ()
            out["bodies"] = len(bodies)
        elif kind == "assembly":
            box = cast(m, "IAssemblyDoc").GetBox(0)
            out["components"] = cast(m, "IAssemblyDoc").GetComponentCount(False)
        else:
            box = None
            out["sheets"] = list(cast(m, "IDrawingDoc").GetSheetNames() or ())
        if box:
            out["bbox_mm"] = [to_mm(box[:3]), to_mm(box[3:])]
            out["size_mm"] = [(box[i + 3] - box[i]) / MM for i in range(3)]
        _, out["feature_count"] = _features(m, 0, 0)
    if "features" in what:
        out["features"], out["feature_count"] = _features(m, offset, limit)
    if "dims" in what and kind != "drawing":
        out["dims"] = _dims(m)
    if "errors" in what and kind != "drawing":
        out["errors"] = whats_wrong(m)
    if "mass" in what and kind != "drawing":
        mp = m.Extension.CreateMassProperty()
        if mp is None:
            out["mass"] = None
        else:
            mp = cast(mp, "IMassProperty")
            out["mass"] = {"g": mp.Mass * 1000, "volume_mm3": mp.Volume / MM ** 3,
                           "area_mm2": mp.SurfaceArea / MM ** 2, "com_mm": to_mm(mp.CenterOfMass)}
    if "configs" in what and kind != "drawing":
        out["configs"] = list(m.GetConfigurationNames() or ())
    if "props" in what:
        out["props"] = _props(m)
    return out


def _props(m, config: str = "") -> dict:
    cpm = m.Extension.CustomPropertyManager(config)
    out = {}
    for n in cpm.GetNames() or ():
        _, val, resolved, _, _ = cpm.Get6(n, False)
        out[n] = resolved if resolved != val else val
    return out


@tool
def doc_props(set: dict[str, str] | None = None, title: str | None = None, config: str = "") -> dict:
    """Read, or set then read, custom properties (they feed drawing title blocks and BOMs)."""
    m = doc(title)
    cpm = m.Extension.CustomPropertyManager(config)
    for k, v in (set or {}).items():
        cpm.Add3(k, com.C.swCustomInfoText, str(v), com.C.swCustomPropertyReplaceValue)
    return {"props": _props(m, config)}


@tool
def dim_set(values: dict[str, float], title: str | None = None, all_configs: bool = False) -> dict:
    """Set dimensions by full name, e.g. {'D1@Boss-Extrude1': 25}. mm for lengths, degrees for angles.
    Rebuilds once and reports rebuild errors."""
    m = doc(title)
    which = com.C.swSetValue_InAllConfigurations if all_configs else com.C.swSetValue_InThisConfiguration
    bad = []
    for name, v in values.items():
        d = m.Parameter(name)
        if d is None:
            bad.append(name)
            continue
        d = cast(d, "IDimension")
        sysv = v * (DEG if d.GetType() == com.C.swDimensionParamTypeDoubleAngular else MM)
        if d.SetSystemValue3(sysv, which, None) != 0:
            bad.append(name)
    m.EditRebuild3()
    out = {"set": [k for k in values if k not in bad], "errors": whats_wrong(m)}
    if bad:
        out["not_found_or_rejected"] = bad
        out["hint"] = "Use model_info(what=['dims']) for exact names."
    return out


@tool
def rebuild(title: str | None = None, force: bool = False) -> dict:
    """Rebuild (force=True: every feature) and return rebuild errors."""
    m = doc(title)
    m.ForceRebuild3(False) if force else m.EditRebuild3()
    return {"errors": whats_wrong(m)}


@tool
def undo(steps: int = 1, title: str | None = None) -> dict:
    """Undo the last steps."""
    doc(title).EditUndo2(steps)
    return {"undone": steps}


def _code_allowed():
    if os.environ.get("SWMCP_ALLOW_CODE") != "1":
        raise SWError("Disabled", hint="Set SWMCP_ALLOW_CODE=1 in the MCP server environment to allow running code.")


@tool
def run_macro(path: str, module: str = "", procedure: str = "main") -> dict:
    """Run a SolidWorks VBA macro (.swp). Needs SWMCP_ALLOW_CODE=1."""
    _code_allowed()
    ok, err = com.sw().RunMacro2(os.path.abspath(path), module, procedure, 1, 0)
    if not ok:
        raise SWError(f"Macro failed: {decode('swRunMacroError_e', err)}", code=err)
    return {"ran": path}


@tool
def sw_python(code: str) -> dict:
    """Escape hatch for any SolidWorks API not covered by a tool. Needs SWMCP_ALLOW_CODE=1.
    Runs Python with: app (ISldWorks), model (active IModelDoc2 or None), cast(obj,'IFace2'), C (all sw constants),
    MM=0.001, DEG. Assign the answer to `result` (must be JSON-serialisable)."""
    _code_allowed()
    from .. import helpers
    app = com.sw()
    ns = {"app": app, "model": cast(app.ActiveDoc, "IModelDoc2"), "cast": cast, "C": com.C, "MM": MM, "DEG": DEG,
          "helpers": helpers, "result": None}
    exec(code, ns)
    return {"result": ns["result"]}
