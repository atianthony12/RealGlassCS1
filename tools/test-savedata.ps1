# Offline checks of what the mod writes into a city's save (RealGlass.ShorePaint, RealGlass.Dirt),
# run against the BUILT mod DLL with a made-up storage, no game needed:
#
#   dotnet build RealGlass/RealGlass.csproj -p:Deploy=false
#   powershell -NoProfile -ExecutionPolicy Bypass -File tools\test-savedata.ps1
#
# The rule: what the mod could not read it never erases or writes over. Covered: a storage that throws as
# it is read (the key left alone at the save and at the hand-over, painting locked), the next good read
# (written again), data of a newer version (written back byte for byte), a city with no paint, paint the
# player cleared (its key erased), and the hand-over when the mod is swapped with a city open (written
# once, then the city is no longer this copy's; still its own when the storage refused).
#
# Not covered, because it needs the game: the game calling these, and the real storage.

param(
    [string]$Dll = (Join-Path $PSScriptRoot "..\RealGlass\bin\Debug\RealGlass.dll")
)

$ErrorActionPreference = "Stop"
$managed = "C:\Program Files (x86)\Steam\steamapps\common\Cities_Skylines\Cities_Data\Managed"

Add-Type -TypeDefinition @"
using System;
using System.IO;
using System.Reflection;
public static class SaveTestResolver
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
[SaveTestResolver]::Dirs = @($managed, (Split-Path -Parent $Dll), (Join-Path $PSScriptRoot "..\libs"))
[SaveTestResolver]::Install()

foreach ($n in "UnityEngine", "ColossalManaged", "ICities") { [void][System.Reflection.Assembly]::LoadFrom("$managed\$n.dll") }
Add-Type -ReferencedAssemblies "$managed\ICities.dll" -TypeDefinition @"
using System.Collections.Generic;
public class SaveTestStore : ICities.ISerializableData
{
    public Dictionary<string, byte[]> Data = new Dictionary<string, byte[]>();
    public bool ReadThrows, WriteThrows;
    public int Writes, Erases;
    public ICities.IManagers managers { get { return null; } }
    public string[] EnumerateData() { var keys = new List<string>(Data.Keys); return keys.ToArray(); }
    public byte[] LoadData(string id)
    {
        if (ReadThrows) throw new System.IO.IOException("made-up read failure");
        byte[] d; return Data.TryGetValue(id, out d) ? d : null;
    }
    public void SaveData(string id, byte[] data)
    {
        if (WriteThrows) throw new System.IO.IOException("made-up write failure");
        Writes++; Data[id] = data;
    }
    public void EraseData(string id) { Erases++; Data.Remove(id); }
    public bool SaveGame(string saveName) { return false; }
    public bool LoadGame(string saveName) { return false; }
}
"@

# Loaded from bytes: Windows' application control can block a freshly built DLL loaded by path.
$asm = [System.Reflection.Assembly]::Load([System.IO.File]::ReadAllBytes($Dll))
$paintData = $asm.GetType('RealGlass.Water.ShorePaintSaveData', $true)
$paint = $asm.GetType('RealGlass.Water.ShorePaint', $true)
$maskType = $asm.GetType('RealGlass.Water.ShorePaintMask', $true)
$dirtData = $asm.GetType('RealGlass.Glass.DirtSaveData', $true)
$dirt = $asm.GetType('RealGlass.Glass.DirtWeather', $true)
$static = [System.Reflection.BindingFlags]"Static, NonPublic, Public"
$paintKey = "RealGlass.ShorePaint"
$dirtKey = "RealGlass.Dirt"
$failed = 0

function Check([string]$name, [bool]$ok, $value) {
    if ($ok) { Write-Host "ok    $name  ->  $value" }
    else { Write-Host "FAIL  $name  ->  $value"; $script:failed++ }
}
# Unity's log is an engine call, which throws outside it -- and would send a good read into its catch.
[UnityEngine.Debug]::logger.logEnabled = $false
function Run([scriptblock]$call) { & $call | Out-Null }
function Held($type) { return [bool]$type.GetField('_loadedHere', $static).GetValue($null) }
function Same([byte[]]$a, [byte[]]$b) { return ($a -ne $null) -and ($b -ne $null) -and ([BitConverter]::ToString($a) -eq [BitConverter]::ToString($b)) }
function Told($store) { return "writes $($store.Writes), erases $($store.Erases), key there: $($store.Data.ContainsKey($paintKey))" }

