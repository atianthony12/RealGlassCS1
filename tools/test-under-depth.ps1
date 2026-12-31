# The depth the view from under the water hands to the passes after it (Water\WaterUnderDepth.cs,
# WaterUnder.shader's pass 3), on this machine's GPU (Unity 5.6, UnityProject\Assets\Editor\
# WaterUnderDepthTest.cs): the city's outlines there with it off, none with it on, in an image effect and
# in a buffer after the image effects, the half-in waterline, and a dynamic resolution's renders.
#
#   powershell -NoProfile -ExecutionPolicy Bypass -File tools\test-under-depth.ps1 [-Api glcore]
param(
    [ValidateSet('d3d11', 'glcore')][string]$Api = 'd3d11',
    [string]$Unity = 'C:\Program Files\Unity\Editor\Unity.exe'
)
$ErrorActionPreference = 'Stop'
$project = (Resolve-Path (Join-Path $PSScriptRoot '..\UnityProject')).Path
& (Join-Path $PSScriptRoot 'preview\sync-sim.ps1')
$output = Join-Path $project 'under-depth-test-output.txt'
if (Test-Path -LiteralPath $output) { Remove-Item -LiteralPath $output }
$arguments = @('-batchmode', '-quit', "-force-$Api", '-projectPath', ('"' + $project + '"'),
    '-executeMethod', 'WaterUnderDepthTest.Run', '-logFile', ('"' + (Join-Path $project 'under-depth-test.log') + '"'))
$process = Start-Process -FilePath $Unity -WindowStyle Hidden -Wait -PassThru -ArgumentList $arguments
$lines = @()
if (Test-Path -LiteralPath $output) {
    $lines = @(Get-Content -LiteralPath $output)
    Remove-Item -LiteralPath $output
}
$lines
if ($process.ExitCode -ne 0 -or $lines -notcontains 'UNDER DEPTH TEST OK') {
    throw 'Under-water depth GPU regression failed; see UnityProject/under-depth-test.log.'
}
