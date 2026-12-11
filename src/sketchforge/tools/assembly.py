"""Assemblies: insert components, mate them, fix/float, component patterns, interference check."""
from __future__ import annotations

import os
from typing import Literal

from .. import com
from ..app import tool
from ..com import SWError, cast
from ..helpers import DEG, MM, Sel, decode, doc, fast, feat_out, select, to_mm
from .core import NATIVE

MATES = {"coincident": "swMateCOINCIDENT", "concentric": "swMateCONCENTRIC", "parallel": "swMatePARALLEL",
         "perpendicular": "swMatePERPENDICULAR", "tangent": "swMateTANGENT", "distance": "swMateDISTANCE",
         "angle": "swMateANGLE", "lock": "swMateLOCK"}
ALIGN = {"closest": "swAlignNONE", "aligned": "swAlignSAME", "anti_aligned": "swAlignAGAINST"}


def _asm(title):
    m = doc(title, "assembly")
    return m, cast(m, "IAssemblyDoc")


def _comp(asm, name: str):
    c = asm.GetComponentByName(name)
    if c is None:
        raise SWError(f"No component {name!r}", hint="asm_components lists names like 'Plate-1'.")
    return cast(c, "IComponent2")


def _qualify(m, s: Sel) -> Sel:
    """{'component':'Pin-1','name':'Top Plane'} -> 'Top Plane@Pin-1@Assem1' (what SelectByID2 wants)."""
    if "component" not in s:
        return s
    asm_name = os.path.splitext(m.GetTitle())[0]
    out = {k: v for k, v in s.items() if k != "component"}
    out["name"] = f"{s.get('name', '')}@{s['component']}@{asm_name}"
    out.setdefault("type", "PLANE")
    return out


def _brief(c) -> dict:
    xf = c.Transform2
    return {"name": c.Name2, "file": os.path.basename(c.GetPathName() or ""),
            "at_mm": to_mm(xf.ArrayData[9:12]) if xf is not None else None,
            "fixed": bool(c.IsFixed()), "suppressed": bool(c.IsSuppressed())}


@tool
def asm_insert(path: str, at: list[float] | None = None, config: str = "", fix: bool = False,
               title: str | None = None) -> dict:
    """Insert a saved part/assembly file into the active assembly at a point (mm). fix=True grounds it
    (do this for the first, base component). Position the rest with mate()."""
    m, asm = _asm(title)
    app = com.sw()
    path = os.path.realpath(path)  # long form: 8.3 short paths don't match open documents
    ext = os.path.splitext(path)[1].lower()
    if ext not in (".sldprt", ".sldasm") or not os.path.exists(path):
        raise SWError(f"Not a saved part/assembly: {path}")
    was_open = app.GetOpenDocumentByName(path) is not None
    if not was_open:  # AddComponent needs the file loaded
        d, err, _ = app.OpenDoc6(path, NATIVE[ext], com.C.swOpenDocOptions_Silent, config, 0, 0)
        if d is None:
            raise SWError(f"Could not load {path}: {decode('swFileLoadError_e', err)}")
    app.ActivateDoc3(m.GetTitle(), False, 0, 0)
    x, y, z = (v * MM for v in (at or (0, 0, 0)))
    c = asm.AddComponent5(path, com.C.swAddComponentConfigOptions_CurrentSelectedConfig, "", bool(config), config, x, y, z)
    if not was_open:
        app.CloseDoc(os.path.basename(path))  # the assembly keeps it in memory
    if c is None:
        raise SWError("AddComponent failed", hint="Is the assembly active and the file a valid part/assembly?")
    c = cast(c, "IComponent2")
    if fix:
        m.ClearSelection2(True)
        c.Select4(False, None, False)
        asm.FixComponent()
    m.ClearSelection2(True)
    app.ActivateDoc3(m.GetTitle(), False, 0, 0)  # keep the assembly active for the next call
    return _brief(c)


