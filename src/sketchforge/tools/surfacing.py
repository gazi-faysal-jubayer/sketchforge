"""Surfacing: extruded/revolved/lofted/planar surfaces, offset, knit (to solid), thicken."""
from __future__ import annotations

from typing import Literal

from .. import com
from ..app import tool
from ..com import SWError
from ..helpers import DEG, MM, Sel, doc, feat_out, last_feat, new_feat, select


def _sketch(m, name):
    if name:
        return {"name": name, "type": "SKETCH"}
    f = last_feat(m)
    if f is None or f.GetTypeName2() not in ("ProfileFeature", "3DProfileFeature"):
        raise SWError("No sketch given and the last feature is not a sketch")
    return {"name": f.Name, "type": "SKETCH"}


def _bodies(names: list[str], mark: int = 0) -> list[Sel]:
    return [{"name": n, "type": "SURFACEBODY", "mark": mark} for n in names]


@tool
def surface_extrude(depth: float, sketch: str | None = None, both: bool = False, reverse: bool = False,
                    title: str | None = None) -> dict:
    """Extruded surface from a sketch (open or closed), depth mm; both=True extrudes symmetrically."""
    m = doc(title, "part")
    select(m, [_sketch(m, sketch)])
    d = depth * MM
    t1 = com.C.swEndCondMidPlane if both else com.C.swEndCondBlind
    before = last_feat(m)
    m.FeatureManager.FeatureExtruRefSurface3(True, reverse, 0, 0, t1, 0, d, 0, False, False, False, False, 0, 0,
                                             False, False, False, False, False, False, False, False)  # returns void
    return new_feat(m, before, "Extruded surface")


@tool
def surface_revolve(angle: float = 360.0, sketch: str | None = None, title: str | None = None) -> dict:
    """Revolved surface about the sketch's centerline. angle degrees."""
    m = doc(title, "part")
    select(m, [_sketch(m, sketch)])
    f = m.FeatureManager.InsertRevolvedRefSurface(angle * DEG, False, 0, 0)
    return feat_out(m, f, "Revolved surface")


@tool
def surface_loft(profiles: list[str], closed: bool = False, title: str | None = None) -> dict:
    """Lofted surface through profile sketches (open curves allowed)."""
    m = doc(title, "part")
    select(m, [{"name": p, "type": "SKETCH", "mark": 1} for p in profiles])
    before = last_feat(m)
    m.InsertLoftRefSurface2(closed, True, False, 1.0, 0, 0)
    return new_feat(m, before, "Lofted surface")


@tool
def surface_planar(boundary: list[Sel] | None = None, sketch: str | None = None, title: str | None = None) -> dict:
    """Planar surface bounded by a closed sketch, or by edges picked by point (e.g. an open end of a tube)."""
    m = doc(title, "part")
    select(m, boundary or [_sketch(m, sketch)])
    before = last_feat(m)
    m.InsertPlanarRefSurface()
    return new_feat(m, before, "Planar surface")


@tool
def surface_offset(faces: list[Sel], distance: float, reverse: bool = False, title: str | None = None) -> dict:
    """Offset faces/surfaces by distance mm (0 = copy the faces as a surface)."""
    m = doc(title, "part")
    select(m, faces)
    before = last_feat(m)
    m.InsertOffsetSurface(distance * MM, reverse)
    return new_feat(m, before, "Offset surface")


@tool
def knit(surfaces: list[str], to_solid: bool = True, tolerance: float = 0.1, title: str | None = None) -> dict:
    """Knit surface bodies (by body name, usually the feature name) into one. to_solid=True then fills the
    enclosed volume to make a solid (the knit must be watertight). tolerance mm for gap closing."""
    m = doc(title, "part")
    t = tolerance * MM
    for attempt in range(2):
        select(m, _bodies(surfaces, mark=1))  # knit reads its bodies at mark 1
        f = m.FeatureManager.InsertSewRefSurface(True, False, True, t, t)  # solid comes from the fill below
        try:
            out = feat_out(m, f, "Knit")
        except SWError:
            if attempt:
                raise
            continue
        # Over COM the first knit of fresh surfaces fails (and is not kept); the same knit again succeeds.
        if "error" in out and not attempt:
            continue
        break
    if "error" in out:
        raise SWError(f"Knit failed: {out['error']}", hint="Surfaces must share edges; raise tolerance or add missing faces.")
    if to_solid:  # the "form solid" flag alone leaves a surface over COM; filling the volume is reliable
        select(m, _bodies([out["feature"]], mark=1))
        g = m.FeatureManager.FeatureBossThicken(0, 0, 0, True, True, True, True)
        out["solid"] = feat_out(m, g, "Fill volume (knit is not watertight?)")["feature"]
    return out


@tool
def thicken(surface: str | Sel, thickness: float, side: Literal["one", "other", "both"] = "one",
            title: str | None = None) -> dict:
    """Thicken a surface into a solid (mm). surface: body name, or a face on it {'type':'FACE','at':[x,y,z]}."""
    m = doc(title, "part")
    select(m, _bodies([surface], mark=1) if isinstance(surface, str) else [{**surface, "mark": 1}])
    f = m.FeatureManager.FeatureBossThicken(thickness * MM, {"one": 0, "other": 1, "both": 2}[side], 0, False,
                                            True, True, True)
    return feat_out(m, f, "Thicken")
