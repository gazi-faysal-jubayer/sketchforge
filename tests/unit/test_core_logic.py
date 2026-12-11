"""Logic tests that need no SolidWorks."""
import json
import time

import pytest

from solidworks_mcp import com, helpers
from solidworks_mcp.app import dumps, tool
from solidworks_mcp.com import SWError


@pytest.fixture(autouse=True)
def fake_typelibs(monkeypatch):
    monkeypatch.setattr(com, "mod", object())  # skip real typelib loading
    monkeypatch.setattr(com, "ENUMS", {"swFileLoadError_e": {1: "swGenericError", 2: "swFileNotFoundError", 8192: "swFutureVersion"}})
    com.wait_idle(5)


def test_decode_exact_and_bitmask():
    assert helpers.decode("swFileLoadError_e", 2) == "swFileNotFoundError"
    assert helpers.decode("swFileLoadError_e", 8193) == ["swGenericError", "swFutureVersion"]
    assert helpers.decode("nope_e", 7) == 7


def test_dumps_is_compact_and_rounded():
    assert dumps({"a": 1 / 3, "b": None, "c": [float("nan")]}) == '{"a":0.333333,"c":[null]}'


def test_tool_success_and_errors():
    @tool
    def good() -> dict:
        return {"x": 1}

    @tool
    def sw_fail() -> dict:
        raise SWError("boom", code=5, hint="fix it")

    @tool
    def crash() -> dict:
        raise ValueError("bad")

    assert json.loads(good()) == {"ok": True, "x": 1}
    assert json.loads(sw_fail()) == {"ok": False, "error": "boom", "code": 5, "hint": "fix it"}
    assert json.loads(crash()) == {"ok": False, "error": "ValueError: bad"}


def test_runs_on_single_com_thread():
    import threading
    names = {com.run(lambda: threading.current_thread().name) for _ in range(3)}
    assert len(names) == 1 and names.pop().startswith("sw-com")


def test_timeout_then_busy_refusal():
    with pytest.raises(SWError) as e:
        com.run(lambda: time.sleep(1.0), timeout=0.1)
    assert e.value.code == "timeout"
    with pytest.raises(SWError, match="busy"):
        com.run(lambda: 1)
    assert com.wait_idle(5)
    assert com.run(lambda: 2) == 2


def test_point_conversion():
    assert helpers.pt([10, 20, 0]) == [0.01, 0.02, 0.0]
    assert helpers.to_mm([0.01]) == [10.0]


def test_tool_group_filter(monkeypatch):
    import importlib
    import pkgutil
    from solidworks_mcp import server, tools
    seen = []
    monkeypatch.setattr(importlib, "import_module", lambda name: seen.append(name.rsplit(".", 1)[1]))
    monkeypatch.setenv("SWMCP_TOOLS", "part, drawing")
    server.load_tools()
    present = {m.name for m in pkgutil.iter_modules(tools.__path__)}
    assert set(seen) == {"core", "sketch", "part", "drawing"} & present
def test_concurrent_calls_queue_instead_of_failing():
    import threading
    out = []
    ts = [threading.Thread(target=lambda i=i: out.append(com.run(lambda: (time.sleep(0.2), i)[1]))) for i in range(3)]
    [t.start() for t in ts]
    [t.join() for t in ts]
    assert sorted(out) == [0, 1, 2]
