using System;
using System.Diagnostics;
using System.Text;
using UnityEngine;

namespace RealGlass
{
    /// <summary>
    /// Long frames in the log, with what was going on in them: a frame of <see cref="SpikeMs"/> or more
    /// gets one line saying whether a garbage collection ran in it (Unity 5.6's Mono collector stops the
    /// whole game and walks the whole heap: the usual cause of a second's freeze in a modded city),
    /// whether the game was saving, whether its window was out of focus, how long the glass's and the
    /// water's per-frame work took in it, and of that each part's. The 5 s lines give averages only, so
    /// a single slow frame never showed (2026-12-01: the question whether the mod causes a random 1 s
    /// stutter).
    /// </summary>
    /// <remarks>
    /// - A frame here: from one <see cref="ModController"/> Update to the next (the rendering between
    ///   them included). The parts add their time as they run (<see cref="Start"/> / <see cref="End"/>);
    ///   each Update reads and clears them, so a spike's line names exactly the work done inside it.
    /// - A collection is set off by whichever allocation finds the heap full, in anyone's code: its whole
    ///   length then counts in that part's time. A part a collection ran inside is marked so ("a
    ///   collection inside"), as the author's first log showed it was needed (2026-12-01: water 496 ms,
    ///   LOD glass 464 ms, each with a collection, against 1..4 ms in the frames around).
    /// - Nothing is allocated unless a frame is long. At most a line every <see cref="LineEvery"/> s (the
    ///   rest counted into the next) and <see cref="MaxLines"/> a city, so a slow machine's log stays
    ///   readable; the counts come at the unload.
    /// </remarks>
    internal static class FrameSpikes
    {
        /// <summary>The mod's main-thread work that is timed.</summary>
        internal enum Work
        {
            // The two controllers' whole per-frame work (their LateUpdate): everything of ours outside
            // the game's drawing (our draws inside it, and the GPU's time, are not here).
            Glass,
            Water,
            // Parts of those, named apart.
            LodGlass,
            Sky,
            CityHeights,
            FacadeCards,
            Assets,
            RoomFits,
            Screen,
            Procedural,
            VehiclesProps,
            DetailLine,
            ShoreMap,
            Count,
        }

        private const int Parts = (int)Work.LodGlass;

        private static readonly string[] Names =
        {
            "glass", "water", "LOD glass", "live sky", "city heights", "facade cards", "assets' own glass", "room fits",
            "screen copy", "Procedural Objects", "vehicles and props", "the 5 s log line", "shore map upload",
        };

        /// <summary>A part's start: the time, and the collections so far.</summary>
        internal struct Mark
        {
            public long Ticks;
            public int Collections;
        }

        private const float SpikeMs = 250f;
        private const float LineEvery = 1f;
        private const int MaxLines = 100;

        private static readonly double[] Ms = new double[(int)Work.Count];
        private static readonly bool[] Collected = new bool[(int)Work.Count];
        private static float _last = -1f;
        private static int _collections;
        private static float _begun;
        private static float _lineAt;
        private static int _lines;
        private static int _spikes;
        private static int _held;
        private static float _heldWorst;
        private static float _worst;
        private static bool _wasSaving;
        private static bool _wasUnfocused;

        /// <summary>A part begins (main thread only).</summary>
        public static Mark Start()
        {
            return new Mark { Ticks = Stopwatch.GetTimestamp(), Collections = GC.CollectionCount(0) };
        }

        /// <summary>A part ends: its time into the frame running now, and whether a collection ran inside it.</summary>
        public static void End(Work work, Mark start)
        {
            Ms[(int)work] += (Stopwatch.GetTimestamp() - start.Ticks) * 1000.0 / Stopwatch.Frequency;
            if (GC.CollectionCount(0) != start.Collections)
                Collected[(int)work] = true;
        }

        /// <summary>A city loaded: counting starts afresh.</summary>
        public static void Begin()
        {
            _last = -1f;
            _begun = Time.realtimeSinceStartup;
            _lineAt = float.NegativeInfinity;
            _lines = 0;
            _spikes = 0;
            _held = 0;
            _heldWorst = 0f;
            _worst = 0f;
            _wasSaving = false;
            _wasUnfocused = false;
            Clear();
        }

