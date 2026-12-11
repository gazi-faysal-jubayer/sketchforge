import pytest

from solidworks_mcp import com
from solidworks_mcp.helpers import cast, doc, sel_count, select
from solidworks_mcp.tools import sketch as sk

from .conftest import call

pytestmark = pytest.mark.sw


def test_point_picks_on_revolved_cylinder(new_part):
    """Top disc of a revolve is missed by SelectByID2 headless; the ray fallback must find it."""
    call(sk.sketch, on="front", entities=[{"centerline": [0, 0, 0, 50]}, {"rect": [0, 0, 20, 40]}])

    def revolve():
        m = doc()
        select(m, [{"name": "Sketch1", "type": "SKETCH"}])
        assert m.FeatureManager.FeatureRevolve2(True, True, False, False, False, False, 0, 0, 6.283185307, 0,
                                                False, False, 0, 0, 0, 0, 0, True, True, True) is not None
    com.run(revolve)

    def picks():
        m = doc()
        select(m, [{"type": "FACE", "at": [5, 40, 5]}, {"type": "EDGE", "at": [20, 40, 0]},
                   {"type": "FACE", "at": [0, 0, 10]}])
        return sel_count(m)
    assert com.run(picks) == 3

    def top_edge_not_bottom():
        """SelectByID2 picks the bottom rim for a top-rim point when viewed along Y; we must not."""
        m = doc()
        select(m, [{"type": "EDGE", "at": [20, 40, 0]}])
        e = cast(cast(m.SelectionManager, "ISelectionMgr").GetSelectedObject6(1, -1), "IEdge")
        return e.GetClosestPointOn(0.02, 0.04, 0)[1]
    assert com.run(top_edge_not_bottom) == pytest.approx(0.04, abs=1e-6)

    def miss():
        select(doc(), [{"type": "FACE", "at": [5, 45, 5]}])  # in the air
    with pytest.raises(Exception, match="Could not select"):
        com.run(miss)
