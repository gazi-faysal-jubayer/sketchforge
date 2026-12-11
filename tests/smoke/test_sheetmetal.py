import pytest

from solidworks_mcp import com
from solidworks_mcp.helpers import doc, feat_out, select
from solidworks_mcp.tools import core, sheetmetal as S, sketch as sk

from .conftest import call

pytestmark = pytest.mark.sw


def test_tab_flatten_and_dxf(new_part, out):
    call(sk.sketch, on="top", entities=[{"rect": [0, 0, 100, 60]}, {"circle": [50, 30, 5]}])
    assert call(S.sheet_metal_base, thickness=2)["type"] == "SMBaseFlange"
    call(core.doc_save, path=str(out / "tab.SLDPRT"))
    d = call(S.flat_pattern_dxf, path=str(out / "tab_flat.dxf"))
    assert d["bytes"] > 500


def test_u_channel_from_open_profile_flattens(new_part):
    call(sk.sketch, on="front", entities=[{"polyline": [0, 30, 0, 0, 50, 0, 50, 30]}])
    call(S.sheet_metal_base, thickness=1.5, depth=200)
    folded = call(core.model_info)["size_mm"]
    assert folded[2] == pytest.approx(200, abs=0.1)
    flat = call(S.flatten)["size_mm"]
    assert sorted(flat)[0] == pytest.approx(1.5, abs=0.01)
    assert sorted(flat)[1] > 100  # 30 + 50 + 30 unrolled, minus bend deductions
    call(S.flatten, flat=False)
    assert call(core.model_info, what=["errors"])["errors"] == []


def test_convert_shelled_box(new_part):
    call(sk.sketch, on="top", entities=[{"rect": [0, 0, 100, 60]}])

    def box_and_shell():
        m = doc()
        select(m, [{"name": m.FeatureByPositionReverse(0).Name, "type": "SKETCH"}])
        m.FeatureManager.FeatureExtrusion3(True, False, False, 0, 0, 0.04, 0, False, False, False, False, 0, 0,
                                           False, False, False, False, True, True, True, 0, 0, False)
        select(m, [{"type": "FACE", "at": [50, 40, -30]}])  # open the top
        m.InsertFeatureShell(0.002, False)
    com.run(box_and_shell)
    r = call(S.convert_to_sheet_metal, fixed_face={"type": "FACE", "at": [50, 0, -30]}, thickness=2)
    assert r["feature"]
    flat = call(S.flatten)["size_mm"]
    assert sorted(flat)[0] == pytest.approx(2, abs=0.01)  # sharp-cornered walls need rips; base at least converts


def test_cutout_on_sheet_metal_names_the_right_sketch(new_part):
    """Sheet metal keeps Flat-Pattern last; new sketches/cuts must still be reported by their own names."""
    call(sk.sketch, on="top", entities=[{"rect": [0, 0, 100, 60]}])
    call(S.sheet_metal_base, thickness=2)
    ymax = call(core.model_info)["bbox_mm"][1][1]
    r = call(sk.sketch, on={"type": "FACE", "at": [50, ymax, -30]}, entities=[{"circle": [50, 30, 10]}])
    assert r["sketch"].startswith("Sketch") and r["sketch"] != "Sketch1"

    def cut():
        m = doc()
        select(m, [{"name": r["sketch"], "type": "SKETCH"}])
        f = m.FeatureManager.FeatureCut4(True, False, False, 1, 0, 0, 0, False, False, False, False, 0, 0, False,
                                         False, False, False, True, True, True, True, True, False, 0, 0, False, False)
        return feat_out(m, f, "cut")
    assert com.run(cut)["feature"] != "Flat-Pattern"
    v = call(core.model_info, what=["mass"])["mass"]["volume_mm3"]
    assert v == pytest.approx(2 * (6000 - 3.14159265 * 100), rel=1e-3)
    assert sorted(call(S.flatten)["size_mm"])[0] == pytest.approx(2, abs=0.01)
