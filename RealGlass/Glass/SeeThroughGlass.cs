using UnityEngine;

namespace RealGlass.Glass
{
    /// <summary>
    /// Glass on a building's see-through parts: the panes asset creators put on the game's Rotors
    /// vehicle shader, the one shader of the game that draws a see-through mesh (a sub-building or a
    /// sub-mesh of its own, as a rule). RealGlass/PropGlass draws over them, as it does over the
    /// see-through props; this says what it draws with, and which parts are panes.
    /// Engine types only, C# 4: the GPU preview runs this same file (tools/preview/sync-sim.ps1).
    /// </summary>
    /// <remarks>
    /// THE LOOK: the building's own reflections (its reflectivity and strength, the Glass tab's
    /// smoothness and sun glint) on the pane as its creator made it. The building's glass color and
    /// clarity are left out: they stand for an inside the game doesn't have, and here there is one,
    /// already seen through the creator's own tint -- a tower's 24% would turn it nearly black.
    ///
    /// WHERE: all of the part. Its shine says nothing here: the shader takes its opacity from
    /// _ACIMap (1 - r), and one see-through part in five is dull (261 parts of the Workshop's
    /// buildings, 2026-12-30).
    ///
    /// NO ECHO: the reflection reads this frame's scene, copied before anything see-through is drawn,
    /// never last frame's finished picture. PropGlass darkens a whole mesh first and adds its
    /// reflections after, so panes one behind the other each add theirs in full; read back from the
    /// finished picture the next frame, that grows without end (seen in the preview: the same shot
    /// taken seven times in a row, its mean 0.08 the first time and 77 the last).
    /// </remarks>
    public static class SeeThroughGlass
    {
        public const string ShaderName = "Custom/Vehicles/Vehicle/Rotors";

        /// <summary>
        /// A part with this share of its area level or more is left as the game draws it: most of those
        /// are pools and fountains (the same 261 parts: 68 level, 41 of them named as water; the
        /// other 193 at most two thirds level, nearly all panes).
        /// </summary>
        public const float LevelShare = 0.8f;

        private const float LevelNormal = 0.95f;   // a face within 18 degrees of level

        private static readonly int IdXys = Shader.PropertyToID("_XYSMap"), IdSt = Shader.PropertyToID("_RGPropST"),
            IdMode = Shader.PropertyToID("_RGPropMode"), IdOptics = Shader.PropertyToID("_RGPropOptics"),
            IdTint = Shader.PropertyToID("_RGPropTint"), IdLook = Shader.PropertyToID("_RGPropLook"),
            IdFinished = Shader.PropertyToID("_RGFinished");

        /// <summary>The block of one see-through part. st: its material's _MainTex_ST; strength with <see cref="StateFade"/> in it.</summary>
        public static void Fill(MaterialPropertyBlock block, Texture xys, Vector4 st, float reflectivity, float strength,
                                float smoothness, float glint)
        {
            block.Clear();
            if (xys != null)
                block.SetTexture(IdXys, xys);
            block.SetVector(IdSt, st);
            block.SetFloat(IdMode, 1f);                                                   // glass
            block.SetVector(IdOptics, new Vector4(reflectivity, 1f, strength, 0f));       // clarity 100%, all of the part
            block.SetVector(IdTint, new Vector4(1f, 1f, 1f, 1f));
            block.SetVector(IdLook, new Vector4(Mathf.Clamp01(1f - smoothness), glint, 0f, 1f));
            block.SetVector(IdFinished, Vector4.zero);                                    // over the global: no echo (above)
        }

        /// <summary>The building's state on its glass, as GlassSurface.cginc has it: burned glass is none (x), nor is a collapsed or flooded building's (y below 0).</summary>
        public static float StateFade(Vector4 state)
        {
            return state.y < 0f ? 0f : Mathf.Clamp01(1f - 1.5f * state.x);
        }

        /// <summary>The share of a mesh's area that is level (0..1; 0 for a mesh without any).</summary>
        public static float LevelPart(Vector3[] vertices, int[] triangles)
        {
            if (vertices == null || triangles == null)
                return 0f;
            double all = 0.0, level = 0.0;
            for (int t = 0; t + 2 < triangles.Length; t += 3)
            {
                Vector3 a = vertices[triangles[t]], b = vertices[triangles[t + 1]], c = vertices[triangles[t + 2]];
                double ux = b.x - a.x, uy = b.y - a.y, uz = b.z - a.z, vx = c.x - a.x, vy = c.y - a.y, vz = c.z - a.z;
                double nx = uy * vz - uz * vy, ny = uz * vx - ux * vz, nz = ux * vy - uy * vx;
                double area = System.Math.Sqrt(nx * nx + ny * ny + nz * nz);
                if (!(area > 1e-9))
                    continue;   // a sliver, or NaN
                all += area;
                if (System.Math.Abs(ny) > LevelNormal * area)
                    level += area;
            }
            return all > 0.0 ? (float)(level / all) : 0f;
        }
    }
}