        /// <summary>Once a frame, first thing in <see cref="ModController"/>'s Update.</summary>
        public static void Frame()
        {
            float now = Time.realtimeSinceStartup;
            int collections = GC.CollectionCount(0);
            // Read at both ends of the frame: a save that ended, or a return to the window, inside it counts.
            bool saving = GameSaving(), unfocused = !Application.isFocused;
            if (_last >= 0f)
            {
                float ms = (now - _last) * 1000f;
                if (ms >= SpikeMs)
                    Spike(ms, now, collections - _collections, saving || _wasSaving, unfocused || _wasUnfocused);
            }
            _last = now;
            _collections = collections;
            _wasSaving = saving;
            _wasUnfocused = unfocused;
            Clear();
        }

        /// <summary>The city unloads: the spikes counted and not written, and the session's total.</summary>
        public static void End()
        {
            if (_spikes == 0)
                return;
            Log.Msg("frame spikes: " + _spikes + " frames of " + SpikeMs.ToString("F0") + " ms or more in this city (the longest " +
                    _worst.ToString("F0") + " ms); " + _lines + " written" + (_held > 0 ? ", " + _held + " since the last line not" : ""));
            _spikes = 0;
        }

        private static void Spike(float ms, float now, int collections, bool saving, bool unfocused)
        {
            _spikes++;
            if (ms > _worst)
                _worst = ms;
            if (_lines >= MaxLines || now - _lineAt < LineEvery)
            {
                _held++;
                if (ms > _heldWorst)
                    _heldWorst = ms;
                return;
            }

            var line = new StringBuilder(256);
            line.Append("frame spike: ").Append(ms.ToString("F0")).Append(" ms, ")
                .Append((now - _begun).ToString("F0")).Append(" s into the city");
            if (collections > 0)
            {
                line.Append("; a garbage collection ran in it (").Append(collections > 1 ? collections + " of them, " : "")
                    .Append("heap ").Append((GC.GetTotalMemory(false) / (1024.0 * 1024.0 * 1024.0)).ToString("F2")).Append(" GB)");
            }
            else
            {
                line.Append("; no garbage collection in it");
            }
            if (saving)
                line.Append("; the game was saving");
            if (unfocused)
                line.Append("; the game's window was out of focus");

            // The main thread's time only: an upload Apply hands to the render thread lands in the
            // frame's length, not in these figures.
            line.Append("; Real Glass's per-frame work in it (outside the drawing): ");
            Part(line, Work.Glass, ", ");
            Part(line, Work.Water, "");
            bool any = false;
            for (int i = Parts; i < Ms.Length; i++)
            {
                if (Ms[i] < 1.0 && !Collected[i])
                    continue;
                line.Append(any ? ", " : "; of that: ");
                Part(line, (Work)i, "");
                any = true;
            }
            if (_held > 0)
            {
                line.Append(" (").Append(_held).Append(" more over ").Append(SpikeMs.ToString("F0"))
                    .Append(" ms since the last line, the longest ").Append(_heldWorst.ToString("F0")).Append(" ms)");
            }

            _lines++;
            _lineAt = now;
            _held = 0;
            _heldWorst = 0f;
            Log.Msg(line.ToString());
            if (_lines == MaxLines)
                Log.Msg("frame spikes: " + MaxLines + " lines in this city; the rest are counted, their total comes when the city closes");
        }

        private static void Part(StringBuilder line, Work work, string after)
        {
            int i = (int)work;
            line.Append(Names[i]).Append(' ').Append(Ms[i].ToString("F0")).Append(" ms");
            if (Collected[i])
                line.Append(" (a collection inside)");
            line.Append(after);
        }

        // The game's own flag (SavePanel.isSaving, public static, checked by reflection 2026-12-01: set
        // for the save, the quick save and the autosave). Its own method: if a game update removed it,
        // only this call would fail.
        private static bool GameSaving()
        {
            try
            {
                return SavePanelSaving();
            }
            catch (Exception)
            {
                return false;
            }
        }

        private static bool SavePanelSaving()
        {
            return SavePanel.isSaving;
        }

        private static void Clear()
        {
            for (int i = 0; i < Ms.Length; i++)
            {
                Ms[i] = 0.0;
                Collected[i] = false;
            }
        }
    }
}
