using System;
using System.Collections.Generic;
using System.Globalization;
using System.IO;
using RealGlass.Water;
using UnityEditor;
using UnityEngine;
using UnityEngine.Rendering;

/// <summary>
/// GPU regression for the depth the view from under the water hands to the passes after it
/// (Water/WaterUnderDepth.cs, WaterUnder.shader's pass 3): two stand-ins for another mod's passes, an
/// OnRenderImage effect and a buffer at AfterImageEffects, read the global depth texture. Also the probe
/// that a global bound at BeforeImageEffects reaches both. Run by tools\test-under-depth.ps1.
/// </summary>
public static class WaterUnderDepthTest
{
    private const float Level = 40f, Bed = 28f, Fov = 60f, Near = 1f, FarPlane = 5000f;
    // The game's 60 m visibility (the row's default).
    private const double Visibility = 60.0;

    private static readonly List<string> Results = new List<string>();
    private static int _failed;

    private static Camera _camera;
    private static PreviewLaterEffect _effect;
    private static Material _reader, _under;
    private static CommandBuffer _depthBuffer, _underBuffer, _after;
    private static WaterUnderDepth _shown;
    private static Mesh _cube;
    private static bool _recorded, _on;
    private static float _green;
    private static Texture _merged;

    /// <summary>What one render left: the two stand-ins' readings and the picture.</summary>
    private sealed class Shot
    {
        public int Width, Height;
        public Color[] Effect, After, Picture;
        public int TextureWidth, TextureHeight;
    }

    public static void Run()
    {
        bool enabled = WaterUnderDepth.Enabled;
        try
        {
            Results.Add("API " + SystemInfo.graphicsDeviceType + ", on by default " + enabled);
            Build();
            Look(new Vector3(0f, Level - 4f, 0f), 20f);
            _camera.targetTexture = null;
            int width = _camera.pixelWidth, height = _camera.pixelHeight;
            Results.Add("the screen is " + width + " x " + height + "; the water's level " + Level + " m, the eye " + _camera.transform.position.y +
                        " m, the depth goes " + F(Cap()) + " m into the water");

            // The scene's own depth, no under pass.
            Shot scene = Frame(1f);
            Results.Add("the effect ran " + _effect.Ran + " time(s)");
            Check("both stand-ins ran and read the scene's depth", _effect.Ran == 1 && Sky(scene.Effect) > 0 && Sky(scene.Effect) < scene.Effect.Length &&
                  Differ(scene.Effect, scene.After) == 0, "sky " + Sky(scene.Effect) + " of " + scene.Effect.Length + " px");

            // Off: the bug, in each stand-in.
            Under(true);
            WaterUnderDepth.Enabled = false;
            Frame(1f);
            Shot before = Frame(1f);
            Bug("off, the effect", before, before.Effect);
            Bug("off, the later buffer", before, before.After);
            Check("off: no texture", _shown.Texture == null);

            // On.
            WaterUnderDepth.Enabled = true;
            Shot first = Frame(1f);
            Water("on, first frame", first, true);
            Shot after = Frame(1f);
            Water("on", after, true);
            Check("the picture is the same with it on", Differ(before.Picture, after.Picture) == 0, Differ(before.Picture, after.Picture) + " px differ");

            // The next render without the under pass reads Unity's own again.
            Under(false);
            Shot own = Frame(1f);
            Check("the next render without the under pass reads the camera's own depth", Differ(scene.Effect, own.Effect) == 0 && Differ(scene.After, own.After) == 0,
                  Differ(scene.Effect, own.Effect) + " / " + Differ(scene.After, own.After) + " px differ");

            HalfIn();
            // The game's camera leaves a strip of the screen to its toolbar.
            Look(new Vector3(0f, Level - 4f, 0f), 20f);
            _camera.rect = new Rect(0f, 0.105f, 1f, 0.895f);
            Under(true);
            Frame(1f);
            Shot strip = Frame(1f);
            Water("a camera on part of the screen", strip, true);
            _camera.rect = new Rect(0f, 0f, 1f, 1f);
            Under(false);

            DynamicResolution(width, height);
            Refused(width, height);
        }
        catch (Exception e)
        {
            _failed++;
            Results.Add("EXCEPTION " + e);
        }
        finally
        {
            WaterUnderDepth.Enabled = enabled;
            WaterUnderDepth.Limit = long.MaxValue;
            if (_shown != null)
                _shown.Detach();
        }
        Results.Add(_failed == 0 ? "UNDER DEPTH TEST OK" : "UNDER DEPTH TEST FAILED: " + _failed);
        File.WriteAllLines("under-depth-test-output.txt", Results.ToArray());
        EditorApplication.Exit(_failed == 0 ? 0 : 1);
    }

