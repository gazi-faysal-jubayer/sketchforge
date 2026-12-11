import json
import os

import pytest

from solidworks_mcp import com
from solidworks_mcp.tools import core

from .conftest import call

pytestmark = pytest.mark.sw


def _box(title):
    """Minimal box through sw_python-free raw API so core is tested on its own."""
    def build():
        from solidworks_mcp.helpers import doc, feat_out
        m = doc(title)
        m.Extension.SelectByID2("Front Plane", "PLANE", 0, 0, 0, False, 0, None, 0)
        sk = m.SketchManager
        sk.InsertSketch(True)
        sk.CreateCornerRectangle(0, 0, 0, 0.05, 0.03, 0)
        sk.InsertSketch(True)
        f = m.FeatureManager.FeatureExtrusion3(True, False, False, 0, 0, 0.01, 0, False, False, False, False, 0, 0,
                                               False, False, False, False, True, True, True, 0, 0, False)
        return feat_out(m, f, "extrude")
    return com.run(build)


def test_status_new_info_dims_save_export_reopen(new_part, out):
    assert call(core.sw_status)["connected"]
    assert _box(new_part)["feature"] == "Boss-Extrude1"
    info = call(core.model_info, what=["summary", "dims", "mass", "errors", "features"])
    assert info["bodies"] == 1 and info["errors"] == []
    assert abs(info["mass"]["volume_mm3"] - 15000) < 1
    assert [round(s) for s in info["size_mm"]] == [50, 30, 10]
    dname = next(k for k in info["dims"] if "Boss-Extrude1" in k)
    call(core.dim_set, values={dname: 20})
    assert abs(call(core.model_info, what=["mass"])["mass"]["volume_mm3"] - 30000) < 1

    call(core.doc_props, set={"PartNo": "BX-1"})
    p = str(out / "box.SLDPRT")
    assert call(core.doc_save, path=p)["bytes"] > 0
    for ext in ("step", "stl"):
        assert call(core.doc_save, path=str(out / f"box.{ext}"), copy=True)["bytes"] > 0
    title = call(core.doc_list)["docs"][0]["title"]
    call(core.doc_close, title=title)

    r = call(core.doc_open, path=p)
    assert call(core.doc_props, title=r["title"])["props"]["PartNo"] == "BX-1"
    call(core.doc_close, title=r["title"])
    for mode in ("lightweight", "ldr"):  # large-file modes open and can be measured
        r = call(core.doc_open, path=p, mode=mode)
        assert call(core.model_info, title=r["title"])["size_mm"][0] == pytest.approx(50)
        call(core.doc_close, title=r["title"])
    call(core.doc_new, kind="part")  # keep fixture's close happy


def test_errors_are_clean():
    r = json.loads(core.doc_open(path=r"C:\definitely\missing.SLDPRT"))
    assert not r["ok"] and "not found" in r["error"]
    r = json.loads(core.dim_set(values={"NOPE@Nothing": 1}))
    assert not r["ok"] or r.get("not_found_or_rejected")
    r = json.loads(core.sw_python(code="result=1"))
    assert not r["ok"] and "SWMCP_ALLOW_CODE" in r["hint"]
