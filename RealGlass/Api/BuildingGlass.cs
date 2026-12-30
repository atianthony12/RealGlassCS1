using System;
using System.Collections.Generic;
using RealGlass.Glass;
using UnityEngine;

namespace RealGlass.Api
{
    /// <summary>
    /// For other mods (2.0.3): Real Glass's BUILDING glass -- the glass its buildings have, drawn by the same
    /// shader and pass (Glass.shader through GlassDraw.DrawProcedural, as Procedural Objects' buildings) --
    /// over a mesh another mod draws itself with a copy of a game building material. Where Reflective is the
    /// props' finish (a reflection over a surface), this is the glass: its mask read from the material's
    /// specular map, its sky and city reflections, its tint and clarity, the dark inside or the rooms behind
    /// it. Nothing here runs unless another mod calls it.
    /// </summary>
    /// <remarks>
    /// FOR OTHER MODS (called by REFLECTION; these names, signatures and meanings stay, <see cref="ApiVersion"/>
    /// says what is here; main thread only):
    /// - <see cref="Available"/>: Real Glass would draw building glass this frame.
    /// - <see cref="Draw"/>(mesh, matrix, material, state, ground, glass, rooms, threshold): the glass over the
    ///   mesh this frame (call it each frame, after drawing the mesh yourself with the same material). TRUE
    ///   when drawn.
    ///
    /// The material: a copy of a game building material (shader Custom/Buildings/Building/Default, NoBase,
    /// Floating or Basement) with _MainTex, _XYSMap and _ACIMap set; the glass is where the shine
    /// (1 - _XYSMap.b) is at or over <c>threshold</c> (0.4..0.95; the Glass tab's default is 0.7). The mesh:
    /// as drawn (no vertex shader of the caller's moves it), submesh 0, on every camera. state: the
    /// _BuildingState the caller draws it with. ground: the ground's world height under it.
    /// <c>glass</c>: a value of Real Glass's glass presets (1 Clear low-E .. 10 Reflective blue), or -1 for
    /// the Glass tab's own glass. <c>rooms</c>: -1 none (the dark inside of a building nobody uses yet), or
    /// the kind of rooms behind the glass, 0 homes, 1 offices, 2 shops under homes, 3 hotel, 4 leisure,
    /// 5 public, 6 industry, 7 shops under offices (they follow the Rooms tab).
    ///
    /// Never throws. At most <see cref="Kinds"/> different (glass, rooms, threshold) per frame (the rest
    /// return false). If a draw fails, the API stands down until the next city and logs it once.
    /// </remarks>
    public static class BuildingGlass
    {
        public const int ApiVersion = 1;

        /// <summary>Texels of _RGAssets kept for the API, the last ones before 65536 (ProceduralBuildings' places stop short of them).</summary>
        public const int Kinds = 64;

        /// <summary>One (glass, rooms, threshold) of a caller: its texel past every building's, and the slot of the glass table AssetMap gave it.</summary>
        internal sealed class Kind
        {
            public int Glass, Rooms;
            public float Threshold;
            public int Place;
            public long Key;
            public int LastFrame;
            public Vector4 ColourIndex;
            public byte Slot = AssetTextures.Global;
        }

        /// <summary>Stable texels for active kinds. Recycle the least recently drawn when full.</summary>
        internal static readonly List<Kind> Wanted = new List<Kind>();

        /// <summary>Bumped when a kind is added: AssetMap resolves the glasses again (a slot for it).</summary>
        internal static int Version;

        private static readonly Dictionary<long, Kind> ByKey = new Dictionary<long, Kind>();
        private static bool _failed;
        private static object _failedIn;
        private static bool _loggedFirst;
        private static object _loggedIn;
        private static int _draws;
        private static float _nextDetail;

        /// <summary>The first of the API's texels: min(65536, colour map) - <see cref="Kinds"/>.</summary>
        internal static int FirstPlace
        {
            get { return Mathf.Min(65536, RenderManager.OBJECT_COLORMAP_WIDTH * RenderManager.OBJECT_COLORMAP_HEIGHT) - Kinds; }
        }

        /// <summary>Real Glass would draw building glass this frame.</summary>
        public static bool Available
        {
            get
            {
                try
                {
                    if (GameUpdate.Off)
                        return false;
                    if (_failed && (object)GlassDraw.Near != _failedIn)
                        _failed = false;   // a new city: a new material
                    return !_failed && GlassDraw.Active && !GlassDraw.Failed && GlassDraw.Near != null;
                }
                catch
                {
                    return false;
                }
            }
        }

