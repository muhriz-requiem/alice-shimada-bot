# Canonical build. Any change to these flags is a NEW build tag; do not edit in
# place. Writes the parameters next to the output so a directory is never
# ambiguous about how it was made.
param(
    [string]$Tag = "v16",
    [string]$Height = "210"
)

$ErrorActionPreference = "Continue"   # native tools write warnings to stderr;
                                      # judge success by exit code, not by stderr
$repo    = "D:\AliceShimadaBot"
$blender = "D:\Apps\Blender-5.2.5\blender.exe"
$vrm     = Join-Path $repo "assets\models\Alice VRM\Alice_original.vrm"
$out     = Join-Path $repo "assets\print\$Tag"
$tools   = Join-Path $repo "desktop\convert\printable"

# --- canonical parameters -------------------------------------------------
$params = [ordered]@{
    tag             = $Tag
    vrm             = "assets/models/Alice VRM/Alice_original.vrm"
    height_mm       = [double]$Height
    voxel_mm        = 0.5
    head_voxel_mm   = 0.5        # v33: back to the smooth base (0.3 exposed patch rims)
    pose            = "skip"
    flat_chest      = $true
    socket_depth_mm = 0.0        # waterslide film needs no seat
    crotch_smooth   = $true
    nose_smooth     = $true      # v21: round the wedge nose fin
    eyelid_ridge_mm = 0.0        # v33: no raised lid - paint carries it
    face_smooth     = $false     # v33: replaced by flatten_face
    mouth_clamp     = $false     # v33: mouth is flat; decal carries the smile
    hair_mode       = "clumps"   # v20: closed solids, cards do not slice
    hair_clump_voxel = 0.45
    hair_thickness  = 1.1        # legacy card mode only
    hair_separate   = $true
    skirt_rebuild   = $true
    skirt_thickness = 1.5
    props           = $true
    base_size_mm    = "149.8 x 143.2 x 4.0"
    panel_size_mm   = "144.0 x 108.2 x 3.0"
    blender         = $blender
}

New-Item -ItemType Directory -Force $out | Out-Null
Remove-Item (Join-Path $out '*.stl') -ErrorAction SilentlyContinue

Write-Host "building $Tag ..."
& $blender -b --python (Join-Path $tools 'build_figure.py') -- `
    --vrm $vrm --out $out --height $Height --pose skip --head-voxel 0.5 `
    --flat-chest --socket-depth 0 --smooth-nose --flatten-face --no-mouth-clamp `
    --hair-clumps --clump-voxel 0.45 `
    --skirt-thickness 1.5 2>&1 | Select-String -Pattern '\[figure\]|\[hair\]|Error|SANITY'
if ($LASTEXITCODE -ne 0) { throw "build_figure failed (exit $LASTEXITCODE)" }
# Blender can exit 0 after a Python exception, so judge by the artifacts, not
# the exit code: v28 "built" with no legs.stl and still wrote a manifest.
foreach ($part in 'head','torso','legs','skirt','hair') {
    $p = Join-Path $out "$part.stl"
    if (-not (Test-Path $p)) { throw "build_figure produced no $part.stl - see log above" }
}

# props go into the same tag so a tag is a complete, printable set. The base's
# toe socket is cut from this build's own legs.stl, so it cannot drift.
Write-Host "props ..."
& $blender -b --python (Join-Path $tools 'make_props.py') -- `
    --out $out --legs (Join-Path $out 'legs.stl') 2>&1 |
    Select-String -Pattern '\[props\]|Error'
if ($LASTEXITCODE -ne 0) { throw "make_props failed (exit $LASTEXITCODE)" }

Write-Host "validating ..."
$report = & python (Join-Path $tools 'check_parts.py') $out 2>&1 | Out-String
Write-Host $report

Write-Host "rendering ..."
& $blender -b --python (Join-Path $tools 'render_parts.py') -- `
    --dir $out --out (Join-Path $repo "assets\print\renders_$Tag") 2>&1 |
    Select-String -Pattern 'RENDER ' | Out-Null
if (-not (Test-Path (Join-Path $repo "assets\print\renders_$Tag\full_front.png"))) {
    Write-Warning "render step produced no output"
}

$manifest = [ordered]@{
    parameters = $params
    built_utc  = (Get-Date).ToUniversalTime().ToString("yyyy-MM-ddTHH:mm:ssZ")
    report     = $report.Trim()
}
$manifest | ConvertTo-Json -Depth 4 | Set-Content (Join-Path $out 'manifest.json') -Encoding UTF8
Write-Host "manifest -> $(Join-Path $out 'manifest.json')"
