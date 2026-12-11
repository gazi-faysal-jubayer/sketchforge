import pytest

from solidworks_mcp.tools import sketch as sk

from .conftest import call

pytestmark = pytest.mark.sw


def test_sketch_entities_planes_frames(new_part):
    r = call(sk.sketch, on="front", entities=[
        {"rect": [0, 0, 40, 20]}, {"circle": [10, 10, 3]}, {"slot": [20, 10, 30, 10, 4]},
        {"polygon": [35, 15, 2, 6]}, {"arc": [5, 25, 8, 25, 2, 25]}, {"centerline": [0, -5, 40, -5]},
        {"spline": [0, 30, 10, 35, 20, 30]}, {"point": [1, 1]}, {"line": [0, 40, 10, 40], "construction": True}])
    assert r["sketch"] == "Sketch1" and r["segments"] >= 14
    assert r["frame"]["origin_mm"] == [0, 0, 0]

    top = call(sk.sketch, on="top", entities=[{"crect": [0, 0, 10, 10]}])
    assert [round(a) for a in top["frame"]["y_axis"]] == [0, 0, -1]  # documented: top (x,y)=(X,-Z)
    right = call(sk.sketch, on="right", entities=[{"circle": [0, 0, 5]}])
    assert [round(a) for a in right["frame"]["x_axis"]] == [0, 0, -1]  # right (x,y)=(-Z,Y)

    r3 = call(sk.sketch, on="3D", entities=[{"polyline": [0, 0, 0, 100, 0, 0, 100, 0, 50]}])
    assert r3["segments"] == 2 and "frame" not in r3

    p = call(sk.ref_plane, base="top", offset=25)
    assert p["type"] == "RefPlane"
    assert call(sk.sketch, on=p["feature"], entities=[{"circle": [0, 0, 5]}])["frame"]["origin_mm"][1] == pytest.approx(25)


def test_bad_entity_is_clean_error(new_part):
    import json
    r = json.loads(sk.sketch(on="front", entities=[{"blob": [1, 2]}]))
    assert not r["ok"] and "Unknown sketch entity" in r["error"]
