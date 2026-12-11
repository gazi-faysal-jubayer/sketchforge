# Build the add-in DLL with the C# compiler that ships with Windows (.NET Framework 4.x). No SDK needed.
param([string]$SwDir)
$ErrorActionPreference = "Stop"
if (-not $SwDir) {
    $SwDir = Get-ChildItem "HKLM:\SOFTWARE\SolidWorks" | Where-Object { $_.PSChildName -match '^SOLIDWORKS \d{4}$' } |
        Sort-Object PSChildName | Select-Object -Last 1 |
        ForEach-Object { (Get-ItemProperty (Join-Path $_.PSPath "Setup"))."SolidWorks Folder" }
}
$redist = Join-Path $SwDir "api\redist"
if (-not (Test-Path (Join-Path $redist "SolidWorks.Interop.sldworks.dll"))) { throw "SolidWorks interop DLLs not found in $redist (pass -SwDir)" }
$fw = "$env:WINDIR\Microsoft.NET\Framework64\v4.0.30319"
New-Item -ItemType Directory -Force "$PSScriptRoot\bin" | Out-Null
# /link embeds the interop types, so the DLL has no runtime dependency on interop assemblies.
& "$fw\csc.exe" /nologo /target:library /optimize+ /out:"$PSScriptRoot\bin\SolidWorksMcp.Addin.dll" `
    /link:"$redist\SolidWorks.Interop.sldworks.dll" /link:"$redist\SolidWorks.Interop.swconst.dll" `
    /link:"$redist\SolidWorks.Interop.swpublished.dll" `
    /reference:System.Windows.Forms.dll /reference:System.Drawing.dll "$PSScriptRoot\ClaudeMcpAddin.cs"
if ($LASTEXITCODE) { throw "csc failed" }
Write-Host "Built $PSScriptRoot\bin\SolidWorksMcp.Addin.dll"
