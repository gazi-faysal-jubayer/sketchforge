# Claude MCP add-in for SolidWorks (optional)

The MCP server works without this add-in: it drives SolidWorks from outside over COM. The add-in only makes that connection visible inside SolidWorks.

- **Tools > SketchForge** menu:
  - **Status** shows when the server was last active and the last log lines.
  - **Open log** opens the log in Notepad.
  - **Copy Claude config** copies a ready `claude_desktop_config.json` snippet. It sets `SKETCHFORGE_MODE=attach`, so Claude works in *this* SolidWorks window.
- **Task pane** shows the server log live, refreshed every 2 seconds.

## Build
No SDK is needed. It compiles with the C# compiler that ships with Windows:
```powershell
cd addin
.\build.ps1                      # finds SolidWorks from the registry, or pass -SwDir "J:\solidworks\SOLIDWORKS"
```

## Install (Administrator PowerShell)
```powershell
.\register.ps1                   # RegAsm /codebase + SolidWorks add-in keys
.\register.ps1 -Unregister       # remove
```
Then restart SolidWorks. If **SketchForge** isn't ticked, enable it under **Tools > Add-Ins**.

Registration writes `HKLM\SOFTWARE\SolidWorks\AddIns\{6A1E3B52-8C1D-4E1B-9C7A-3F5D2E8B4A61}`, so it needs admin rights.
