import pytest

from solidworks_mcp import com
from solidworks_mcp.helpers import doc, feat_out, select
from solidworks_mcp.tools import core, reverse as R, sketch as sk

from .conftest import call

pytestmark = pytest.mark.sw


def _extrude(depth_mm, cut=False):
    def go():
        m = doc()
        select(m, [{"name": m.FeatureByPositionReverse(0).Name, "type": "SKETCH"}])
        fm, d = m.FeatureManager, depth_mm / 1000
        f = (fm.FeatureCut4(True, False, False, 1, 0, d, 0, False, False, False, False, 0, 0, False, False, False,
                            False, False, True, True, True, True, False, 0, 0, False, False) if cut else
             fm.FeatureExtrusion3(True, False, False, 0, 0, d, 0, False, False, False, False, 0, 0, False, False,
                                  False, False, True, True, True, 0, 0, False))
        return feat_out(m, f, "extrude")
    return com.run(go)


def test_recipe_step_and_stl_round_trip(new_part, out):
    # 80x50x20 block, two 8 mm through holes, one 20 mm boss
    call(sk.sketch, on="top", entities=[{"rect": [0, 0, 80, 50]}])
    _extrude(20)
    call(sk.sketch, on={"type": "FACE", "at": [40, 20, -25]}, entities=[{"circle": [15, 25, 4]}, {"circle": [65, 25, 4]}])
    _extrude(0, cut=True)
    recipe = call(R.feature_recipe)["steps"]
    sk1 = next(s for s in recipe if s["name"] == "Sketch1")
    assert len(sk1["entities"]) == 4 and all("line" in e for e in sk1["entities"])
    sk2 = next(s for s in recipe if s["name"] == "Sketch2")
    assert sorted(e["circle"][2] for e in sk2["entities"]) == pytest.approx([4, 4])
    assert any(v == pytest.approx(20) for s in recipe for v in s.get("dims", {}).values())

    native = call(R.geometry_summary)
    holes = [c for c in native["cylinders"] if c["kind"] == "hole"]
    assert holes and holes[0]["diameter_mm"] == pytest.approx(8) and holes[0]["faces"] >= 2
    # outward normals: the top face (Y=20) faces +Y, the bottom faces -Y
    normals = [n["normal"] for n in native["plane_normals"]]
    assert [0, 1, 0] in [[abs(v) if i != 1 else v for i, v in enumerate(n)] for n in normals]

    step, stl = str(out / "block.step"), str(out / "block.stl")
    call(core.doc_save, path=step, copy=True)
    call(core.doc_save, path=stl, copy=True)

    imp = call(R.import_model, path=step)
    assert imp["solids"] == 1
    g = call(R.geometry_summary, title=imp["title"])
    assert g["volume_mm3"] == pytest.approx(native["volume_mm3"], rel=1e-6)
    assert [c["diameter_mm"] for c in g["cylinders"] if c["kind"] == "hole"][0] == pytest.approx(8)
    call(R.import_repair, title=imp["title"])
    call(core.doc_close, title=imp["title"])

    mesh = call(R.import_model, path=stl, mesh_as="solid")
    gm = call(R.geometry_summary, title=mesh["title"])
    assert gm["faces"].get("plane", 0) > 20  # facets
    assert gm["size_mm"] == pytest.approx(native["size_mm"], abs=0.05)
    call(core.doc_close, title=mesh["title"])
