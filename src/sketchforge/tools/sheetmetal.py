"""Sheet metal: base flange, convert solid, flatten, flat-pattern DXF."""
from __future__ import annotations

import os

from .. import com
from ..app import tool
from ..com import SWError, cast
from ..helpers import MM, Sel, doc, feat_out, last_feat, select


def _bend_allowance(fm, k: float = 0.5):
    """SolidWorks wants a real bend-allowance object here; None makes the feature fail silently."""
    ba = cast(fm.CreateCustomBendAllowance(), "ICustomBendAllowance")
    ba.Type = com.C.swBendAllowanceKFactor
    ba.KFactor = k
    return ba


def _sm_sketch(m, name):
    if name:
        return {"name": name, "type": "SKETCH"}
    f = last_feat(m)
    if f is None or f.GetTypeName2() != "ProfileFeature":
        raise SWError("No sketch given and the last feature is not a sketch")
    return {"name": f.Name, "type": "SKETCH"}


@tool
def sheet_metal_base(thickness: float, radius: float | None = None, depth: float = 0.0, sketch: str | None = None,
                     reverse: bool = False, title: str | None = None) -> dict:
    """Base flange from a sketch (default: last sketch). Closed profile -> flat tab of that shape.
    Open profile (lines/arcs) -> bent part extruded by depth mm, e.g. a U-channel. radius default = thickness."""
    m = doc(title, "part")
    select(m, [_sm_sketch(m, sketch)])
    r = (radius if radius is not None else thickness) * MM
    fm = m.FeatureManager
    f = fm.InsertSheetMetalBaseFlange2(thickness * MM, reverse, r, depth * MM, 0, False, 0, 0, 0, _bend_allowance(fm),
                                       False, 0, 0, 0, 0, False, False, True, True)
    return feat_out(m, f, "Base flange")


@tool
def convert_to_sheet_metal(fixed_face: Sel, thickness: float, radius: float | None = None,
                           title: str | None = None) -> dict:
    """Turn a thin-walled (shelled) solid into sheet metal: pick the face that stays fixed. Bends are found
    where walls meet through round (filleted) edges; sharp-cornered walls need rips, so fillet the box's
    edges before shelling if the walls must unfold."""
    m = doc(title, "part")
    select(m, [fixed_face])
    r = (radius if radius is not None else thickness) * MM
    f = m.FeatureManager.InsertConvertToSheetMetal2(thickness * MM, False, True, r, 0.0005,
                                                    com.C.swSheetMetalReliefRectangular, 0.5, 0, 0.5, False)
    return feat_out(m, f, "Convert to sheet metal")


@tool
def flatten(flat: bool = True, title: str | None = None) -> dict:
    """Show the part flattened (flat=True) or folded."""
    m = doc(title, "part")
    p = cast(m, "IPartDoc")
    f = m.FirstFeature()
    while f is not None and cast(f, "IFeature").GetTypeName2() != "FlatPattern":
        f = cast(f, "IFeature").GetNextFeature()
    if f is None:
        raise SWError("Not a sheet-metal part (no Flat-Pattern feature)")
    C = com.C
    cast(f, "IFeature").SetSuppression2(C.swUnSuppressFeature if flat else C.swSuppressFeature, C.swThisConfiguration, None)
    m.EditRebuild3()
    box = p.GetPartBox(True)
    return {"state": "flat" if flat else "folded", "size_mm": [(box[i + 3] - box[i]) / MM for i in range(3)]}


@tool
def flat_pattern_dxf(path: str, bend_lines: bool = True, title: str | None = None) -> dict:
    """Export the flat pattern to DXF/DWG for laser/plasma cutting. The part must be saved."""
    m = doc(title, "part")
    model = m.GetPathName()
    if not model:
        raise SWError("Save the part first (doc_save)", hint="ExportToDWG2 needs the part's file path.")
    path = os.path.abspath(path)
    os.makedirs(os.path.dirname(path), exist_ok=True)
    # ExportToDWG2 throws inside SolidWorks when driven out-of-process; this older call is stable.
    ok = cast(m, "IPartDoc").ExportFlatPatternView(path, 0 if bend_lines else com.C.swExportFlatPatternOption_RemoveBends)
    if not ok or not os.path.exists(path):
        raise SWError("Flat pattern export failed", hint="Is this a sheet-metal part?")
    return {"saved": path, "bytes": os.path.getsize(path)}