    // The eye just over the level, its near plane dipping in: the rays that start in the air keep the
    // depth they had, the scene's copy or the texture handed over for them.
    private static void HalfIn()
    {
        Look(new Vector3(0f, Level + 0.2f, 0f), 3f);
        Shot scene = Frame(1f);
        Under(true);
        Frame(1f);
        Shot half = Frame(1f);
        int air, wrongEffect, wrongAfter;
        Air(half, scene, float.NaN, out air, out wrongEffect, out wrongAfter);
        Check("half in: the pixels in the air keep the scene's depth to the bit", air > 0 && wrongEffect == 0 && wrongAfter == 0,
              air + " px in the air, " + wrongEffect + " / " + wrongAfter + " differ");
        Water("half in, the pixels in the water", half, true);

        // A texture handed over (WaterSurfaceMask's merged depth in the mod): one value everywhere.
        var kept = new RenderTexture(half.Width, half.Height, 0, RenderTextureFormat.RFloat, RenderTextureReadWrite.Linear) { filterMode = FilterMode.Point };
        kept.Create();
        RenderTexture.active = kept;
        GL.Clear(false, true, new Color(0.25f, 0f, 0f, 0f));
        RenderTexture.active = null;
        _merged = kept;
        Shot handed = Frame(1f);
        Air(handed, scene, 0.25f, out air, out wrongEffect, out wrongAfter);
        Check("half in, a depth handed over: the pixels in the air take it", air > 0 && wrongEffect == 0 && wrongAfter == 0,
              air + " px in the air, " + wrongEffect + " / " + wrongAfter + " differ");
        Water("half in, a depth handed over, the pixels in the water", handed, true);

        // The same with the scene's own depth in it: each pixel must take its own place's.
        var copy = new CommandBuffer { name = "the scene's depth into the texture handed over" };
        copy.Blit(BuiltinRenderTextureType.CameraTarget, kept, _under, 2);
        copy.SetRenderTarget(BuiltinRenderTextureType.CameraTarget);
        _camera.AddCommandBuffer(CameraEvent.AfterFinalPass, copy);
        Air(Frame(1f), scene, float.NaN, out air, out wrongEffect, out wrongAfter);
        _camera.RemoveCommandBuffer(CameraEvent.AfterFinalPass, copy);
        copy.Release();
        Check("half in, the scene's depth handed over: the pixels in the air take their own place's", air > 0 && wrongEffect == 0 && wrongAfter == 0,
              air + " px in the air, " + wrongEffect + " / " + wrongAfter + " differ");
        _merged = null;
        kept.Release();
        Under(false);
    }

    // A dynamic resolution mod renders the game's camera into its own target, the screen x a factor, set
    // only for the length of the render: our LateUpdate meets the camera without it.
    private static void DynamicResolution(int width, int height)
    {
        Look(new Vector3(0f, Level - 4f, 0f), 20f);
        Under(true);
        foreach (float factor in new[] { 0.75f, 1.5f })
        {
            for (int frame = 1; frame <= 3; frame++)
            {
                Shot shot = Frame(factor);
                Water("dynamic resolution x" + F(factor) + ", frame " + frame, shot, frame > 1);
            }
        }
        // Two such mods at once: two renders a frame, at two sizes. The texture has the last one's.
        for (int frame = 1; frame <= 3; frame++)
        {
            Prepare();
            Shot small = Render(0.5f, false), large = Render(2f, false);
            Water("two renders a frame, frame " + frame + ", x0.5", small, false);
            Water("two renders a frame, frame " + frame + ", x2", large, frame > 1);
        }
        // The factor another one every frame.
        foreach (float factor in new[] { 1f, 0.5f, 1.25f, 0.75f, 2f })
            Water("a new size this frame, x" + F(factor), Frame(factor), false);
        // The target put on the camera in another onPreCull: before ours (the texture follows from the second
        // frame), then after ours, which meets the camera at the screen's size (as WaterSurfaceMask's does).
        Under(false);
        Camera.onPreCull += TargetAtPreCull;
        try
        {
            Under(true);
            for (int frame = 1; frame <= 3; frame++)
            {
                Prepare();
                Water("the target set at an onPreCull before ours, x0.75, frame " + frame, Render(0.75f, true), frame > 1);
            }
            Camera.onPreCull -= TargetAtPreCull;
            Camera.onPreCull += TargetAtPreCull;
            for (int frame = 1; frame <= 3; frame++)
            {
                Prepare();
                Water("the target set at an onPreCull after ours, x0.75, frame " + frame, Render(0.75f, true), false);
            }
        }
        finally
        {
            Camera.onPreCull -= TargetAtPreCull;
        }
        Under(false);
        Results.Add("dynamic resolution done; the screen is still " + _camera.pixelWidth + " x " + _camera.pixelHeight + " (was " + width + " x " + height + ")");
    }