        /// <summary>The building glass over <paramref name="mesh"/> this frame (see the class's remarks). True when drawn.</summary>
        public static bool Draw(Mesh mesh, Matrix4x4 matrix, Material material, Vector4 state, float ground, int glass, int rooms, float threshold)
        {
            if (mesh == null || material == null || !Available)
                return false;
            if (!Finite(matrix.m03) || !Finite(matrix.m13) || !Finite(matrix.m23) || !Finite(matrix.m00) || !Finite(matrix.m11) || !Finite(matrix.m22))
                return false;

            try
            {
                Kind kind = KindFor(glass, rooms, threshold, Time.frameCount);
                if (kind == null)
                    return false;
                if (!Finite(ground))
                    ground = matrix.m13;
                if (!GlassDraw.DrawProcedural(mesh, matrix, material, state, kind.ColourIndex, ground))
                    return false;
            }
            catch (Exception e)
            {
                Stand(e);
                return false;
            }

            _draws++;
            if (!_loggedFirst || _loggedIn != (object)GlassDraw.Near)
            {
                _loggedFirst = true;
                _loggedIn = GlassDraw.Near;
                Log.Msg("api: another mod draws buildings with Real Glass's building glass (Api.BuildingGlass), " + Wanted.Count + " kind(s) of glass so far");
            }
            if (Log.Detailed && Time.realtimeSinceStartup >= _nextDetail)
            {
                Log.Detail("api: " + _draws + " building-glass draws of another mod in the last 5 s, " + Wanted.Count + " kind(s) of glass");
                _draws = 0;
                _nextDetail = Time.realtimeSinceStartup + 5f;
            }
            return true;
        }

        internal static void ClearKinds()
        {
            ByKey.Clear();
            Wanted.Clear();
            Version++;
        }

        private static Kind KindFor(int glass, int rooms, float threshold, int frame)
        {
            GlassPreset preset;
            if (glass != -1 && !GlassPresets.TryGet(glass, out preset))
                glass = -1;
            if (rooms < -1 || rooms > Interiors.KindShopHigh)
                rooms = -1;
            threshold = Mathf.Clamp(Finite(threshold) ? threshold : 0.7f, 0.4f, 0.95f);
            int thresholdByte = Mathf.RoundToInt(threshold * 255f);
            long key = ((long)(glass + 1) << 20) | ((long)(rooms + 1) << 10) | (long)thresholdByte;

            Kind kind;
            if (ByKey.TryGetValue(key, out kind))
            {
                kind.LastFrame = frame;
                return kind;
            }

            if (Wanted.Count == Kinds)
            {
                // Never overwrite a texel already referenced by a draw in this frame.
                uint oldest = 0;
                foreach (Kind candidate in Wanted)
                {
                    uint age = unchecked((uint)(frame - candidate.LastFrame));
                    if (age <= oldest)
                        continue;
                    oldest = age;
                    kind = candidate;
                }
                if (kind == null)
                    return null;
                ByKey.Remove(kind.Key);
                kind.Slot = AssetTextures.Global;
            }
            else
            {
                int place = FirstPlace + Wanted.Count;
                if (place < 0)
                    return null;
                int w = RenderManager.OBJECT_COLORMAP_WIDTH, h = RenderManager.OBJECT_COLORMAP_HEIGHT;
                kind = new Kind
                {
                    Place = place,
                    ColourIndex = new Vector4((place % w + 0.5f) / w, (place / w + 0.5f) / h, 1f, 0f),
                };
                Wanted.Add(kind);
            }
            kind.Key = key;
            kind.LastFrame = frame;
            kind.Glass = glass;
            kind.Rooms = rooms;
            kind.Threshold = thresholdByte / 255f;
            ByKey[key] = kind;
            Version++;
            return kind;
        }

        private static bool Finite(float v)
        {
            return !float.IsNaN(v) && !float.IsInfinity(v);
        }

        private static void Stand(Exception e)
        {
            _failed = true;
            _failedIn = GlassDraw.Near;
            try
            {
                Log.Error("api: drawing another mod's building glass failed; the API is off until the next city is loaded (Real Glass's own glass goes on)", e);
            }
            catch
            {
                // the log itself failed: nothing more to do
            }
        }
    }
}
