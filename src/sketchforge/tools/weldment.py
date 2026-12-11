"""Weldments: structural members from a frame sketch, profile library lookup, cut list."""
from __future__ import annotations

import glob
import os

from .. import com
from ..app import tool
from ..com import SWError, cast
from ..helpers import MM, dispatches, doc, fast, feat_out, last_feat

PROFILE_ROOT = os.environ.get("SKETCHFORGE_WELDMENT_PROFILES", "")


def _root(app) -> str:
    """Weldment profile folder: SKETCHFORGE_WELDMENT_PROFILES, else the SolidWorks file-location setting."""
    if PROFILE_ROOT:
        return PROFILE_ROOT
    pref = getattr(com.C, "swFileLocationsWeldmentProfiles", None)
    loc = (app.GetUserPreferenceStringValue(pref) if pref is not None else "") or ""
    for p in loc.split(";"):
        if p and os.path.isdir(p):
            return p
    hits = glob.glob(os.path.join(os.environ.get("PROGRAMDATA", r"C:\ProgramData"), "SOLIDWORKS", "SOLIDWORKS *",
                                  "weldment profiles"))
    if not hits:
        raise SWError("Weldment profile folder not found", hint="Set SKETCHFORGE_WELDMENT_PROFILES.")
    return sorted(hits)[-1]


def _profile_file(app, standard: str, kind: str) -> str:
    path = os.path.join(_root(app), standard, kind + ".sldlfp")
    if not os.path.exists(path):
        raise SWError(f"No profile {standard}/{kind}", hint="weldment_profiles() lists standards, types and sizes.")
    return path


@tool
def weldment_profiles(standard: str | None = None, type: str | None = None) -> dict:
    """Browse the weldment profile library: no args -> standards; standard -> types; standard+type -> sizes."""
    app = com.sw()
    root = _root(app)
    if not standard:
        return {"standards": sorted(d for d in os.listdir(root) if os.path.isdir(os.path.join(root, d)))}
    if not type:
        return {"types": sorted(os.path.splitext(f)[0] for f in os.listdir(os.path.join(root, standard))
                                if f.lower().endswith(".sldlfp"))}
    path = _profile_file(app, standard, type)
    m, err, _ = app.OpenDoc6(path, com.C.swDocPART, com.C.swOpenDocOptions_Silent | com.C.swOpenDocOptions_ReadOnly,
                             "", 0, 0)
    if m is None:
        raise SWError(f"Could not open {path}")
    m = cast(m, "IModelDoc2")
    sizes = list(m.GetConfigurationNames() or ())
    app.CloseDoc(m.GetTitle())
    return {"sizes": sizes}


def _segments(m, sketch: str, indices: list[int] | None):
    f = cast(m, "IPartDoc").FeatureByName(sketch)
    if f is None:
        raise SWError(f"No sketch {sketch!r}")
    s = cast(cast(f, "IFeature").GetSpecificFeature2(), "ISketch")
    segs = [cast(x, "ISketchSegment") for x in s.GetSketchSegments() or ()]
    segs = [x for x in segs if not x.ConstructionGeometry]
    if indices:
        segs = [segs[i] for i in indices]
    if not segs:
        raise SWError(f"{sketch} has no usable segments")
    return segs


@tool
def structural_member(sketch: str, standard: str = "iso", type: str = "square tube", size: str = "",
                      segments: list[int] | None = None, rotation: float = 0.0, coped: bool = False,
                      title: str | None = None) -> dict:
    """Add a structural member (tube, angle, channel, beam, pipe) along the lines of a sketch (2D or 3D).
    One call = one group (same profile; corners trimmed together). segments: indices of the sketch's
    lines to use (default all). size must be one of weldment_profiles(standard, type) sizes."""
    m = doc(title, "part")
    app = com.sw()
    path = _profile_file(app, standard, type)
    if not size:
        raise SWError("size is required", hint=f"weldment_profiles(standard={standard!r}, type={type!r})")
    p = cast(m, "IPartDoc")
    fm = m.FeatureManager
    if not p.IsWeldment():
        fm.InsertWeldmentFeature()
    g = cast(fm.CreateStructuralMemberGroup(), "IStructuralMemberGroup")
    g.Segments = dispatches(_segments(m, sketch, segments))
    g.Angle = rotation * (3.141592653589793 / 180)
    g.ApplyCornerTreatment = True
    opt = com.C.swConnectedSegments_CopedCut if coped else com.C.swConnectedSegments_SimpleCut
    m.ClearSelection2(True)
    with fast(m):
        f = fm.InsertStructuralWeldment5(path, opt, True, dispatches([g]), size)
    return feat_out(m, f, "Structural member")


@tool
def weldment_cutlist(title: str | None = None) -> dict:
    """Update and read the weldment cut list: each item with quantity and its properties (LENGTH, DESCRIPTION...)."""
    m = doc(title, "part")
    items = []
    f = m.FirstFeature()
    while f is not None:
        f = cast(f, "IFeature")
        if f.GetTypeName2() == "SolidBodyFolder":
            cast(f.GetSpecificFeature2(), "IBodyFolder").UpdateCutList()
            sub = f.GetFirstSubFeature()
            while sub is not None:
                sub = cast(sub, "IFeature")
                if sub.GetTypeName2() == "CutListFolder":
                    bf = cast(sub.GetSpecificFeature2(), "IBodyFolder")
                    cpm = sub.CustomPropertyManager
                    props = {}
                    for n in cpm.GetNames() or ():
                        _, val, resolved, _, _ = cpm.Get6(n, False)
                        if resolved:
                            props[n] = resolved
                    items.append({"item": sub.Name, "qty": bf.GetBodyCount(), **props})
                sub = sub.GetNextSubFeature()
        f = f.GetNextFeature()
    return {"items": items}