    // A texture that cannot be made at the render's size stays the screen's; one that cannot be made at
    // all leaves the view as it was before this.
    private static void Refused(int width, int height)
    {
        Under(true);
        WaterUnderDepth.Limit = (long)width * height;
        Shot shot = null;
        for (int frame = 1; frame <= 3; frame++)
            shot = Frame(2f);
        Check("refused at x2: the texture stays the screen's size", shot.TextureWidth == width && shot.TextureHeight == height &&
              _shown.RefusedWidth == shot.Width && _shown.RefusedHeight == shot.Height,
              shot.TextureWidth + " x " + shot.TextureHeight + ", refused " + _shown.RefusedWidth + " x " + _shown.RefusedHeight);
        Water("refused at x2", shot, false);
        Under(false);

        WaterUnderDepth.Limit = 0;
        Under(true);
        Frame(1f);
        Shot none = Frame(1f);
        Check("no texture at all: the later passes read the scene's depth, as before", _shown.Texture == null && Sky(none.Effect) > 0 && Sky(none.After) > 0,
              "sky " + Sky(none.Effect) + " / " + Sky(none.After) + " px");
        Under(false);
        WaterUnderDepth.Limit = long.MaxValue;
    }

    // ---- the checks ----

    // Off: among the pixels under the water, sky and things beyond the water's reach: the outlines.
    private static void Bug(string name, Shot shot, Color[] read)
    {
        int sky = 0, beyond = 0, under = 0;
        for (int i = 0; i < read.Length; i++)
        {
            float expected, most;
            if (!InWater(shot, i, out expected, out most))
                continue;
            under++;
            if (read[i].r > 0.5f) sky++;
            else if (read[i].g > most * 1.5f) beyond++;
        }
        Check(name + ": the city's outlines are there (sky beside things past the water)", sky > 0 && beyond > 0,
              under + " px under the water: " + sky + " sky, " + beyond + " things past it");
    }

    // On: every pixel under the water at the depth its ray's way in the water ends at, none of them sky.
    private static void Water(string name, Shot shot, bool sized)
    {
        bool same = shot.TextureWidth == shot.Width && shot.TextureHeight == shot.Height;
        for (int which = 0; which < 2; which++)
        {
            Color[] read = which == 0 ? shot.Effect : shot.After;
            int under = 0, sky = 0, outside = 0;
            float least = float.MaxValue, greatest = 0f, off = 0f;
            for (int i = 0; i < read.Length; i++)
            {
                float expected, most;
                if (!InWater(shot, i, out expected, out most))
                    continue;
                under++;
                if (read[i].r > 0.5f) sky++;
                float eye = read[i].g;
                // Another size's texel can be a pixel's neighbour: the ray's slant differs a little there.
                if (!(eye >= Near * 0.999f && eye <= most * (same ? 1.001f : 1.02f))) outside++;
                least = Mathf.Min(least, eye);
                greatest = Mathf.Max(greatest, eye);
                off = Mathf.Max(off, Mathf.Abs(eye - expected) / expected);
            }
            bool ok = under > 0 && sky == 0 && outside == 0 && (!same || off < 0.002f) && (!sized || same);
            Check(name + (which == 0 ? ", the effect" : ", the later buffer"), ok,
                  string.Format(CultureInfo.InvariantCulture, "{0} px under the water of {1} x {2}: {3} sky, {4} outside, {5:F2} to {6:F2} m, at most {7:F3}% off the ray's own; the texture {8} x {9}",
                                under, shot.Width, shot.Height, sky, outside, least, greatest, off * 100f, shot.TextureWidth, shot.TextureHeight));
        }
    }

