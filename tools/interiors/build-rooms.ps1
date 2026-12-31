# Makes the rooms behind the glass (Glass/RoomAtlas.cs, Interiors.cginc): RealGlass\Resources\
# rooms-night.bytes and rooms-day.bytes, from the rooms listed in rooms.txt. Run it after editing
# rooms.txt or a script here, then rebuild the mod (the DLL embeds both files).
#
#   powershell -NoProfile -ExecutionPolicy Bypass -File tools\interiors\build-rooms.ps1
#   ... -Survey      every downloaded panorama x 6 directions, to choose rooms by eye (no bake)
#
# 1. Downloads each panorama rooms.txt names that is not cached yet: Poly Haven's 2k HDR (CC0,
#    https://polyhaven.com/license), into %LOCALAPPDATA%\RealGlass-build\hdri -- outside the repo; and,
#    for the rooms of our own, the models and scanned materials (fetch-models.ps1, fetch-textures.ps1).
# 2. Blender (headless, factory settings; its own Python with numpy) runs make-rooms.py: each room of
#    our own that is not rendered yet, in three parts (its shell, two layers of furniture), by day and
#    by night, on the graphics card (~7 s a room). After editing roomkit.py or make-rooms.py: -Rerender.
# 3. bake-rooms.py grades and packs them and the photographed rooms, and writes the BC1 itself.

param(
    [string]$Blender = "C:\Program Files\Blender Foundation\Blender 5.2\blender.exe",
    [switch]$Rerender,
    [switch]$Survey
)

$ErrorActionPreference = "Stop"
$root = Resolve-Path (Join-Path $PSScriptRoot "..\..")
$cache = Join-Path $env:LOCALAPPDATA "RealGlass-build"
$hdri = Join-Path $cache "hdri"
$look = Join-Path $cache "look\rooms"
$list = Join-Path $PSScriptRoot "rooms.txt"
$script = Join-Path $PSScriptRoot "render-rooms.py"
$resources = Join-Path $root "RealGlass\Resources"
New-Item -ItemType Directory -Force $hdri, $look | Out-Null
if (-not (Test-Path $Blender)) { throw "Blender not found at $Blender" }

if ($Survey) {
    $out = Join-Path $cache "survey"
    & $Blender -b --factory-startup -P $script -- survey $hdri $out | Where-Object { $_ -match "SURVEY|FAILED" }
    if ($LASTEXITCODE -ne 0) { throw "the survey failed" }
    Write-Host "Views in $out"
    return
}

# 1. The panoramas.
$slugs = Get-Content $list | ForEach-Object { ($_ -split "#")[0].Trim() } | Where-Object { $_ } |
    ForEach-Object { ($_ -split "\s+")[0] } | Where-Object { -not $_.StartsWith("@") } | Sort-Object -Unique
foreach ($s in $slugs) {
    $f = Join-Path $hdri "$s.hdr"
    if (Test-Path $f) { continue }
    Write-Host "downloading $s"
    Invoke-WebRequest -UseBasicParsing -Uri "https://dl.polyhaven.org/file/ph-assets/HDRIs/hdr/2k/${s}_2k.hdr" -OutFile $f
}

# 2. The rooms of our own ("@name" lines): any not rendered yet.
$own = Get-Content $list | ForEach-Object { ($_ -split "#")[0].Trim() } | Where-Object { $_ -like "@*" } |
    ForEach-Object { ($_ -split "\s+")[0].Substring(1) } | Sort-Object -Unique
$rendered = Join-Path $cache "rooms3"
$missing = @($own | Where-Object { $Rerender -or -not (Test-Path (Join-Path $rendered "$($_).json")) })
if ($missing.Count -gt 0) {
    & (Join-Path $PSScriptRoot "fetch-models.ps1")
    & (Join-Path $PSScriptRoot "fetch-textures.ps1")
    Write-Host "rendering $($missing.Count) rooms of our own"
    & $Blender -b --factory-startup -P (Join-Path $PSScriptRoot "make-rooms.py") -- render $rendered @missing |
        Where-Object { $_ -match "RENDERED|FAILED" }
    if ($LASTEXITCODE -ne 0) { throw "make-rooms.py failed" }
}

# 3. The atlases.
& $Blender -b --factory-startup -P (Join-Path $PSScriptRoot "bake-rooms.py") -- $hdri $rendered $list $look $resources |
    Where-Object { $_ -match "^ROOM|^BAKE|FAILED|Error" }
if ($LASTEXITCODE -ne 0) { throw "bake-rooms.py failed" }
foreach ($f in "rooms-night.bytes", "rooms-day.bytes") {
    $i = Get-Item (Join-Path $resources $f)
    Write-Host ("OK: {0} ({1:N0} bytes)" -f $i.FullName, $i.Length) -ForegroundColor Green
}
Write-Host "Now rebuild the mod to embed them."
