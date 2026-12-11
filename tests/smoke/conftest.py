"""Real-SolidWorks smoke tests. Run: pytest -m sw tests/smoke"""
import json

import pytest

from solidworks_mcp import com
from solidworks_mcp.server import load_tools

load_tools()


def call(fn, **kw):
    """Call a tool, parse its JSON, fail the test with SolidWorks' own message if not ok."""
    res = json.loads(fn(**kw))
    assert res["ok"], res
    return res


@pytest.fixture(scope="session", autouse=True)
def sw():
    from solidworks_mcp.tools import core
    call(core.sw_connect, mode="headless")
    yield
    com.run(lambda: [com.sw().CloseAllDocuments(True)] if com.state.launched else None)
    com.run(com.kill)


@pytest.fixture
def out(tmp_path):
    return tmp_path


@pytest.fixture
def new_part():
    from solidworks_mcp.tools import core
    r = call(core.doc_new, kind="part")
    yield r["title"]
    json.loads(core.doc_close(title=r["title"], force=True))
