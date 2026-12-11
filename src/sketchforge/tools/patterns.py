"""Patterns and mirrors that stay light: geometry patterns by default (copies faces, skips re-solving each
instance), feature/sketch-point based layouts instead of copied bodies."""
from __future__ import annotations

from .. import com
from ..app import tool
from ..com import SWError
from ..helpers import DEG, MM, Sel, doc, fast, feat_out, select
from .sketch import as_sel


def _feats(names: list[str], mark: int) -> list[Sel]:
    if not names:
        raise SWError("Give the features to pattern", hint="Names from model_info(what=['features']).")
    return [{"name": n, "type": "BODYFEATURE", "mark": mark} for n in names]


@tool
def linear_pattern(features: list[str], direction: Sel, count: int, spacing: float,
                   direction2: Sel | None = None, count2: int = 1, spacing2: float = 0.0,
                   flip: bool = False, flip2: bool = False, geometry: bool = True, title: str | None = None) -> dict:
    """Linear (1D or 2D grid) pattern of features. direction(s): an edge/axis/plane picked by point or name.
    spacing mm between instances; count includes the seed. geometry=True keeps rebuilds light.
    An edge has no sign: if instances land off the part (volume/mass barely changes), set flip/flip2."""
    m = doc(title, "part")
    items = [{**direction, "mark": 1}]
    if direction2:
        items.append({**direction2, "mark": 2})
    select(m, items + _feats(features, 4))
    with fast(m):
        f = m.FeatureManager.FeatureLinearPattern5(count, spacing * MM, count2 if direction2 else 1, spacing2 * MM,
                                                   flip, flip2, "", "", geometry, False, False, False, False, False,
                                                   False, False, False, False, 0, 0, False, False)
    return feat_out(m, f, "Linear pattern")


@tool
def circular_pattern(features: list[str], axis: Sel, count: int, angle: float = 360.0, equal: bool = True,
                     flip: bool = False, geometry: bool = True, title: str | None = None) -> dict:
    """Circular pattern about an axis/cylindrical face/circular edge. equal=True spreads count over angle (deg);
    otherwise angle is the step between instances."""
    m = doc(title, "part")
    select(m, [{**axis, "mark": 1}] + _feats(features, 4))
    with fast(m):
        f = m.FeatureManager.FeatureCircularPattern5(count, angle * DEG, flip, "", geometry, equal, False,
                                                     False, False, False, 1, 0, "", False)
    return feat_out(m, f, "Circular pattern")


@tool
def sketch_pattern(features: list[str], sketch: str, geometry: bool = True, title: str | None = None) -> dict:
    """Place a copy of features at every point of a sketch (sketch points: any layout, table or fill style).
    The seed's position relative to the first point sets the offset."""
    m = doc(title, "part")
    select(m, [{"name": sketch, "type": "SKETCH", "mark": 64}] + _feats(features, 4))
    with fast(m):
        f = m.FeatureManager.FeatureSketchDrivenPattern(True, geometry)
    return feat_out(m, f, "Sketch-driven pattern")


@tool
def mirror(plane: str | Sel, features: list[str] | None = None, bodies: list[str] | None = None,
           merge: bool = True, geometry: bool = True, title: str | None = None) -> dict:
    """Mirror features (or whole bodies, by body name) about a plane or planar face.
    plane: 'front'|'top'|'right', a plane name, or a face {'type':'FACE','at':[...]}."""
    m = doc(title, "part")
    items: list[Sel] = [{**as_sel(m, plane), "mark": 2}]
    if bodies:
        items += [{"name": b, "type": "SOLIDBODY", "mark": 256} for b in bodies]
    else:
        items += _feats(features or [], 1)
    select(m, items)
    with fast(m):
        f = m.FeatureManager.InsertMirrorFeature2(bool(bodies), geometry, merge, False, 0)
    return feat_out(m, f, "Mirror")
