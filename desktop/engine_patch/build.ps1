# build.ps1 - compile MtBridge.dll (doorstop-direct, no mod loader) and
# deploy it next to the engine.
#
# Layout produced:
#   D:\Apps\MateEngine\MtBridge\MtBridge.dll      <- doorstop target
#   D:\Apps\MateEngine\MtBridge\libs\             <- Harmony/MonoMod libs
#   doorstop_config.ini retargeted to the MtBridge.dll
#
# Compiled against the Windows .NET Framework + the engine's own
# UnityEngine modules. Unity Mono satisfies the same contracts at runtime.

$ErrorActionPreference = "Stop"
$engine = "D:\Apps\MateEngine"
$managed = Join-Path $engine "MateEngineX_Data\Managed"
$csc = "C:\Windows\Microsoft.NET\Framework64\v4.0.30319\csc.exe"
if (-not (Test-Path $csc)) { $csc = "C:\Windows\Microsoft.NET\Framework\v4.0.30319\csc.exe" }
$fwork = Split-Path $csc

$base = Join-Path $engine "MtBridge"
$libs = Join-Path $base "libs"
New-Item -ItemType Directory -Force $libs, (Join-Path $engine "BepInEx\core") | Out-Null
$out = Join-Path $base "MtBridge.dll"

# stage Harmony/MonoMod libs (they ship inside the BepInEx core folder,
# which stays as a plain library source - its preloader never runs)
foreach ($lib in @("0Harmony.dll", "MonoMod.RuntimeDetour.dll", "MonoMod.Utils.dll",
                   "Mono.Cecil.dll", "Mono.Cecil.Mdb.dll", "Mono.Cecil.Rocks.dll"))
{
    $src = Join-Path $engine "BepInEx\core\$lib"
    if (Test-Path $src) { Copy-Item $src (Join-Path $libs $lib) -Force }
}

$refs = @(
    (Join-Path $fwork "mscorlib.dll"),
    (Join-Path $fwork "System.dll"),
    (Join-Path $fwork "System.Core.dll"),
    (Join-Path $managed "UnityEngine.CoreModule.dll"),
    (Join-Path $managed "UnityEngine.dll"),
    (Join-Path $managed "UnityEngine.SceneModule.dll"),
    # typed engine access (VRMLoader / UniversalBlendshapes)
    (Join-Path $managed "Assembly-CSharp.dll")
) | Where-Object { Test-Path $_ }

$argList = @("/target:library", "/optimize+", "/warn:0", ("/out:" + $out))
foreach ($r in $refs) { $argList += ("/r:" + $r) }
$argList += (Join-Path $PSScriptRoot "MtBridgePlugin.cs")
& $csc @argList
if ($LASTEXITCODE -ne 0) { throw "csc failed with $LASTEXITCODE" }

# tiny mscorlib-only doorstop entry (doorstop's early load cannot resolve
# UnityEngine/Harmony references; the bootstrap defers to MtBridge.dll)
$boot = Join-Path $base "MtBridgeBootstrap.dll"
& $csc /nologo /target:library /out:$boot `
    /r:$fwork\mscorlib.dll `
    (Join-Path $PSScriptRoot "MtBridgeBootstrap.cs")
if ($LASTEXITCODE -ne 0) { throw "bootstrap csc failed" }

# retarget doorstop: same proxy (winhttp.dll), the bootstrap is the target
$cfg = Join-Path $engine "doorstop_config.ini"
(Get-Content $cfg) -replace 'target_assembly = .*', 'target_assembly = MtBridge\MtBridgeBootstrap.dll' |
    Set-Content $cfg -Encoding Ascii

Write-Host ("deployed: " + $out)
Write-Host ("bootstrap: " + $boot)
Get-Item $out, $boot | ForEach-Object { "{0:N0} bytes  {1}" -f $_.Length, $_.Name }
Select-String -Path $cfg -Pattern 'target_assembly' | ForEach-Object { $_.Line.Trim() }
