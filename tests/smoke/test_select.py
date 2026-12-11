import pytest

from solidworks_mcp import com
from solidworks_mcp.helpers import doc, sel_count, select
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

    def miss():
        select(doc(), [{"type": "FACE", "at": [5, 45, 5]}])  # in the air
    with pytest.raises(Exception, match="Could not select"):
        com.run(miss)