    // The pixels whose ray starts in the air (wanted: the raw depth they must hold, NaN: the scene's).
    private static void Air(Shot shot, Shot scene, float wanted, out int air, out int wrongEffect, out int wrongAfter)
    {
        air = 0;
        wrongEffect = 0;
        wrongAfter = 0;
        for (int i = 0; i < shot.Effect.Length; i++)
        {
            Vector3 ray = Ray(shot, i);
            if (_camera.transform.position.y + Near * ray.y - Level < Skip(shot))
                continue;
            air++;
            if (shot.Effect[i].b != (float.IsNaN(wanted) ? scene.Effect[i].b : wanted)) wrongEffect++;
            if (shot.After[i].b != (float.IsNaN(wanted) ? scene.After[i].b : wanted)) wrongAfter++;
        }
    }

    // A pixel and a half at the near plane, either side of the waterline: left out.
    private static float Skip(Shot shot)
    {
        return 3f * Near * Mathf.Tan(0.5f * Fov * Mathf.Deg2Rad) / shot.Height;
    }

    // Reckoned here, not from the shader: whether the pixel's ray starts in the water, the eye depth its way
    // in the water ends at (the surface, the bed, or as far as the depth goes: the boxes stand farther), and
    // the most any may be.
    private static bool InWater(Shot shot, int i, out float expected, out float most)
    {
        Vector3 ray = Ray(shot, i);
        float eyeY = _camera.transform.position.y;
        bool eyeUnder = eyeY < Level;
        float slant = ray.magnitude;     // metres along the ray per metre of eye depth
        float start = eyeUnder ? 0f : Near;
        most = Mathf.Max(start + Cap() / slant, Near);
        float end = ray.y > 1e-5f ? (Level - eyeY) / ray.y : ray.y < -1e-5f ? (Bed - eyeY) / ray.y : float.MaxValue;
        if (!eyeUnder && ray.y < 0f)
            end = (Bed - eyeY) / ray.y;
        expected = Mathf.Max(Mathf.Min(end, start + Cap() / slant), Near);
        return eyeUnder || eyeY + Near * ray.y - Level < -Skip(shot);
    }

    // The pixel's ray, one metre of eye depth long.
    private static Vector3 Ray(Shot shot, int i)
    {
        float tan = Mathf.Tan(0.5f * Fov * Mathf.Deg2Rad);
        float x = (i % shot.Width + 0.5f) / shot.Width * 2f - 1f, y = (i / shot.Width + 0.5f) / shot.Height * 2f - 1f;
        Transform t = _camera.transform;
        return t.forward + t.right * (x * tan * shot.Width / shot.Height) + t.up * (y * tan);
    }

    private static float Cap()
    {
        return WaterUnderDepth.Reach / _green;
    }

    private static int Sky(Color[] read)
    {
        int n = 0;
        foreach (Color c in read)
            if (c.r > 0.5f) n++;
        return n;
    }

    private static int Differ(Color[] a, Color[] b)
    {
        if (a.Length != b.Length)
            return -1;
        int n = 0;
        for (int i = 0; i < a.Length; i++)
            if (a[i].r != b[i].r || a[i].g != b[i].g || a[i].b != b[i].b) n++;
        return n;
    }

    // ---- the scene and its frames ----

