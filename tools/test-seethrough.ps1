# Offline checks of the glass on a building's see-through parts (SeeThroughGlass, AssetTextures.Read),
# run against the BUILT mod DLL, no game needed:
#
#   dotnet build RealGlass/RealGlass.csproj -p:Deploy=false
#   powershell -NoProfile -ExecutionPolicy Bypass -File tools\test-seethrough.ps1
#
# Covered: which parts are panes (the share of a mesh that is level), the building's state on its glass
# (burned, collapsed), and a building's own strength and reflectivity read from its texel and slot, else
# the global ones. Not covered: the draw itself (tools\preview\gpu-render.ps1, Prop.Building=1).

param(
    [string]$Dll = (Join-Path $PSScriptRoot "..\RealGlass\bin\Debug\RealGlass.dll")
)

$managed = "C:\Program Files (x86)\Steam\steamapps\common\Cities_Skylines\Cities_Data\Managed"
$unity = [System.Reflection.Assembly]::LoadFrom("$managed\UnityEngine.dll")
# Loaded from bytes: Windows' application control can block a freshly built DLL loaded by path.
$asm = [System.Reflection.Assembly]::Load([System.IO.File]::ReadAllBytes($Dll))
$glass = $asm.GetType('RealGlass.Glass.SeeThroughGlass', $true)
$textures = $asm.GetType('RealGlass.Glass.AssetTextures', $true)
$script:failed = 0

function Check([string]$name, $got, $want) {
    if ([math]::Abs([double]$got - [double]$want) -lt 0.0005) { Write-Host "ok    $name  ->  $got" }
    else { Write-Host "FAIL  $name  ->  $got, not $want"; $script:failed++ }
}

# LevelPart is Unity's Vector3[] and int[]: quads given as four corners each.
function Level([double[][]]$corners) {
    $v = New-Object 'UnityEngine.Vector3[]' $corners.Count
    for ($i = 0; $i -lt $corners.Count; $i++) { $v[$i] = New-Object UnityEngine.Vector3 ([float]$corners[$i][0]), ([float]$corners[$i][1]), ([float]$corners[$i][2]) }
    $t = New-Object 'System.Collections.Generic.List[int]'
    for ($q = 0; $q -lt $corners.Count; $q += 4) { $t.AddRange([int[]]@($q, ($q + 1), ($q + 2), $q, ($q + 2), ($q + 3))) }
    return [RealGlass.Glass.SeeThroughGlass]::LevelPart($v, $t.ToArray())
}
$floor = @(@(0, 0, 0), @(0, 0, 2), @(2, 0, 2), @(2, 0, 0))
$wall = @(@(0, 0, 0), @(0, 2, 0), @(2, 2, 0), @(2, 0, 0))
$sloped = @(@(0, 0, 0), @(0, 1, 1), @(1, 1, 1), @(1, 0, 0))
$dot = @(@(1, 1, 1), @(1, 1, 1), @(1, 1, 1), @(1, 1, 1))
Check "a level sheet is all level" (Level $floor) 1
Check "a wall is not" (Level $wall) 0
Check "a 45 degree roof is not" (Level $sloped) 0
Check "a floor and a wall of one size: half" (Level ($floor + $wall)) 0.5
Check "a mesh without area" (Level $dot) 0
Check "no mesh" ([RealGlass.Glass.SeeThroughGlass]::LevelPart($null, $null)) 0

function Fade([double]$x, [double]$y) { return [RealGlass.Glass.SeeThroughGlass]::StateFade((New-Object UnityEngine.Vector4 ([float]$x), ([float]$y), 0, 0)) }
Check "a sound building: all of it" (Fade 0 1000) 1
Check "a third burned: half" (Fade (1 / 3) 1000) 0.5
Check "burned down: none" (Fade 1 1000) 0
Check "collapsed: none" (Fade 0 -1) 0

# A 512 x 256 map and its table, set in place of Create's (which needs the engine's textures).
$t = [Activator]::CreateInstance($textures)
$flags = [System.Reflection.BindingFlags]'Instance,NonPublic'
$map = New-Object 'UnityEngine.Color32[]' (512 * 256); $table = New-Object 'UnityEngine.Color32[]' (256 * 7)
$all = New-Object UnityEngine.Color32 255, 255, 255, 255
for ($i = 0; $i -lt $map.Length; $i++) { $map[$i] = $all }
$map[1000] = New-Object UnityEngine.Color32 0, 255, 255, 255      # strength 0
$map[1001] = New-Object UnityEngine.Color32 127, 255, 7, 255      # half strength, glass slot 7
$map[49151] = New-Object UnityEngine.Color32 254, 255, 7, 255     # the last building
$table[256 + 7] = New-Object UnityEngine.Color32 102, 0, 0, 0     # slot 7: 40% reflectivity
$textures.GetField('_mapPixels', $flags).SetValue($t, $map); $textures.GetField('_tablePixels', $flags).SetValue($t, $table)
$textures.GetField('_width', $flags).SetValue($t, 512); $textures.GetField('_height', $flags).SetValue($t, 256)

# The game's colour index of a building: RenderManager.GetColorLocation (IL).
function Read([int]$id, [string]$name, $strength, $reflectivity) {
    $index = New-Object UnityEngine.Vector4 ([float]((($id % 512) + 0.5) / 512)), ([float](([math]::Floor($id / 512) + 0.5) / 256)), 1, 0
    $a = @($index, [float]0.9, [float]0.2)
    $textures.GetMethod('Read').Invoke($t, $a) | Out-Null
    Check "$name`: strength" $a[1] $strength
    Check "$name`: reflectivity" $a[2] $reflectivity
}
Read 999 "a building on the global glass" 0.9 0.2
Read 1000 "a building at strength 0" 0 0.2
Read 1001 "a building with its own glass" 0.5 0.4
Read 49151 "the last building" 1 0.4

if ($script:failed -gt 0) { Write-Host "$($script:failed) FAILED"; exit 1 }
Write-Host "all passed"
