"""Shared MCP server instance and the @tool decorator every tool module uses."""
from __future__ import annotations

import functools
import json
import logging
import math

import pywintypes
from mcp.server.mcpserver import MCPServer

from . import com
from .com import SWError

log = logging.getLogger("solidworks_mcp")

mcp = MCPServer(
    "solidworks",
    instructions=(
        "Drive SolidWorks. Lengths are mm, angles degrees, mass g, unless a tool says otherwise. "
        "Every tool returns compact JSON: {ok:true,...} or {ok:false,error,code,hint}. "
        "Model XY plane = Front Plane, XZ = Top Plane, YZ = Right Plane. "
        "Pick faces/edges by a point on them (mm, model coordinates). Use model_info to see features, "
        "dimensions and rebuild errors before editing an unfamiliar model."
    ),
)


def _round(v):
    if isinstance(v, float):
        return round(v, 6) if math.isfinite(v) else None
    if isinstance(v, dict):
        return {k: _round(x) for k, x in v.items() if x is not None}
    if isinstance(v, (list, tuple)):
        return [_round(x) for x in v]
    return v


def dumps(d) -> str:
    return json.dumps(_round(d), separators=(",", ":"), default=str)


def tool(fn=None, *, com_thread: bool = True, timeout: float | None = None):
    """Register fn as an MCP tool. Runs it on the COM thread; any failure becomes {ok:false,...}."""
    def deco(f):
        @functools.wraps(f)
        def wrapper(*a, **kw):
            try:
                res = com.run(lambda: f(*a, **kw), timeout) if com_thread else f(*a, **kw)
                out = {"ok": True}
                out.update(res if isinstance(res, dict) else {"result": res})
                return dumps(out)
            except SWError as e:
                return dumps({"ok": False, "error": e.error, "code": e.code, "hint": e.hint})
            except pywintypes.com_error as e:
                log.warning("tool %s: COM error", f.__name__, exc_info=True)
                msg = (e.excepinfo[2] if e.excepinfo and e.excepinfo[2] else e.strerror)
                hint = "Argument type mismatch: check units/types" if e.hresult == -2147352571 else None
                return dumps({"ok": False, "error": f"COM: {msg}", "code": e.hresult, "hint": hint})
            except Exception as e:  # never let one bad call kill the server
                log.exception("tool %s failed", f.__name__)
                return dumps({"ok": False, "error": f"{type(e).__name__}: {e}"})
        mcp.tool(structured_output=False)(wrapper)
        return wrapper
    return deco(fn) if fn else deco
