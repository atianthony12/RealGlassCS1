using System;
using System.Collections.Generic;
using System.IO;
using ICities;

namespace RealGlass.Water
{
    /// <summary>
    /// The city's painted shores (<see cref="ShorePaintMask"/>) and the steps back through them (Ctrl+Z,
    /// Ctrl+Y). Main thread only, but for the save's copy (the simulation thread), under <see cref="Sync"/>.
    /// </summary>
    public static class ShorePaint
    {
        public static readonly object Sync = new object();

        private const int MaxSteps = 50;

        private static ShorePaintMask _mask = new ShorePaintMask();
        private static readonly List<Dictionary<long, sbyte[]>> Undo = new List<Dictionary<long, sbyte[]>>();
        private static readonly List<Dictionary<long, sbyte[]>> Redo = new List<Dictionary<long, sbyte[]>>();

        /// <summary>The city's paint. Main thread.</summary>
        public static ShorePaintMask Mask
        {
            get { return _mask; }
        }

        /// <summary>Goes up when a whole new mask comes (a city loaded): the texture is made again from it.</summary>
        public static int Generation { get; private set; }

        public static bool CanUndo
        {
            get { return Undo.Count > 0; }
        }

        /// <summary>A city's paint in (its load), the steps back forgotten.</summary>
        public static void Load(ShorePaintMask mask)
        {
            lock (Sync)
                _mask = mask ?? new ShorePaintMask();
            Undo.Clear();
            Redo.Clear();
            Generation++;
        }

        /// <summary>A finished stroke's step (from ShorePaintMask.EndStep), to go back through.</summary>
        public static void AddStep(Dictionary<long, sbyte[]> step)
        {
            if (step == null)
                return;
            Undo.Add(step);
            if (Undo.Count > MaxSteps)
                Undo.RemoveAt(0);
            Redo.Clear();
        }

        public static bool StepBack()
        {
            return Move(Undo, Redo);
        }

        public static bool StepForward()
        {
            return Move(Redo, Undo);
        }

        private static bool Move(List<Dictionary<long, sbyte[]>> from, List<Dictionary<long, sbyte[]>> to)
        {
            if (from.Count == 0)
                return false;
            Dictionary<long, sbyte[]> step = from[from.Count - 1];
            from.RemoveAt(from.Count - 1);
            Dictionary<long, sbyte[]> inverse;
            lock (Sync)
                inverse = _mask.Restore(step);
            to.Add(inverse);
            return true;
        }

        /// <summary>Everything painted taken away, as one step back.</summary>
        public static void ClearAll()
        {
            if (!_mask.Any)
                return;
            Dictionary<long, sbyte[]> step;
            lock (Sync)
            {
                step = _mask.Snapshot();
                _mask.Clear();
            }
            AddStep(step);
            Log.Msg("water: the painted shores cleared (Ctrl+Z in the paint tool brings them back)");
        }

        /// <summary>The paint as the save keeps it: byte format (1), then the mask (ShorePaintMask.Write). Null when nothing is painted.</summary>
        public static byte[] Encode()
        {
            lock (Sync)
            {
                _mask.Compact();
                if (!_mask.Any)
                    return null;
                using (var stream = new MemoryStream())
                using (var writer = new BinaryWriter(stream))
                {
                    writer.Write((byte)1);
                    _mask.Write(writer);
                    writer.Flush();
                    return stream.ToArray();
                }
            }
        }

        /// <summary>As written by <see cref="Encode"/>; null (and why) for data this version cannot read.</summary>
        public static ShorePaintMask Decode(byte[] data, out string problem)
        {
            problem = null;
            if (data == null || data.Length == 0)
                return new ShorePaintMask();
            try
            {
                using (var reader = new BinaryReader(new MemoryStream(data)))
                {
                    int format = reader.ReadByte();
                    if (format != 1)
                    {
                        problem = "format " + format + " is newer than this version reads";
                        return null;
                    }
                    ShorePaintMask mask = ShorePaintMask.Read(reader);
                    if (reader.BaseStream.Position != data.Length)
                    {
                        problem = (data.Length - reader.BaseStream.Position) + " bytes left over";
                        return null;
                    }
                    return mask;
                }
            }
            catch (Exception e)
            {
                problem = e.GetType().Name + ": " + e.Message;
                return null;
            }
        }
    }

