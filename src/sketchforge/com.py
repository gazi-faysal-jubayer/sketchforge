"""SolidWorks COM session: one dedicated COM thread, typed (early-bound) wrappers, connect/reconnect.

Every COM object lives and dies on the single worker thread. Tools pass a callable to `run()`
and get plain Python data back.
"""
from __future__ import annotations

import concurrent.futures as cf
import contextlib
import ctypes
import logging
import os
import subprocess
import sys
import threading
import types
import winreg
from ctypes import wintypes

import pythoncom
import pywintypes
import win32com.client as wc
from win32com.client import gencache

log = logging.getLogger("sketchforge")

SW_TLB = "{83A33D31-27C5-11CE-BFD4-00400513BB57}"  # sldworks.tlb
CONST_TLB = "{4687F359-55D0-4CD3-B6CF-2EB42C11F989}"  # swconst.tlb
TIMEOUT = float(os.environ.get("SKETCHFORGE_TIMEOUT", "300"))
# HRESULTs that mean the SolidWorks process is gone.
DEAD = {-2147023174, -2147417848, -2147023170, -2147418111, -2147220999}


class SWError(Exception):
    def __init__(self, error: str, code=None, hint: str | None = None):
        super().__init__(error)
        self.error, self.code, self.hint = error, code, hint


def _tlb_major(guid: str) -> int:
    with winreg.OpenKey(winreg.HKEY_CLASSES_ROOT, rf"TypeLib\{guid}") as k:
        vers = [winreg.EnumKey(k, i) for i in range(winreg.QueryInfoKey(k)[0])]
    return max(int(v.split(".")[0], 16) for v in vers)  # registry keys are hex


def _load_typelibs():
    # makepy can print progress; stdout belongs to the MCP protocol.
    with contextlib.redirect_stdout(sys.stderr):
        sw = gencache.EnsureModule(SW_TLB, 0, _tlb_major(SW_TLB), 0)
        major = _tlb_major(CONST_TLB)
        gencache.EnsureModule(CONST_TLB, 0, major, 0)
    tlb = pythoncom.LoadRegTypeLib(CONST_TLB, major, 0)
    flat, enums = {}, {}
    for i in range(tlb.GetTypeInfoCount()):
        ti = tlb.GetTypeInfo(i)
        attr = ti.GetTypeAttr()
        if attr.typekind != pythoncom.TKIND_ENUM:
            continue
        members = {}
        for j in range(attr.cVars):
            vd = ti.GetVarDesc(j)
            name = ti.GetNames(vd.memid)[0]
            members[vd.value] = name
            flat.setdefault(name, vd.value)
        enums[tlb.GetDocumentation(i)[0]] = members
    return sw, types.SimpleNamespace(**flat), enums


_pool = cf.ThreadPoolExecutor(max_workers=1, initializer=pythoncom.CoInitialize, thread_name_prefix="sw-com")
_stuck: cf.Future | None = None  # a call that timed out and may still hold the COM thread

# Worker-thread state. Only touched inside run().
mod = C = ENUMS = None
state = types.SimpleNamespace(app=None, pid=None, launched=False, mode=None, ours=[])


def run(fn, timeout: float | None = None):
    """Run fn() on the COM thread; concurrent calls queue. After a call times out (e.g. a modal dialog),
    new calls are refused until it finishes, so they don't pile up behind it."""
    global _stuck
    if _stuck is not None and not _stuck.done():
        raise SWError("SolidWorks is still busy with a call that timed out",
                      hint="A dialog may be open in SolidWorks. Dismiss it, or call sw_connect(mode='restart') if the server launched SolidWorks.")
    fut = _pool.submit(_guarded, fn)
    try:
        return fut.result(timeout or TIMEOUT)
    except cf.TimeoutError:
        _stuck = fut
        raise SWError(f"Timed out after {timeout or TIMEOUT:.0f}s", code="timeout",
                      hint="Raise SKETCHFORGE_TIMEOUT for very large files, or check SolidWorks for a modal dialog.") from None


def _guarded(fn):
    global mod, C, ENUMS
    if mod is None:
        mod, C, ENUMS = _load_typelibs()
    try:
        return fn()
    except pywintypes.com_error as e:
        if e.hresult in DEAD:
            state.app = None
            raise SWError("Lost connection to SolidWorks (it closed or crashed)", code=e.hresult,
                          hint="The next call reconnects automatically.") from None
        raise


def cast(obj, iface: str):
    """Typed wrapper for a SolidWorks object (SW objects expose no IDispatch type info).
    Only relabels the object's IDispatch: SolidWorks routes every Invoke to the object's primary
    dispatch. Fine for ModelDoc2 <-> PartDoc/AssemblyDoc/DrawingDoc (merged dispatch), wrong for
    e.g. ISketch -> IFeature. Get such objects from an API that returns them (FeatureByName, ...)."""
    if obj is None:
        return None
    cls = getattr(mod, iface)
    ole = getattr(obj, "_oleobj_", obj)
    return cls(ole.QueryInterface(cls.CLSID, pythoncom.IID_IDispatch))


