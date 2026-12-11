import math

import pytest

from solidworks_mcp.tools import core, sketch as sk, surfacing as S

from .conftest import call

pytestmark = pytest.mark.sw


def vol():
    return call(core.model_info, what=["mass"])["mass"]["volume_mm3"]


def test_closed_can_from_surfaces(new_part):
    # tube surface r=20 h=50 on top plane (Y up), caps from its open edges, knit -> solid
    call(sk.sketch, on="top", entities=[{"circle": [0, 0, 20]}])
    tube = call(S.surface_extrude, depth=50)["feature"]
    cap1 = call(S.surface_planar, boundary=[{"type": "EDGE", "at": [20, 0, 0]}])["feature"]
    cap2 = call(S.surface_planar, boundary=[{"type": "EDGE", "at": [20, 50, 0]}])["feature"]
    r = call(S.knit, surfaces=[tube, cap1, cap2])
    assert r["type"] == "Sewrefsurface" or r["feature"]
    info = call(core.model_info, what=["summary", "errors", "mass"])
    assert info["errors"] == []
    assert info["mass"]["volume_mm3"] == pytest.approx(math.pi * 400 * 50, rel=1e-4)


def test_revolve_loft_offset_thicken(new_part):
    # revolved dome surface: quarter arc r=30 about the Y axis
    call(sk.sketch, on="front", entities=[{"centerline": [0, 0, 0, 40]}, {"arc": [0, 0, 30, 0, 0, 30]}])
    dome = call(S.surface_revolve)["feature"]
    t = call(S.thicken, surface={"type": "FACE", "at": [0, 21.2132, 21.2132]}, thickness=2)
    assert t["feature"]
    shell = lambda a, b: 2 / 3 * math.pi * (b ** 3 - a ** 3)
    assert vol() in (pytest.approx(shell(28, 30), rel=0.01), pytest.approx(shell(30, 32), rel=0.01))

    # lofted surface between two open curves, then offset it
    a = call(sk.sketch, on="top", entities=[{"line": [100, 0, 200, 0]}])["sketch"]
    p = call(sk.ref_plane, base="top", offset=40)["feature"]
    b = call(sk.sketch, on=p, entities=[{"line": [100, 0, 200, 0]}])["sketch"]  # ruled wall at Z=0
    loft = call(S.surface_loft, profiles=[a, b])
    assert loft["feature"]
    off = call(S.surface_offset, faces=[{"type": "FACE", "at": [150, 20, 0]}], distance=5)
    assert off["feature"]
    assert call(core.model_info, what=["errors"])["errors"] == []
