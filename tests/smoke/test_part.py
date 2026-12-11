import json

import pytest

from solidworks_mcp.tools import core, part, sketch as sk

from .conftest import call

pytestmark = pytest.mark.sw


def vol(title=None):
    return call(core.model_info, title=title, what=["mass"])["mass"]["volume_mm3"]


def test_block_with_features(new_part):
    # 100 x 60 x 20 block on Top plane (sketch y = -Z), extruded up +Y
    call(sk.sketch, on="top", entities=[{"rect": [0, 0, 100, 60]}])
    call(part.extrude, depth=20)
    assert vol() == pytest.approx(120000, rel=1e-6)

    # pocket cut from the top face (Y=20), 10 deep: 20x20 square
    call(sk.sketch, on={"type": "FACE", "at": [50, 20, -30]}, entities=[{"crect": [50, 30, 20, 20]}])
    r = call(part.extrude, depth=10, cut=True)
    assert r["type"] == "ICE"  # SolidWorks type name for a cut-extrude
    assert vol() == pytest.approx(120000 - 4000, rel=1e-6), "cut must go into the material by default"

    # two through holes + counterbore, at model points on the top face
    call(part.holes, face={"type": "FACE", "at": [10, 20, -10]}, at=[[10, 20, -10], [90, 20, -10]],
         diameter=6, cbore=[10, 3])
    holes_vol = 2 * (3.14159265 * 9 * 20) + 2 * (3.14159265 * (25 - 9) * 3)
    assert vol() == pytest.approx(116000 - holes_vol, rel=1e-4)

    v = vol()
    call(part.fillet, radius=2, edges=[{"type": "EDGE", "at": [100, 10, 0]}])
    call(part.chamfer, distance=1, edges=[{"type": "EDGE", "at": [0, 10, 0]}])
    assert vol() < v

    assert call(part.material, name="AISI 304")["material"] == "AISI 304"
    eq = call(part.equations, add=['"W" = 120', '"D1@Boss-Extrude1" = "W" / 4'])
    assert not eq.get("rejected")
    assert call(core.model_info, what=["errors"])["errors"] == []
    assert call(core.model_info, what=["summary"])["size_mm"][1] == pytest.approx(30)


def test_revolve_sweep_loft_shell(new_part):
    # revolve a 20x40 rectangle around a centerline on the Y axis -> cylinder r=20 h=40
    call(sk.sketch, on="front", entities=[{"centerline": [0, 0, 0, 50]}, {"rect": [0, 0, 20, 40]}])
    call(part.revolve)
    assert vol() == pytest.approx(3.14159265 * 400 * 40, rel=1e-4)
    call(part.shell, thickness=2, open_faces=[{"type": "FACE", "at": [5, 40, 5]}])
    assert vol() < 3.14159265 * 400 * 40 * 0.5

    # pipe: circular sweep along a 3D path
    call(sk.sketch, on="3D", entities=[{"polyline": [100, 0, 0, 100, 100, 0]}])
    r = call(part.sweep, path=call(core.model_info, what=["features"])["features"][-1]["name"], circular_diameter=10)
    assert r["type"] == "Sweep"

    # loft between a square and a circle 30 mm apart
    plane = call(sk.ref_plane, base="top", offset=30)["feature"]
    a = call(sk.sketch, on="top", entities=[{"crect": [-100, 0, 20, 20]}])["sketch"]
    b = call(sk.sketch, on=plane, entities=[{"circle": [-100, 0, 6]}])["sketch"]
    assert call(part.loft, profiles=[a, b])["type"] == "Blend"
    assert call(core.model_info, what=["errors"])["errors"] == []


def test_bad_inputs_are_clean(new_part):
    r = json.loads(part.extrude(depth=5))
    assert not r["ok"] and "not a sketch" in r["error"]
    r = json.loads(part.material(name="Unobtainium"))
    assert not r["ok"]