@tool
def asm_components(title: str | None = None, offset: int = 0, limit: int = 100, top_level: bool = True) -> dict:
    """Components (name, file, origin mm, fixed, suppressed). Paged for big assemblies."""
    _, asm = _asm(title)
    comps = asm.GetComponents(top_level) or ()
    return {"count": len(comps), "components": [_brief(cast(c, "IComponent2")) for c in comps[offset:offset + limit]]}


@tool
def mate(kind: Literal["coincident", "concentric", "parallel", "perpendicular", "tangent", "distance", "angle", "lock"],
         a: Sel, b: Sel, value: float = 0.0, align: Literal["closest", "aligned", "anti_aligned"] = "closest",
         flip: bool = False, title: str | None = None) -> dict:
    """Mate two entities. Pick faces/edges by a point in assembly coordinates (mm), or reference geometry
    by component: {'component':'Pin-1','name':'Right Plane','type':'PLANE'}; components themselves as
    {'name':'Pin-1@Assem1','type':'COMPONENT'}. value: mm for distance, degrees for angle."""
    m, asm = _asm(title)
    select(m, [{**_qualify(m, a), "mark": 1}, {**_qualify(m, b), "mark": 1}])
    C = com.C
    d, ang = value * MM, value * DEG
    mt, err = asm.AddMate5(getattr(C, MATES[kind]), getattr(C, ALIGN[align]), flip, d, d, d, 1, 1, ang, ang, ang,
                           False, False, 0, 0)
    m.ClearSelection2(True)
    if mt is None or err != C.swAddMateError_NoError:
        raise SWError(f"Mate failed: {decode('swAddMateError_e', err)}", code=err,
                      hint="Over-defined: remove a mate or float a component. Wrong selection: check the points.")
    m.EditRebuild3()
    return {"mated": kind}


@tool
def asm_fix(component: str, fixed: bool = True, title: str | None = None) -> dict:
    """Fix (ground) or float a component."""
    m, asm = _asm(title)
    c = _comp(asm, component)
    m.ClearSelection2(True)
    c.Select4(False, None, False)
    asm.FixComponent() if fixed else asm.UnfixComponent()
    m.ClearSelection2(True)
    return {"component": component, "fixed": bool(c.IsFixed())}


@tool
def component_pattern(components: list[str], count: int, kind: Literal["linear", "circular"] = "linear",
                      direction: Sel | None = None, spacing: float = 0.0, angle: float = 360.0,
                      reverse: bool = False, title: str | None = None) -> dict:
    """Pattern components without copying files (instances share one part file).
    linear: direction (edge/axis by point) + spacing mm. circular: direction is the axis; count spread over angle deg."""
    m, asm = _asm(title)
    if not direction:
        raise SWError("direction is required (an edge or axis)")
    for n in components:
        _comp(asm, n)  # clear error for a wrong name
    asm_name = os.path.splitext(m.GetTitle())[0]
    # Component patterns read the direction at mark 2 and the seeds at mark 1.
    select(m, [{**direction, "mark": 2}] + [{"name": f"{n}@{asm_name}", "type": "COMPONENT", "mark": 1} for n in components])
    fm = m.FeatureManager
    with fast(m):
        if kind == "linear":
            f = fm.FeatureLinearPattern5(count, spacing * MM, 1, 0, reverse, False, "", "", False, False, False, False,
                                         False, False, False, False, False, False, 0, 0, False, False)
        else:
            f = fm.FeatureCircularPattern5(count, angle * DEG, reverse, "", False, True, False, False, False, False,
                                           1, 0, "", False)
    return feat_out(m, f, "Component pattern")


@tool
def interference(title: str | None = None, limit: int = 50) -> dict:
    """Interference check between components: list of clashes with the components and volume (mm^3)."""
    _, asm = _asm(title)
    mgr = cast(asm.InterferenceDetectionManager, "IInterferenceDetectionMgr")
    try:
        hits = mgr.GetInterferences() or ()
        out = []
        for h in hits[:limit]:
            h = cast(h, "IInterference")
            out.append({"components": [cast(c, "IComponent2").Name2 for c in h.Components or ()],
                        "volume_mm3": h.Volume / MM ** 3})
        return {"count": len(hits), "interferences": out}
    finally:
        mgr.Done()
