import math

import pytest

from solidworks_mcp import com
from solidworks_mcp.helpers import doc, feat_out, select
from solidworks_mcp.tools import assembly as A, core, sketch as sk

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


def _make_parts(out):
    # plate 100x40x10 on top plane (Y up), one 10 mm through hole at (20, -20)
    plate = call(core.doc_new, kind="part")["title"]
    call(sk.sketch, on="top", entities=[{"rect": [0, 0, 100, 40]}])
    _extrude(10)
    call(sk.sketch, on={"type": "FACE", "at": [50, 10, -30]}, entities=[{"circle": [20, 20, 5]}])
    _extrude(0, cut=True)  # through all
    p_plate = str(out / "plate.SLDPRT")
    call(core.doc_save, path=p_plate)
    # pin d=9.8 h=30 standing on top plane at origin
    call(core.doc_new, kind="part")
    call(sk.sketch, on="top", entities=[{"circle": [0, 0, 4.9]}])
    _extrude(30)
    p_pin = str(out / "pin.SLDPRT")
    call(core.doc_save, path=p_pin)
    return p_plate, p_pin


def test_insert_mate_pattern_interference(new_part, out):
    p_plate, p_pin = _make_parts(out)
    asm = call(core.doc_new, kind="assembly")["title"]
    base = call(A.asm_insert, path=p_plate, fix=True)
    assert base["fixed"]
    pin = call(A.asm_insert, path=p_pin, at=[200, 50, 0])
    comps = call(A.asm_components)["components"]
    assert len(comps) == 2
    base_name, pin_name = base["name"], pin["name"]  # GetComponents order is not insertion order

    # Plate origin may not sit at assembly origin; ask where things are
    bx = next(c for c in comps if c["name"] == base_name)["at_mm"]
    hole_side = [bx[0] + 20 + 5, bx[1] + 5, bx[2] - 20]   # point on the hole wall
    top = [bx[0] + 50, bx[1] + 10, bx[2] - 35]             # point on the plate's top face
    px = next(c for c in comps if c["name"] == pin_name)["at_mm"]
    pin_side = [px[0] + 4.9, px[1] + 15, px[2]]            # pin cylinder

    call(A.mate, kind="concentric", a={"type": "FACE", "at": hole_side}, b={"type": "FACE", "at": pin_side})
    px = next(c for c in call(A.asm_components)["components"] if c["name"] == pin_name)["at_mm"]  # it moved
    pin_bottom = [px[0] + 1, px[1], px[2] + 1]
    call(A.mate, kind="coincident", a={"type": "FACE", "at": [bx[0] + 50, bx[1], bx[2] - 35]},
         b={"type": "FACE", "at": pin_bottom}, align="aligned")
    comps = call(A.asm_components)["components"]
    pin_at = next(c for c in comps if c["name"] == pin_name)["at_mm"]
    assert pin_at[0] == pytest.approx(bx[0] + 20, abs=0.01) and pin_at[2] == pytest.approx(bx[2] - 20, abs=0.01)

    assert call(A.interference)["count"] == 0
    r = call(A.component_pattern, components=[pin_name], count=3, spacing=30,
             direction={"type": "EDGE", "at": [bx[0] + 50, bx[1] + 10, bx[2]]})
    assert r["type"] == "LocalLPattern"
    assert call(A.asm_components)["count"] == 4  # plate + pin + 2 pattern instances
    c = call(A.component_pattern, components=[pin_name], kind="circular", count=2, angle=90,
             direction={"type": "EDGE", "at": [bx[0], bx[1] + 5, bx[2]]})
    assert c["type"] == "LocalCirPattern"
    # reference geometry by component (documented Sel form); pin rotation is still free, so this is not over-defined
    call(A.mate, kind="parallel", a={"component": base_name, "name": "Front Plane", "type": "PLANE"},
         b={"component": pin_name, "name": "Front Plane", "type": "PLANE"})
    call(A.asm_fix, component=pin_name, fixed=True)
    asm_path = str(out / "asm.SLDASM")
    call(core.doc_save, path=asm_path)
    call(core.doc_close)  # active = the assembly (save-as renamed it)

    # large assembly modes: reopen lightweight and LDR, still readable
    for mode in ("lightweight", "ldr"):
        r = call(core.doc_open, path=asm_path, mode=mode)
        n = call(A.asm_components, title=r["title"])["count"]
        # lightweight: plate + pin + 3 pattern instances; LDR also lists pattern entries, so >=
        assert n == 5 if mode == "lightweight" else n >= 5
        call(core.doc_close, title=r["title"])
