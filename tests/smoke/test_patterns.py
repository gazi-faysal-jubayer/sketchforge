import math

import pytest

from solidworks_mcp import com
from solidworks_mcp.helpers import doc, feat_out, select
from solidworks_mcp.tools import core, patterns, sketch as sk

from .conftest import call

pytestmark = pytest.mark.sw


def _extrude(depth_mm, cut=False):
    """Raw extrude of the last sketch so this branch doesn't depend on the part tools."""
    def go():
        m = doc()
        name = m.FeatureByPositionReverse(0).Name
        select(m, [{"name": name, "type": "SKETCH"}])
        fm, d = m.FeatureManager, depth_mm / 1000
        if cut:
            f = fm.FeatureCut4(True, False, False, 0, 0, d, 0, False, False, False, False, 0, 0, False, False, False,
                               False, False, True, True, True, True, False, 0, 0, False, False)
        else:
            f = fm.FeatureExtrusion3(True, False, False, 0, 0, d, 0, False, False, False, False, 0, 0, False, False,
                                     False, False, True, True, True, 0, 0, False)
        return feat_out(m, f, "extrude")["feature"]
    return com.run(go)


def vol():
    return call(core.model_info, what=["mass"])["mass"]["volume_mm3"]


def test_linear_circular_sketch_mirror(new_part):
    call(sk.sketch, on="top", entities=[{"rect": [0, 0, 200, 200]}])  # plate in X, -Z
    _extrude(10)
    base = vol()
    hole = lambda r: math.pi * r * r * 10

    call(sk.sketch, on={"type": "FACE", "at": [5, 10, -5]}, entities=[{"circle": [20, 20, 4]}])
    seed = _extrude(10, cut=True)
    lp = call(patterns.linear_pattern, features=[seed], direction={"type": "EDGE", "at": [100, 10, 0]}, count=4,
              spacing=30, direction2={"type": "EDGE", "at": [0, 10, -100]}, count2=3, spacing2=30, flip2=True)
    assert lp["type"] == "LPattern"
    assert vol() == pytest.approx(base - 12 * hole(4), rel=1e-4)

    # circular: 6 holes around a vertical axis made from the plate's top-plane origin? use a cylindrical boss face
    call(sk.sketch, on={"type": "FACE", "at": [150, 10, -150]}, entities=[{"circle": [150, 150, 20]}])
    boss = _extrude(20)
    call(sk.sketch, on={"type": "FACE", "at": [150, 30, -150]}, entities=[{"circle": [165, 150, 2]}])
    pin = _extrude(10, cut=True)
    v = vol()
    cp = call(patterns.circular_pattern, features=[pin], axis={"type": "FACE", "at": [170, 20, -150]}, count=6)
    assert cp["type"] == "CirPattern"
    assert vol() == pytest.approx(v - 5 * math.pi * 4 * 10, rel=1e-4)

    # sketch-driven: seed hole copied to 3 sketch points
    pts = call(sk.sketch, on={"type": "FACE", "at": [5, 10, -5]},
               entities=[{"point": [20, 20]}, {"point": [20, 180]}, {"point": [60, 180]}])["sketch"]
    v = vol()
    sp = call(patterns.sketch_pattern, features=[seed], sketch=pts)
    assert sp["type"] == "SketchPattern"
    assert vol() == pytest.approx(v - 2 * hole(4), rel=1e-4)  # first point coincides with the seed

    # mirror the boss about the plate's mid plane X=100 -> a second boss at X=50
    mid = call(sk.ref_plane, base="right", offset=100)["feature"]
    v = vol()
    assert call(patterns.mirror, plane=mid, features=[boss])["type"] == "MirrorPattern"
    assert vol() == pytest.approx(v + math.pi * 400 * 20, rel=1e-4)
    assert call(core.model_info, what=["errors"])["errors"] == []
