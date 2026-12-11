# SolidWorks add-in

The optional add-in adds a **SketchForge** menu (status, open log, copy client config) and a task pane that tails the server log. See [addin/README.md](../addin/README.md) to build and install it.

| Item | Status |
|---|---|
| Builds with the stock .NET Framework `csc.exe` (C# 5, interop types embedded) | verified |
| Exposes `ISwAddin`, the command callbacks, and COM register/unregister hooks | verified (reflection) |
| Loads inside SolidWorks after `register.ps1` | **unverified**: registration needs an Administrator shell |