    /// <summary>
    /// Keeps the painted shores with the city: the game's own save data for mods (found by the game like
    /// the mod's other extensions), one key. ForestPainter's AreaSaveData arrangement: data this version
    /// cannot read (a newer version's) is KEPT and written back exactly as loaded, and nothing can be
    /// painted in that city, so going back a version loses nothing. A city never painted carries no key.
    /// </summary>
    public sealed class ShorePaintSaveData : SerializableDataExtensionBase
    {
        /// <summary>The key in the city's save. PERMANENT.</summary>
        public const string Key = "RealGlass.ShorePaint";

        private static volatile byte[] _kept;

        // The storage never gave its answer (LoadData threw), so there is nothing to write back and no telling
        // whether the city has paint: until a read succeeds, nothing is written or erased (Write).
        private static volatile bool _unread;

        /// <summary>This city's paint could not be read: it is kept as it was, and cannot be painted.</summary>
        public static bool Keeping
        {
            get { return _kept != null || _unread; }
        }

        // The kept data is in this version's own format (1) and still unreadable: damaged, not newer.
        private static volatile bool _damaged;

        /// <summary>
        /// This city's paint is kept because it is DAMAGED (this version's format, unreadable), not a newer
        /// version's: the paint tool offers to start afresh, else painting would stay locked in it for good.
        /// </summary>
        public static bool Damaged
        {
            get { return _kept != null && _damaged; }
        }

        /// <summary>The damaged paint dropped, on the player's yes: nothing painted, painting possible again.</summary>
        public static void StartAfresh()
        {
            int bytes = _kept != null ? _kept.Length : 0;
            _kept = null;
            _damaged = false;
            ShorePaint.Load(null);
            Log.Msg("water: the damaged painted shores (" + bytes + " bytes) dropped on the player's word; this city can be painted again");
        }

        /// <summary>
        /// This copy of the mod holds the open city's paint: it loaded the city (OnLoadData), or took
        /// the city over when it came in with it open (<see cref="OnCreated"/>). Without it the copy
        /// knows nothing of the city's paint, and a save erased the key ("nothing painted"): a Workshop
        /// update downloaded mid-city took a player's painted shores out of the next save (until
        /// 2.0.3). Volatile: set on the simulation thread (OnLoadData) or the main thread, read on the
        /// simulation thread (OnSaveData).
        /// </summary>
        private static volatile bool _loadedHere;

        // This copy's storage, for the hand-over at OnDisabled (Mod) and the take-over at OnCreated.
        private static ISerializableData _storage;

        /// <summary>The city unloaded (Loader): its saves are no longer ours to write.</summary>
        public static void Forget()
        {
            _loadedHere = false;
        }

        /// <summary>
        /// The game swaps the mod with the city open (Loader.OnCreated has the IL): this copy, going,
        /// leaves its paint in the city's storage -- what the next save would write, and what the new
        /// copy takes over -- so strokes made since the last save go across too. Main thread, from
        /// Mod.OnDisabled, before anything is taken down. Once left there the city is no longer this
        /// copy's: enabled again, it takes the paint over from the storage as a new copy does.
        /// </summary>
        public static void HandOver()
        {
            ISerializableData storage = _storage;
            if (!_loadedHere || storage == null || ModCopies.StoodDown || GameUpdate.Off)
                return;
            if (Write(storage, "handed over to the copy of the mod coming in"))
                _loadedHere = false;
        }