def _unk(model):
    return getattr(model, "_oleobj_", model).QueryInterface(pythoncom.IID_IUnknown)


def own(model):
    """Remember a document this server opened/created. By COM identity: titles change on save/export."""
    if not is_ours(model):
        state.ours.append(_unk(model))


def is_ours(model) -> bool:
    u = _unk(model)
    return any(u == o for o in state.ours)


def disown(model):
    u = _unk(model)
    state.ours[:] = [o for o in state.ours if o != u]


def _sw_pids() -> set[int]:
    out = subprocess.run(["tasklist", "/FI", "IMAGENAME eq SLDWORKS.exe", "/FO", "CSV", "/NH"],
                         capture_output=True, text=True).stdout
    return {int(line.split('","')[1]) for line in out.splitlines() if line.startswith('"SLDWORKS')}


def _dismiss_startup_dialogs(before: set[int], stop: threading.Event, seen: list[str]):
    """While we launch SolidWorks, press OK on its message boxes (e.g. 'Toolbar information is
    inconsistent' after a crash). Invisible instances would otherwise wait on them forever."""
    user32 = ctypes.windll.user32
    proc = ctypes.WINFUNCTYPE(wintypes.BOOL, wintypes.HWND, wintypes.LPARAM)
    while not stop.wait(1.0):
        new = _sw_pids() - before

        def cb(h, _):
            pid = wintypes.DWORD()
            user32.GetWindowThreadProcessId(h, ctypes.byref(pid))
            if pid.value in new and user32.IsWindowVisible(h):
                buf = ctypes.create_unicode_buffer(256)
                user32.GetClassNameW(h, buf, 256)
                if buf.value == "#32770":
                    user32.GetWindowTextW(h, buf, 256)
                    seen.append(buf.value)
                    user32.PostMessageW(h, 0x0111, 1, 0)  # WM_COMMAND, IDOK
            return True

        if new:
            user32.EnumWindows(proc(cb), 0)


def connect(mode: str = "auto"):
    """auto: attach if running else start headless. attach | headless | visible | restart."""
    if mode == "restart":
        kill()
        mode = state.mode or "headless"
    before = _sw_pids()
    if mode == "attach" and not before:
        raise SWError("SolidWorks is not running", hint="Start it, or use mode='headless'.")
    stop, seen = threading.Event(), []
    if not before:
        threading.Thread(target=_dismiss_startup_dialogs, args=(before, stop, seen), daemon=True).start()
    try:
        # SolidWorks is a multi-use COM server: DispatchEx attaches to a running instance if there is one.
        app = cast(wc.DispatchEx("SldWorks.Application"), "ISldWorks")
    finally:
        stop.set()
    if seen:
        log.warning("dismissed SolidWorks startup dialogs: %s", seen)
    pid = app.GetProcessID()
    launched = pid not in before
    # Invisible and not under user control = a headless instance an earlier server run left behind
    # (client killed before shutdown). Adopt it so restart/shutdown work. A user-started SolidWorks
    # always has UserControl set, even while still loading.
    adopted = not launched and not app.Visible and not app.UserControl
    if adopted:
        log.warning("adopting invisible SolidWorks pid=%s from an earlier run", pid)
    state.app, state.pid, state.launched = app, pid, launched or adopted
    state.mode = "attach" if not state.launched else ("visible" if mode == "visible" and launched else "headless")
    if state.launched and pid not in before:
        app.Visible = state.mode == "visible"
        app.UserControl = state.mode == "visible"
        app.CommandInProgress = state.mode == "headless"  # faster out-of-process calls
    log.info("connected pid=%s launched=%s mode=%s", pid, state.launched, state.mode)
    return app


def sw():
    """Current ISldWorks, connecting on first use (SKETCHFORGE_MODE, default auto)."""
    if state.app is None:
        connect(os.environ.get("SKETCHFORGE_MODE", "auto"))
    return state.app


def force_kill() -> bool:
    """Kill SolidWorks only if this server launched it. Safe from any thread (frees a stuck COM call)."""
    if state.launched and state.pid:
        subprocess.run(["taskkill", "/PID", str(state.pid), "/F"], capture_output=True)
        return True
    return False


def kill():
    """COM-thread shutdown: exit politely, then make sure it is gone."""
    if state.app is not None and state.launched:
        with contextlib.suppress(pywintypes.com_error):
            state.app.ExitApp()
    force_kill()
    state.app = None
    state.ours.clear()


def wait_idle(seconds: float = 30) -> bool:
    if _stuck is None:
        return True
    with contextlib.suppress(Exception):
        _stuck.result(seconds)
    return _stuck.done()


def shutdown():
    """Server exit: close an invisible instance we launched (discarding unsaved work: nobody can see or
    save it). A visible instance stays open for the user."""
    if state.app is not None and state.launched and state.mode == "headless":
        with contextlib.suppress(Exception):
            state.app.CloseAllDocuments(True)
        kill()