    private static void Build()
    {
        PlayerSettings.colorSpace = ColorSpace.Linear;
        var go = new GameObject("under depth camera");
        _camera = go.AddComponent<Camera>();
        _camera.enabled = false;
        _camera.renderingPath = RenderingPath.DeferredLighting;
        _camera.allowHDR = true;
        _camera.depthTextureMode = DepthTextureMode.Depth;
        _camera.clearFlags = CameraClearFlags.SolidColor;
        _camera.backgroundColor = new Color(0.5f, 0.7f, 0.9f);
        _camera.fieldOfView = Fov;
        _camera.nearClipPlane = Near;
        _camera.farClipPlane = FarPlane;

        var material = new Material(Shader.Find("Legacy Shaders/Diffuse"));
        GameObject ground = GameObject.CreatePrimitive(PrimitiveType.Plane);
        ground.transform.position = new Vector3(0f, Bed, 0f);
        ground.transform.localScale = new Vector3(200f, 1f, 200f);
        ground.GetComponent<Renderer>().sharedMaterial = material;
        // Buildings past the water's reach, each its own height, sky between them.
        for (int i = 0; i < 7; i++)
        {
            GameObject box = GameObject.CreatePrimitive(PrimitiveType.Cube);
            float top = 90f + 23f * (i * 3 % 7);
            box.transform.position = new Vector3(-150f + 50f * i, 0.5f * (Bed + top), 150f + 30f * (i % 3));
            box.transform.localScale = new Vector3(24f, top - Bed, 24f);
            box.GetComponent<Renderer>().sharedMaterial = material;
        }

        _reader = new Material(AssetDatabase.LoadAssetAtPath<Shader>("Assets/Editor/PreviewLaterDepth.shader"));
        _effect = go.AddComponent<PreviewLaterEffect>();
        _effect.Reader = _reader;
        _after = new CommandBuffer { name = "another mod's buffer after the image effects (stand-in)" };
        _camera.AddCommandBuffer(CameraEvent.AfterImageEffects, _after);

        // The under pass as WaterUnder.cs makes it, no sky layer, no ripples, no shafts.
        _under = new Material(AssetDatabase.LoadAssetAtPath<Shader>("Assets/RealGlass/WaterUnder.shader"));
        Check("the under shader has the pass", _under.shader.isSupported && _under.passCount > WaterUnderDepth.Pass, _under.passCount + " passes");
        double[] v = WaterUnderOptics.Vectors(Visibility, new[] { 0.3, 0.8, 0.52 }, new[] { 1.0, 0.95, 0.9 }, new[] { 0.3, 0.35, 0.45 });
        _green = (float)v[1];
        _under.SetVector("_RGUnder", new Vector4(Level, 0f, 0f, 0f));
        _under.SetVector("_RGUnderC", new Vector4((float)v[0], (float)v[1], (float)v[2], 0f));
        _under.SetVector("_RGUnderK", new Vector4((float)v[4], (float)v[5], (float)v[6], 0f));
        _under.SetVector("_RGUnderVeil", new Vector4((float)v[8], (float)v[9], (float)v[10], 0f));
        _under.SetVector("_RGUnderSun", new Vector4((float)v[12], (float)v[13], (float)v[14], (float)v[15]));
        _under.SetTexture("_RGSunShadowData", Texture2D.blackTexture);
        _cube = WaterPreview.UnitCube();
        int depth = Shader.PropertyToID("_RGUnderDepth");
        _depthBuffer = new CommandBuffer { name = "RealGlass the scene's depth for under the water" };
        _depthBuffer.GetTemporaryRT(depth, -1, -1, 0, FilterMode.Point, RenderTextureFormat.RFloat, RenderTextureReadWrite.Linear);
        _depthBuffer.Blit(BuiltinRenderTextureType.CameraTarget, depth, _under, 2);
        _underBuffer = new CommandBuffer { name = "RealGlass under the water" };
        _shown = new WaterUnderDepth(_under, _cube);
    }

    // WaterUnder.Record.
    private static void Record()
    {
        int frame = Shader.PropertyToID("_RGUnderFrame");
        _underBuffer.Clear();
        _underBuffer.GetTemporaryRT(frame, -1, -1, 0, FilterMode.Bilinear, RenderTextureFormat.ARGBHalf);
        _underBuffer.Blit(BuiltinRenderTextureType.CameraTarget, frame);
        _underBuffer.SetRenderTarget(BuiltinRenderTextureType.CameraTarget);
        _underBuffer.DrawMesh(_cube, Matrix4x4.identity, _under, 0, 0);
        _underBuffer.ReleaseTemporaryRT(frame);
        _shown.Append(_underBuffer);
        _underBuffer.ReleaseTemporaryRT(Shader.PropertyToID("_RGUnderDepth"));
        _recorded = true;
    }

