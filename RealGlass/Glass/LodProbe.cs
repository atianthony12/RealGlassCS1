using System;
using System.Collections.Generic;
using System.Text;
using ColossalFramework;
using UnityEngine;

namespace RealGlass.Glass
{
    /// <summary>
    /// TEMPORARY diagnostic (2026-12-03, one asset's LOD showing no glass): when a building is picked,
    /// logs what the game holds for its LOD (materials, atlases, rectangle, meshes) and then what the
    /// first draws of that LOD hand the glass (instance count, states, indices, places). Log.Msg, a
    /// handful of lines a pick. Remove once the cause is found.
    /// </summary>
    internal static class LodProbe
    {
        private const int DrawLines = 6;

        private static readonly HashSet<BuildingInfoBase> Watched = new HashSet<BuildingInfoBase>();
        private static int _linesLeft;
        private static int _prefixLinesLeft;

        public static bool Watching(BuildingInfoBase info)
        {
            return info != null && Watched.Count > 0 && Watched.Contains(info);
        }

        /// <summary>The building window picked info: describe its LODs and watch their next draws.</summary>
        public static void Arm(BuildingInfo info)
        {
            try
            {
                Watched.Clear();
                _linesLeft = DrawLines;
                _prefixLinesLeft = 2;
                if (info == null)
                    return;

                Describe(info, info.name);
                if (info.m_subMeshes != null)
                {
                    for (int i = 0; i < info.m_subMeshes.Length; i++)
                    {
                        BuildingInfoSub sub = info.m_subMeshes[i] != null ? info.m_subMeshes[i].m_subInfo as BuildingInfoSub : null;
                        if (sub != null)
                            Describe(sub, info.name + " / sub-mesh " + i + " '" + sub.name + "'");
                    }
                }
            }
            catch (Exception e)
            {
                Log.Msg("lod probe: describing failed: " + e.GetType().Name + ": " + e.Message);
            }
        }

        private static void Describe(BuildingInfoBase info, string label)
        {
            Watched.Add(info);
            BuildingManager bm = Singleton<BuildingManager>.instance;
            var s = new StringBuilder("lod probe: '" + label + "':");
            s.Append(" lodMesh ").Append(MeshText(info.m_lodMesh));
            s.Append("; lodMaterial ").Append(ShaderOf(info.m_lodMaterial));
            s.Append("; combined material ").Append(ShaderOf(info.m_lodMaterialCombined));
            Material c = info.m_lodMaterialCombined;
            if (c != null)
            {
                string[] kw = c.shaderKeywords;
                s.Append(" [").Append(kw != null ? string.Join(" ", kw) : "").Append("]");
                s.Append(", its _MainTex ").Append(Same(c, "_MainTex", bm.m_lodRgbAtlas));
                s.Append(", _XYSMap ").Append(Same(c, "_XYSMap", bm.m_lodXysAtlas));
                s.Append(", _ACIMap ").Append(Same(c, "_ACIMap", bm.m_lodAciAtlas));
                s.Append(", _MainTex_ST ").Append(c.HasProperty("_MainTex") ? c.mainTextureScale + " " + c.mainTextureOffset : "none");
            }

            s.Append("; differentShader ").Append(info.m_lodHasDifferentShader).Append(", noBase ").Append(info.m_noBase)
             .Append(", floating ").Append(info.m_isFloating).Append(", heightMap ").Append(info.m_requireHeightMap)
             .Append(", waterMap ").Append(info.m_requireWaterMap);
            s.Append("; combined meshes ").Append(MeshText(info.m_lodMeshCombined1)).Append(" / ")
             .Append(MeshText(info.m_lodMeshCombined4)).Append(" / ").Append(MeshText(info.m_lodMeshCombined8));

            RenderGroup.MeshData data = null;
            data = info.m_lodMeshData;
            if (data == null)
            {
                s.Append("; no lodMeshData");
            }
            else
            {
                Vector2[] uv = data.m_uvs;
                Vector2[] uv3 = data.m_uvs3;
                Vector4[] uv4 = data.m_uvs4;
                Color32[] colors = data.m_colors;
                int n = data.m_vertices != null ? data.m_vertices.Length : 0;
                s.Append("; lodMeshData ").Append(n).Append(" vertices");
                if (uv3 != null && uv3.Length > 0 && uv4 != null && uv4.Length > 0)
                {
                    Vector2 r0 = uv3[0];
                    Vector4 r1 = uv4[0];
                    s.Append(", rect (").Append(r0.x.ToString("F5")).Append(", ").Append(r0.y.ToString("F5")).Append(", ")
                     .Append(r1.x.ToString("F5")).Append(", ").Append(r1.y.ToString("F5")).Append(")");
                    if (uv != null && uv.Length > 0)
                    {
                        float u0 = float.MaxValue, u1 = float.MinValue, v0 = float.MaxValue, v1 = float.MinValue;
                        int inside = 0;
                        float eps = 1e-4f;
                        for (int i = 0; i < uv.Length; i++)
                        {
                            Vector2 p = uv[i];
                            u0 = Mathf.Min(u0, p.x);
                            u1 = Mathf.Max(u1, p.x);
                            v0 = Mathf.Min(v0, p.y);
                            v1 = Mathf.Max(v1, p.y);
                            if (p.x >= r0.x - eps && p.x <= r0.x + r1.x + eps && p.y >= r0.y - eps && p.y <= r0.y + r1.y + eps)
                                inside++;
                        }

                        s.Append(", uv u ").Append(u0.ToString("F5")).Append("..").Append(u1.ToString("F5"))
                         .Append(" v ").Append(v0.ToString("F5")).Append("..").Append(v1.ToString("F5"))
                         .Append(", ").Append(inside).Append("/").Append(uv.Length).Append(" inside the rect");
                    }
                }
                else
                {
                    s.Append(", no rect (uvs3/uvs4 empty)");
                }

                if (colors != null && colors.Length > 0)
                {
                    var alphas = new List<byte>();
                    for (int i = 0; i < colors.Length && alphas.Count < 9; i++)
                        if (!alphas.Contains(colors[i].a))
                            alphas.Add(colors[i].a);
                    s.Append(", colour alphas");
                    for (int i = 0; i < alphas.Count; i++)
                        s.Append(' ').Append(alphas[i]);
                }
            }

            Log.Msg(s.ToString());
            if (data != null && data.m_uvs3 != null && data.m_uvs3.Length > 0 && data.m_uvs4 != null && data.m_uvs4.Length > 0)
            {
                Vector4 rect = new Vector4(data.m_uvs3[0].x, data.m_uvs3[0].y, data.m_uvs4[0].x, data.m_uvs4[0].y);
                Log.Msg("lod probe: '" + label + "' LOD glass " + GlassController.LodMaskProbe(rect));
            }
        }

