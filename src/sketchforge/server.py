"""Entry point: `sketchforge` or `python -m sketchforge`."""
from __future__ import annotations

import importlib
import logging
import os
import pkgutil
import sys

from . import com, tools
from .app import mcp


def load_tools():
    """Import tool modules; each registers its own tools. SKETCHFORGE_TOOLS=part,drawing,... loads only those
    groups (plus core and sketch): every tool schema is sent to the model on each request, so fewer = cheaper."""
    only = {s.strip() for s in os.environ.get("SKETCHFORGE_TOOLS", "").split(",") if s.strip()}
    for m in pkgutil.iter_modules(tools.__path__):
        if not only or m.name in only | {"core", "sketch"}:
            importlib.import_module(f"{tools.__name__}.{m.name}")


def main():
    log_dir = os.path.join(os.environ.get("LOCALAPPDATA", "."), "sketchforge")
    os.makedirs(log_dir, exist_ok=True)
    logging.basicConfig(  # never stdout: it carries the MCP protocol
        force=True,  # the mcp package configures logging on import; without force ours is ignored
        level=os.environ.get("SKETCHFORGE_LOG", "INFO"),
        format="%(asctime)s %(levelname)s %(name)s: %(message)s",
        handlers=[logging.StreamHandler(sys.stderr), logging.FileHandler(os.path.join(log_dir, "server.log"), encoding="utf-8")],
    )
    load_tools()
    logging.getLogger("sketchforge").info("SketchForge server starting (%d tools)", len(mcp._tool_manager.list_tools()))
    transport = os.environ.get("SKETCHFORGE_TRANSPORT", "stdio")
    try:
        if transport == "stdio":
            mcp.run()
        else:
            mcp.run(transport, host="127.0.0.1", port=int(os.environ.get("SKETCHFORGE_PORT", "8765")))
    finally:  # client gone: don't leave an invisible SolidWorks holding a license
        if com.state.app is not None:
            try:
                com.run(com.shutdown, 60)
            except Exception:
                com.force_kill()


if __name__ == "__main__":
    main()