# One dab of the brush on the city's paint, as the tool makes it.
function Dab([single]$x) {
    $mask = $paint.GetProperty('Mask', $static).GetValue($null, $null)
    [void]$mask.Stamp($x, [single]0, [single]40, [single]0.5, [single]1, 1)
}
# A city loaded from this storage by an extension of the mod's.
function LoadCity($type, $store) {
    [void]$type.GetMethod('Forget', $static).Invoke($null, $null)
    $ext = [Activator]::CreateInstance($type)
    Run { $ext.OnCreated($store) }
    Run { $ext.OnLoadData() }
    return $ext
}
function HandOver($type) { Run { $type.GetMethod('HandOver', $static).Invoke($null, $null) } }
function Keeping { return [bool]$paintData.GetProperty('Keeping', $static).GetValue($null, $null) }

# A painted city's bytes, from the mod's own writer.
$paint.GetMethod('Load', $static).Invoke($null, @($null))
Dab 0
$painted = [byte[]]$paint.GetMethod('Encode', $static).Invoke($null, $null)
Check "a painted city has bytes to save" ($painted.Length -gt 5) "$($painted.Length) bytes"

# 1. The storage throws as it is read.
$store = New-Object SaveTestStore
$store.Data[$paintKey] = $painted
$store.ReadThrows = $true
$ext = LoadCity $paintData $store
Check "a read that throws locks painting" (Keeping) "keeping: $(Keeping)"
Run { $ext.OnSaveData() }
Check "the save after it leaves the key alone" ($store.Writes -eq 0 -and $store.Erases -eq 0 -and (Same $store.Data[$paintKey] $painted)) (Told $store)
Run { $ext.OnSaveData() }
HandOver $paintData
Check "a second save and the hand-over too" ($store.Writes -eq 0 -and $store.Erases -eq 0 -and (Same $store.Data[$paintKey] $painted)) (Told $store)

# 2. The same storage read well: as any city.
$store.ReadThrows = $false
$ext = LoadCity $paintData $store
Check "the next good read unlocks painting" (-not (Keeping)) "keeping: $(Keeping)"
Dab 500
Run { $ext.OnSaveData() }
Check "and its strokes are saved" ($store.Writes -eq 1 -and $store.Data[$paintKey].Length -gt $painted.Length) (Told $store)

# 3. Cleared by the player: the key goes.
$paint.GetProperty('Mask', $static).GetValue($null, $null).Clear()
Run { $ext.OnSaveData() }
Check "paint the player cleared is erased from the save" ($store.Erases -eq 1 -and -not $store.Data.ContainsKey($paintKey)) (Told $store)

# 4. A newer version's data, and a city never painted.
$store = New-Object SaveTestStore
$newer = [byte[]]@(99, 1, 2, 3)
$store.Data[$paintKey] = $newer
$ext = LoadCity $paintData $store
Run { $ext.OnSaveData() }
Check "a newer version's data goes back byte for byte" ((Keeping) -and $store.Erases -eq 0 -and (Same $store.Data[$paintKey] $newer)) (Told $store)
$store = New-Object SaveTestStore
$ext = LoadCity $paintData $store
Run { $ext.OnSaveData() }
Check "a city never painted gets no key" (-not (Keeping) -and $store.Writes -eq 0 -and $store.Erases -eq 0) (Told $store)

# 5. Handed over with strokes since the last save.
$store = New-Object SaveTestStore
$store.Data[$paintKey] = $painted
$ext = LoadCity $paintData $store
Dab 500
$store.WriteThrows = $true
HandOver $paintData
Check "a hand-over the storage refused: still this copy's city" (Held $paintData) "held: $(Held $paintData)"
$store.WriteThrows = $false
HandOver $paintData
$over = $store.Data[$paintKey]
Check "a hand-over leaves the new strokes in the storage" ($store.Writes -eq 1 -and $over.Length -gt $painted.Length) (Told $store)
Check "and the city is no longer this copy's" (-not (Held $paintData)) "held: $(Held $paintData)"
Dab 1000
Run { $ext.OnSaveData() }
HandOver $paintData
Check "nothing of this copy's is written after it" ($store.Writes -eq 1 -and (Same $store.Data[$paintKey] $over)) (Told $store)

# 6. The dirt, handed over the same way.
$store = New-Object SaveTestStore
$store.Data[$dirtKey] = [byte[]](@(1) + [BitConverter]::GetBytes([single]0.25))
$ext = LoadCity $dirtData $store
$level = $dirt.GetProperty('Level', $static).GetValue($null, $null)
Check "the dirt is read" ($level -eq [single]0.25) $level
HandOver $dirtData
Check "the dirt is handed over once, then no longer this copy's" ($store.Writes -eq 1 -and -not (Held $dirtData)) "writes $($store.Writes), held: $(Held $dirtData)"
Run { $ext.OnSaveData() }
Check "no save of this copy's after it" ($store.Writes -eq 1) "writes $($store.Writes)"

Write-Host ""
if ($failed -gt 0) { Write-Host "$failed FAILED"; exit 1 }
Write-Host "all passed"
