# SolidWorks add-in

The optional add-in adds a **Tools > SketchForge** menu (status, open log, copy client config) and a task pane that tails the server log. See [addin/README.md](../addin/README.md) to build and install it.

| Item | Status |
|---|---|
| Builds with the stock .NET Framework `csc.exe` (C# 5, interop types embedded) | verified |
| Exposes `ISwAddin`, the command callbacks, and COM register/unregister hooks | verified (reflection) |
| Registers with `register.ps1` (Administrator) | verified |
| Loads automatically when you start SolidWorks normally; menu under **Tools > SketchForge** with 3 commands; task pane shows the server log | verified |
| Loads in an invisible, automation-started SolidWorks | not automatic (SolidWorks skips startup add-ins there); `LoadAddIn(<dll path>)` loads it, verified |
| If the menu or pane can't be created, it still loads and writes why to `%LOCALAPPDATA%\sketchforge\addin.log` | yes |
