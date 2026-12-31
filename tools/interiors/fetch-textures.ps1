# Downloads the scanned materials of textures.txt (Poly Haven, CC0) that are not cached yet: each
# one's 2k color, normal (OpenGL) and roughness as JPG, into
# %LOCALAPPDATA%\RealGlass-build\textures\<slug>\ -- outside the repo, as fetch-models.ps1 does.
#
#   powershell -NoProfile -ExecutionPolicy Bypass -File tools\interiors\fetch-textures.ps1

$ErrorActionPreference = "Stop"
$ProgressPreference = "SilentlyContinue"
$root = Join-Path $env:LOCALAPPDATA "RealGlass-build\textures"
New-Item -ItemType Directory -Force $root | Out-Null
$agent = "asset-fetch"

$slugs = Get-Content (Join-Path $PSScriptRoot "textures.txt") | ForEach-Object { ($_ -split "#")[0].Trim() } | Where-Object { $_ }
foreach ($s in $slugs) {
    $dir = Join-Path $root $s
    $info = $null
    foreach ($map in @(@("diff", "Diffuse"), @("nor", "nor_gl"), @("rough", "Rough"))) {
        $to = Join-Path $dir "$($map[0]).jpg"
        if (Test-Path $to) { continue }
        if ($null -eq $info) {
            Write-Host "downloading $s"
            $info = Invoke-RestMethod -UserAgent $agent -Uri "https://api.polyhaven.com/files/$s"
            New-Item -ItemType Directory -Force $dir | Out-Null
        }
        $file = $info.($map[1]).'2k'.jpg
        if ($null -eq $file) { Write-Host "MISSING $s $($map[1])"; continue }
        Invoke-WebRequest -UseBasicParsing -UserAgent $agent -Uri $file.url -OutFile "$to.part"
        Move-Item "$to.part" $to
    }
}
Write-Host "textures: $($slugs.Count) in $root"
