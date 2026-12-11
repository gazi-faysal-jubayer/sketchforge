import json

import pytest

from solidworks_mcp.tools import core, sketch as sk, weldment as W

from .conftest import call

pytestmark = pytest.mark.sw


def test_frame_from_sketch_and_cutlist(new_part):
    assert "iso" in call(W.weldment_profiles)["standards"]
    assert "square tube" in call(W.weldment_profiles, standard="iso")["types"]
    sizes = call(W.weldment_profiles, standard="iso", type="square tube")["sizes"]
    assert sizes
    frame = call(sk.sketch, on="front", entities=[{"polyline": [0, 0, 400, 0, 400, 300, 0, 300, 0, 0]}])["sketch"]
    r = call(W.structural_member, sketch=frame, standard="iso", type="square tube", size=sizes[0])
    assert r["type"] == "WeldMemberFeat"
    info = call(core.model_info, what=["summary", "errors"])
    assert info["bodies"] == 4 and info["errors"] == []
    cl = call(W.weldment_cutlist)["items"]
    assert sum(i["qty"] for i in cl) == 4

    # a leg on a 3D sketch, second group with a different profile
    legs = call(sk.sketch, on="3D", entities=[{"line": [0, 0, 0, 0, 0, -200]}])["sketch"]
    pipes = call(W.weldment_profiles, standard="iso", type="pipe")["sizes"]
    call(W.structural_member, sketch=legs, standard="iso", type="pipe", size=pipes[0])
    assert call(core.model_info)["bodies"] == 5


def test_bad_size_is_clean(new_part):
    frame = call(sk.sketch, on="front", entities=[{"line": [0, 0, 100, 0]}])["sketch"]
    r = json.loads(W.structural_member(sketch=frame, size="999 x 999"))
    assert not r["ok"]
