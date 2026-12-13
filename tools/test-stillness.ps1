# Offline checks of GlassPrePass.Stillness, run against the BUILT mod DLL, no game needed:
#
#   dotnet build RealGlass/RealGlass.csproj -p:Deploy=false
#   powershell -NoProfile -ExecutionPolicy Bypass -File tools\test-stillness.ps1
#
# Stillness says how still the camera stood between two renders (1 still, 0 moving); while it is 1 the
# reflection pass keeps its history whole at the same pixel. What is covered, at 4K (2160 lines, FOV 30,
# the camera a few km out, as in a city): the same camera, and one a float's last bit away, count as
# still; a turn of a twentieth of a pixel still, half a pixel moving, and in between in between (never
# outside 0..1, never rising with the move); a centimetre's move, a zoom of half a degree, another render
# size, a zero size and a NaN position count as moving.
#
# Not covered, because it needs the game: the camera's own values as the game sets them at onPreCull
# (the 5 s line says how many renders a stretch counted still).

param(
    [string]$Dll = (Join-Path $PSScriptRoot "..\RealGlass\bin\Debug\RealGlass.dll")
)

$managed = "C:\Program Files (x86)\Steam\steamapps\common\Cities_Skylines\Cities_Data\Managed"

Add-Type -TypeDefinition @"
using System;
using System.IO;
using System.Reflection;
using System.Threading;
public static class StillResolver
{
    public static string[] Dirs;
    [ThreadStatic] static bool busy;
    public static void Install() { AppDomain.CurrentDomain.AssemblyResolve += Resolve; }
    static Assembly Resolve(object sender, ResolveEventArgs e)
    {
        if (busy) return null;
        busy = true;
        try
        {
            string name = new AssemblyName(e.Name).Name;
            foreach (string dir in Dirs)
            {
                string path = Path.Combine(dir, name + ".dll");
                if (File.Exists(path)) return Assembly.Load(File.ReadAllBytes(path));
            }
            return null;
        }
        finally { busy = false; }
    }
}
"@
[StillResolver]::Dirs = @($managed, (Split-Path -Parent $Dll), (Join-Path $PSScriptRoot "..\libs"))
[StillResolver]::Install()

# Loaded from bytes: Windows' application control can block a freshly built DLL loaded by path.
$unity = [System.Reflection.Assembly]::LoadFrom("$managed\UnityEngine.dll")
$asm = [System.Reflection.Assembly]::Load([System.IO.File]::ReadAllBytes($Dll))
$prePass = $asm.GetType('RealGlass.Glass.GlassPrePass', $true)
$v3 = $unity.GetType('UnityEngine.Vector3', $true)
$method = $prePass.GetMethod('Stillness')
$failed = 0

function V([double]$x, [double]$y, [double]$z) {
    return [Activator]::CreateInstance($v3, [object[]]@([float]$x, [float]$y, [float]$z))
}

function Check([string]$name, [bool]$ok, $value) {
    if ($ok) { Write-Host "ok    $name  ->  $value" }
    else { Write-Host "FAIL  $name  ->  $value"; $script:failed++ }
}

$H = 2160; $W = 3840; $fov = 30.0
$pos = V 1834.25 412.5 -2711.75
$fwd = V 0 -0.2588190 0.9659258
$up = V 0 0.9659258 0.2588190
# Pixels a radian at the screen's centre (as Stillness reckons them).
$perRadian = $H * 0.5 / [math]::Tan($fov * 0.5 * [math]::PI / 180.0)

function Turned([double]$pixels) {
    # The forward vector turned sideways (about the up axis) by this many pixels.
    $a = $pixels / $perRadian
    $c = [math]::Cos($a); $s = [math]::Sin($a)
    return V $s (-0.2588190 * $c) (0.9659258 * $c)
}

function Still($p0, $f0, $u0, [double]$fov0, [int]$w0, [int]$h0, $p1, $f1, $u1, [double]$fov1, [int]$w1, [int]$h1) {
    return [float]$method.Invoke($null, [object[]]@($p0, $f0, $u0, [float]$fov0, $w0, $h0, $p1, $f1, $u1, [float]$fov1, $w1, $h1))
}

$s = Still $pos $fwd $up $fov $W $H $pos $fwd $up $fov $W $H
Check "the same camera is still" ($s -eq 1.0) $s

$posBit = V 1834.2501 412.5 -2711.7502
$s = Still $pos $fwd $up $fov $W $H $posBit $fwd $up $fov $W $H
Check "a float's last bit away is still" ($s -eq 1.0) $s

$s = Still $pos $fwd $up $fov $W $H $pos (Turned 0.02) $up $fov $W $H
Check "a turn of 0.02 px is still" ($s -eq 1.0) $s

$last = 1.0; $monotone = $true; $inRange = $true; $steps = @()
foreach ($px in 0.05, 0.1, 0.2, 0.3, 0.4, 0.5, 0.75, 1.0, 5.0) {
    $v = Still $pos $fwd $up $fov $W $H $pos (Turned $px) $up $fov $W $H
    if ($v -gt $last + 1e-6) { $monotone = $false }
    if ($v -lt 0.0 -or $v -gt 1.0) { $inRange = $false }
    $last = $v
    $steps += ("{0} px {1:F3}" -f $px, $v)
}
Check "stillness falls with the turn, within 0..1" ($monotone -and $inRange) ($steps -join ", ")

$s = Still $pos $fwd $up $fov $W $H $pos (Turned 0.25) $up $fov $W $H
Check "a turn of 0.25 px is in between" ($s -gt 0.0 -and $s -lt 1.0) $s

$s = Still $pos $fwd $up $fov $W $H $pos (Turned 0.6) $up $fov $W $H
Check "a turn of 0.6 px is moving" ($s -eq 0.0) $s

$posCm = V 1834.26 412.5 -2711.75
$s = Still $pos $fwd $up $fov $W $H $posCm $fwd $up $fov $W $H
Check "a move of a centimetre is moving" ($s -eq 0.0) $s

$s = Still $pos $fwd $up $fov $W $H $pos $fwd $up ($fov + 0.5) $W $H
Check "a zoom of half a degree is moving" ($s -eq 0.0) $s

$s = Still $pos $fwd $up $fov $W $H $pos $fwd $up $fov 2880 1620
Check "another render size is moving" ($s -eq 0.0) $s

$s = Still $pos $fwd $up $fov 0 0 $pos $fwd $up $fov 0 0
Check "a zero size is moving" ($s -eq 0.0) $s

$posNaN = V ([double]::NaN) 412.5 -2711.75
$s = Still $pos $fwd $up $fov $W $H $posNaN $fwd $up $fov $W $H
Check "a NaN position is moving" ($s -eq 0.0) $s

if ($failed -gt 0) { Write-Host ""; Write-Host "$failed FAILED"; exit 1 }
Write-Host ""
Write-Host "all passed"