        /// <summary>Building.RenderLod is about to run for a watched info (its prefix).</summary>
        public static void Prefix(BuildingInfoBase info)
        {
            if (_prefixLinesLeft <= 0 || !Watching(info))
                return;

            _prefixLinesLeft--;
            Log.Msg("lod probe: RenderLod runs for '" + info.name + "' with " + info.m_lodCount + " instance(s) batched; glass active " +
                    GlassDraw.Active + ", tiers " + GlassDraw.Tiers);
        }

        /// <summary>DrawLod ran for a watched info: what it was handed and what it did.</summary>
        public static void Draw(BuildingInfoBase info, int count, Mesh mesh, string outcome)
        {
            if (_linesLeft <= 0)
                return;

            _linesLeft--;
            try
            {
                var s = new StringBuilder("lod probe: draw of '" + info.name + "' x" + count + ": " + outcome + ", mesh " + MeshText(mesh));
                for (int i = 0; i < count && i < 8; i++)
                {
                    s.Append("; #").Append(i);
                    if (info.m_lodStates != null && i < info.m_lodStates.Length)
                        s.Append(" state ").Append(V(info.m_lodStates[i]));
                    if (info.m_lodObjectIndices != null && i < info.m_lodObjectIndices.Length)
                        s.Append(" index ").Append(V(info.m_lodObjectIndices[i]));
                    if (info.m_lodLocations != null && i < info.m_lodLocations.Length)
                    {
                        Matrix4x4 m = info.m_lodLocations[i];
                        s.Append(" at (").Append(m.m03.ToString("F1")).Append(", ").Append(m.m13.ToString("F1")).Append(", ")
                         .Append(m.m23.ToString("F1")).Append(") scale y ").Append(new Vector3(m.m01, m.m11, m.m21).magnitude.ToString("F3"));
                    }
                }

                Log.Msg(s.ToString());
            }
            catch (Exception e)
            {
                Log.Msg("lod probe: draw failed: " + e.GetType().Name + ": " + e.Message);
            }
        }

        public static void Clear()
        {
            Watched.Clear();
            _linesLeft = 0;
            _prefixLinesLeft = 0;
        }

        private static string V(Vector4 v)
        {
            return "(" + v.x.ToString("G4") + ", " + v.y.ToString("G4") + ", " + v.z.ToString("G4") + ", " + v.w.ToString("G4") + ")";
        }

        private static string MeshText(Mesh m)
        {
            if (m == null)
                return "none";
            Bounds b = m.bounds;
            return "'" + m.name + "' " + m.vertexCount + " v, bounds y " + (b.min.y).ToString("F1") + ".." + (b.max.y).ToString("F1") +
                   " size " + b.size.x.ToString("F0") + "x" + b.size.z.ToString("F0");
        }

        private static string ShaderOf(Material m)
        {
            return m == null ? "none" : "'" + m.name + "' shader " + (m.shader != null ? m.shader.name : "none");
        }

        private static string Same(Material m, string prop, Texture atlas)
        {
            if (!m.HasProperty(prop))
                return "no property";
            Texture t = m.GetTexture(prop);
            if (t == null)
                return "none";
            return (t == atlas ? "= the atlas" : "NOT the atlas") + " ('" + t.name + "' " + t.width + "x" + t.height + ")";
        }
    }
}
