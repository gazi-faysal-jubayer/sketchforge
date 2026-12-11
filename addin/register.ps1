# Register the add-in with COM and SolidWorks. Run from an elevated (Administrator) PowerShell.
# -Unregister removes it again.
param([switch]$Unregister)
$ErrorActionPreference = "Stop"
$dll = "$PSScriptRoot\bin\SolidWorksMcp.Addin.dll"
if (-not (Test-Path $dll)) { throw "Build first: .\build.ps1" }
$regasm = "$env:WINDIR\Microsoft.NET\Framework64\v4.0.30319\RegAsm.exe"
if ($Unregister) {
    & $regasm /nologo /u $dll
} else {
    & $regasm /nologo /codebase $dll
    # Let "Copy Claude config" fill in this checkout's server path.
    $exe = Resolve-Path "$PSScriptRoot\..\.venv\Scripts\solidworks-mcp.exe" -ErrorAction SilentlyContinue
    if ($exe) { New-Item -Force "HKCU:\Software\SolidWorksMcp" | Set-ItemProperty -Name ServerExe -Value $exe.Path }
}
if ($LASTEXITCODE) { throw "RegAsm failed" }
Write-Host "Done. Restart SolidWorks; enable 'Claude MCP' under Tools > Add-Ins if it is not ticked."