    private static void Look(Vector3 eye, float up)
    {
        _camera.transform.position = eye;
        _camera.transform.rotation = Quaternion.Euler(-up, 0f, 0f);
    }

    // The under pass on the camera, or off it.
    private static void Under(bool on)
    {
        if (on == _on)
            return;
        _on = on;
        if (on)
        {
            _camera.AddCommandBuffer(CameraEvent.AfterFinalPass, _depthBuffer);
            _camera.AddCommandBuffer(CameraEvent.BeforeImageEffects, _underBuffer);
            return;
        }
        _shown.Detach();
        _recorded = false;
        _camera.RemoveCommandBuffer(CameraEvent.AfterFinalPass, _depthBuffer);
        _camera.RemoveCommandBuffer(CameraEvent.BeforeImageEffects, _underBuffer);
    }

    // Our LateUpdate (WaterUnder.Show): the camera without another mod's target.
    private static void Prepare()
    {
        if (!_on)
            return;
        if (_shown.Attach(_camera) || !_recorded)
            Record();
        _shown.Set(_green, _merged);
    }

    private static Shot Frame(float factor)
    {
        Prepare();
        return Render(factor, false);
    }

    private static RenderTexture _preCullTarget;

    private static void TargetAtPreCull(Camera camera)
    {
        if (camera == _camera)
            camera.targetTexture = _preCullTarget;
    }

    // One render into a target of the screen x factor, on the camera for the length of it.
    private static Shot Render(float factor, bool atPreCull)
    {
        // The screen's own size (the target's, where the camera has part of the screen).
        Rect rect = _camera.rect;
        _camera.rect = new Rect(0f, 0f, 1f, 1f);
        int width = Mathf.RoundToInt(_camera.pixelWidth * factor), height = Mathf.RoundToInt(_camera.pixelHeight * factor);
        _camera.rect = rect;
        var target = new RenderTexture(width, height, 24, RenderTextureFormat.ARGBFloat, RenderTextureReadWrite.Linear);
        target.Create();
        _camera.targetTexture = target;
        var shot = new Shot { Width = _camera.pixelWidth, Height = _camera.pixelHeight };
        var effect = new RenderTexture(shot.Width, shot.Height, 0, RenderTextureFormat.ARGBFloat, RenderTextureReadWrite.Linear) { filterMode = FilterMode.Point };
        var after = new RenderTexture(shot.Width, shot.Height, 0, RenderTextureFormat.ARGBFloat, RenderTextureReadWrite.Linear) { filterMode = FilterMode.Point };
        effect.Create();
        after.Create();
        _effect.Read = effect;
        _after.Clear();
        _after.Blit(BuiltinRenderTextureType.CameraTarget, after, _reader, 0);
        _after.SetRenderTarget(BuiltinRenderTextureType.CameraTarget);
        if (atPreCull)
        {
            _preCullTarget = target;
            _camera.targetTexture = null;
        }
        _camera.Render();
        _camera.targetTexture = null;
        _effect.Read = null;
        shot.Effect = Read(effect);
        shot.After = Read(after);
        shot.Picture = Read(target);
        shot.TextureWidth = _shown.Texture != null ? _shown.Texture.width : 0;
        shot.TextureHeight = _shown.Texture != null ? _shown.Texture.height : 0;
        foreach (RenderTexture rt in new[] { target, effect, after })
        {
            rt.Release();
            UnityEngine.Object.DestroyImmediate(rt);
        }
        return shot;
    }

    private static Color[] Read(RenderTexture texture)
    {
        RenderTexture.active = texture;
        var read = new Texture2D(texture.width, texture.height, TextureFormat.RGBAFloat, false, true);
        read.ReadPixels(new Rect(0f, 0f, texture.width, texture.height), 0, 0);
        Color[] pixels = read.GetPixels();
        UnityEngine.Object.DestroyImmediate(read);
        RenderTexture.active = null;
        return pixels;
    }

    private static string F(float x)
    {
        return x.ToString("0.##", CultureInfo.InvariantCulture);
    }

    private static void Check(string name, bool ok, string detail = "")
    {
        Results.Add((ok ? "ok " : "FAIL ") + name + (detail != "" ? " -- " + detail : ""));
        if (!ok) _failed++;
    }
}