        public override void OnCreated(ISerializableData serializedData)
        {
            base.OnCreated(serializedData);
            _storage = serializedData;
            if (ModCopies.StoodDown || GameUpdate.Off || _loadedHere)
                return;

            // Came in with a city open: the storage holds the paint as the city loaded it, as it was
            // last saved, or as the copy before this one handed it over.
            bool assetEditor;
            if (Loader.OpenNow(out assetEditor) == null)
                return;
            _loadedHere = true;
            Read(serializedData, "taken over with the city open");
        }

        public override void OnLoadData()
        {
            base.OnLoadData();
            _kept = null;
            _damaged = false;

            // A second copy, off (ModCopies): the running copy loads and saves the paint; this one
            // touches nothing, or its saves could put back the paint as it was loaded.
            if (ModCopies.StoodDown)
                return;

            // First, whatever the reading does: this copy loaded the city.
            _loadedHere = true;

            // Off after a game update (GameUpdate): nothing read, and OnSaveData writes and erases
            // nothing -- the key stays in the save as it came. The game carries every key no
            // extension writes (IL, 2026-11-25): SimulationManager.Data.Deserialize clears
            // m_serializableDataStorage and refills it with every key of the save, Serialize writes
            // the whole dictionary after the extensions' OnSaveData, and SaveData / EraseData touch
            // one key each. So a city saved while the mod is off keeps its painted shores.
            if (GameUpdate.Off)
                return;

            Read(serializableDataManager, "loaded with the city");
        }

        private static void Read(ISerializableData storage, string how)
        {
            _kept = null;
            _damaged = false;
            _unread = true;
            byte[] data = null;
            try
            {
                data = storage.LoadData(Key);
                _unread = false;
                string problem;
                ShorePaintMask mask = ShorePaint.Decode(data, out problem);
                if (mask == null)
                {
                    ShorePaint.Load(null);
                    _kept = data;
                    _damaged = data != null && data.Length > 0 && data[0] == 1;
                    Log.Warn("water: this city's painted shores are kept exactly as they were loaded, at every save, and cannot be painted (" + problem + ")");
                    return;
                }

                ShorePaint.Load(mask);
                if (data != null)
                    Log.Msg("water: painted shores " + how + " (" + mask.TileCount + " tiles of 64 m, " + data.Length + " bytes)");
            }
            catch (Exception e)
            {
                ShorePaint.Load(null);
                if (data != null && data.Length > 0)
                    _kept = data;
                Log.Error("water: loading the painted shores threw; they are kept as they were", e);
            }
        }

        public override void OnSaveData()
        {
            base.OnSaveData();

            // Off after a game update, a second copy that stood down, or a copy that does not hold
            // this city's paint: before the "nothing painted, so erase the key" below, which would
            // take a player's painted shores out of the save. The key stays as the storage has it.
            if (GameUpdate.Off || ModCopies.StoodDown || !_loadedHere)
                return;

            Write(serializableDataManager, "saved with the city");
        }

        /// <summary>The paint into the storage. False when that threw: the storage is without this copy's last strokes.</summary>
        private static bool Write(ISerializableData storage, string how)
        {
            try
            {
                // Never read: an empty mask here is not "nothing painted", and erasing the key would take
                // the player's painted shores out of the save.
                if (_unread)
                {
                    Log.Warn("water: this city's painted shores were never read, so they are left in the save as they are (not " + how + ")");
                    return true;
                }

                byte[] kept = _kept;
                if (kept != null)
                {
                    storage.SaveData(Key, kept);
                    Log.Msg("water: painted shores " + how + ", exactly as they were loaded (" + kept.Length + " bytes)");
                    return true;
                }

                byte[] data = ShorePaint.Encode();
                if (data == null)
                {
                    foreach (string key in storage.EnumerateData())
                    {
                        if (key == Key)
                        {
                            storage.EraseData(Key);
                            break;
                        }
                    }
                    return true;
                }

                storage.SaveData(Key, data);
                Log.Msg("water: painted shores " + how + " (" + data.Length + " bytes)");
                return true;
            }
            catch (Exception e)
            {
                Log.Error("water: writing the painted shores threw (" + how + "); they go on as the storage had them", e);
                return false;
            }
        }
    }
}
