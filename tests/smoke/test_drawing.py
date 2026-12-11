import os

import pytest

from solidworks_mcp import com
from solidworks_mcp.helpers import doc, feat_out, select
from solidworks_mcp.tools import core, drawing, sketch as sk

from .conftest import call

pytestmark = pytest.mark.sw


def _extrude(depth_mm):
    def go():
        m = doc()
        select(m, [{"name": m.FeatureByPositionReverse(0).Name, "type": "SKETCH"}])
        f = m.FeatureManager.FeatureExtrusion3(True, False, False, 0, 0, depth_mm / 1000, 0, False, False, False, False,
                                               0, 0, False, False, False, False, True, True, True, 0, 0, False)
        return feat_out(m, f, "extrude")
    return com.run(go)


def test_drawing_views_dims_export_and_back_to_cad(new_part, out):
    # an L-bracket: profile on front plane, extruded 30 mm
    call(sk.sketch, on="front", entities=[{"polyline": [0, 0, 80, 0, 80, 10, 10, 10, 10, 50, 0, 50, 0, 0]}])
    _extrude(30)
    part_path = str(out / "bracket.SLDPRT")
    call(core.doc_props, set={"Description": "L bracket", "PartNo": "BR-001"})
    call(core.doc_save, path=part_path)

    d = call(drawing.drawing_create, model=part_path, sheet="A3")
    assert len(d["views"]) == 4 and d["dimensions"] >= 1
    info = call(drawing.drawing_info, title=d["title"])
    front = info["views"][0]["name"]

    sv = call(drawing.section_view, title=d["title"], view=front, through=[40, -5, 15, 40, 55, 15])
    dv = call(drawing.detail_view, title=d["title"], view=front, center=[10, 10, 0], radius=8)
    assert len(call(drawing.drawing_info, title=d["title"])["views"]) == 6, (sv, dv)

    pdf, dxf = str(out / "bracket.pdf"), str(out / "bracket.dxf")
    assert call(core.doc_save, title=d["title"], path=pdf, copy=True)["bytes"] > 1000
    assert call(core.doc_save, title=d["title"], path=dxf, copy=True)["bytes"] > 1000
    call(core.doc_close, title=d["title"])

    # drawing -> CAD: import the drawing's DXF into a new part as a sketch
    p2 = call(core.doc_new, kind="part")["title"]
    r = call(drawing.dxf_import, path=dxf, on="front", title=p2)
    assert r["type"] == "ProfileFeature"
    call(core.doc_close, title=p2)
    assert os.path.exists(pdf)
