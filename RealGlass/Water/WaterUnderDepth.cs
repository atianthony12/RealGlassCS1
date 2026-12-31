using UnityEngine;
using UnityEngine.Rendering;

namespace RealGlass.Water
{
    /// <summary>
    /// The depth the view from under the water shows (RealGlass/WaterUnder's pass 3), in a texture of our
    /// own that takes the place of _CameraDepthTexture for the rest of the frame: how far the eye sees into
    /// the water at each pixel, never the dry city beyond it. <see cref="WaterUnder"/> records it after its
    /// picture; the editor's preview and tests draw it with this same class.
    /// </summary>
    /// <remarks>
    /// WHY (2026-12-31, the author's report: under the water "it shows the buildings' silhouettes"): the
    /// under pass draws over the frame before the image effects and left the depth texture as it was. The
    /// game's own fog runs before it, but another mod's passes can run after it -- a haze by distance, a
    /// tone for all that is not sky, a sun drawn on the sky alone -- and each still read the city above the
    /// water there and stamped its outlines over the water.
    ///
    /// Bound as <see cref="WaterSurfaceMask"/> binds its merged depth above the water: a real texture, not a
    /// buffer's temporary one (on OpenGL Core a global set to a temporary another buffer made is ignored),
    /// until Unity binds its own again at the camera's next render. Tested in the Unity 5.6 editor on
    /// Direct3D 11 and OpenGL Core (Editor/WaterUnderDepthTest); not on Metal, where it stays off.
    /// </remarks>
    public sealed class WaterUnderDepth
    {
        /// <summary>The shader's pass that writes the depth shown.</summary>
        public const int Pass = 3;

        /// <summary>
        /// How far the depth goes into the water: this over c at green, where the murk has taken 95% of
        /// what lies behind it (e^-3). The one number to tune: higher, later passes see farther into it.
        /// </summary>
        public const float Reach = 3f;

        private static readonly int IdDepth = Shader.PropertyToID("_CameraDepthTexture");
        private static readonly int IdShown = Shader.PropertyToID("_RGUnderShown");
        private static readonly int IdKept = Shader.PropertyToID("_RGUnderKept");

        /// <summary>Whether the later passes are given this depth (not on Metal: not probed there; the preview draws "before" with it off).</summary>
        public static bool Enabled = WaterSurfaceMask.MergesDepth;

        /// <summary>The most pixels the texture may have: the editor's tests lower it to stand in for a failed allocation.</summary>
        public static long Limit = long.MaxValue;

        private readonly Material _material;
        private readonly Mesh _cube;
        private Camera _camera;
        private RenderTexture _texture;
        private bool _hooked;
        // The size the camera last rendered at, taken at its onPreCull (0: not rendered yet), as
        // WaterSurfaceMask takes it: a dynamic resolution mod renders the game's camera into its own
        // target, set only for the length of the render. Kept from one dive to the next.
        private int _renderWidth, _renderHeight;
        // A render's size the texture could not be made at (0: none): it stays the screen's size for it.
        private int _refusedWidth, _refusedHeight;
        // The size at which there is no texture at all (0: none): not tried again every frame.
        private int _failedWidth, _failedHeight;

        /// <param name="material">The under pass's own material (RealGlass/WaterUnder): its level is this pass's too.</param>
        /// <param name="cube">The cube round the camera the under pass is drawn on.</param>
        public WaterUnderDepth(Material material, Mesh cube)
        {
            _material = material;
            _cube = cube;
        }

        /// <summary>The depth bound for the later passes, or null: they keep the scene's own.</summary>
        public RenderTexture Texture { get { return _texture; } }

        /// <summary>The shader has the pass (a bundle older than this code has not).</summary>
        public bool Supported { get { return _material.passCount > Pass; } }

        /// <summary>The width of a render the texture could not be made at (it is the screen's size meanwhile), or 0.</summary>
        public int RefusedWidth { get { return _refusedWidth; } }

        /// <summary>Its height, or 0.</summary>
        public int RefusedHeight { get { return _refusedHeight; } }

        /// <summary>
        /// The texture made for this camera's next render, or let go when switched off. True when it is
        /// another one than before, or none any more: a buffer holds the texture it was recorded with, so
        /// the caller records its buffer again. Never throws: with no texture the view goes on without it.
        /// </summary>
        public bool Attach(Camera camera)
        {
            if (!Enabled || !Supported)
            {
                bool had = _texture != null;
                Detach();
                return had;
            }

            if (_camera != camera)
            {
                Detach();
                _camera = camera;
                _renderWidth = 0;
                _renderHeight = 0;
            }
            if (!_hooked)
            {
                Camera.onPreCull += BeforeRender;
                _hooked = true;
            }

            // At the size of the render, not the screen's: the later passes read it pixel for pixel. A
            // target on the camera now is what it renders into next; without one, the size it last
            // rendered at (the frame after a change of size still has the old one).
            int screenWidth = Mathf.Max(1, camera.pixelWidth), screenHeight = Mathf.Max(1, camera.pixelHeight);
            bool rendered = _renderWidth > 0 && camera.targetTexture == null &&
                            (_renderWidth != _refusedWidth || _renderHeight != _refusedHeight);
            int width = rendered ? Mathf.Max(1, _renderWidth) : screenWidth;
            int height = rendered ? Mathf.Max(1, _renderHeight) : screenHeight;
            if (_texture != null && _texture.width == width && _texture.height == height)
                return false;
            if (_texture == null && width == _failedWidth && height == _failedHeight)
                return false;

            bool changed = _texture != null;
            Free();
            if (Make(width, height))
                return true;
            // A render several times the screen's size wants a texture as large (video memory): the
            // screen's then, rather than none.
            if (rendered && (long)width * height > (long)screenWidth * screenHeight)
            {
                _refusedWidth = width;
                _refusedHeight = height;
                width = screenWidth;
                height = screenHeight;
                if (Make(width, height))
                    return true;
            }
            _failedWidth = width;
            _failedHeight = height;
            return changed;
        }

        /// <summary>
        /// The buffer's tail, after the picture: the depth it shows, bound for every pass after it. The
        /// scene's copy (_RGUnderDepth) must still be held. Nothing without a texture.
        /// </summary>
        public void Append(CommandBuffer buffer)
        {
            if (_texture == null)
                return;
            buffer.SetRenderTarget(_texture);
            buffer.DrawMesh(_cube, Matrix4x4.identity, _material, 0, Pass);
            buffer.SetGlobalTexture(IdDepth, _texture);
            buffer.SetRenderTarget(BuiltinRenderTextureType.CameraTarget);
        }

        /// <summary>This frame's values.</summary>
        /// <param name="green">The water's beam attenuation c at green (1/m).</param>
        /// <param name="merged">The depth the later passes read above the water (<see cref="WaterSurfaceMask.MergedDepth"/>),
        /// kept where a pixel is not under it; null: the scene's own copy. Handed over, never read from the
        /// global: another mod may have bound its own there by now.</param>
        public void Set(float green, Texture merged)
        {
            bool kept = merged != null;
            if (kept)
                _material.SetTexture(IdKept, merged);
            _material.SetVector(IdShown, new Vector4(Reach / Mathf.Max(green, 1e-3f), kept ? 1f : 0f, 0f, 0f));
        }

        private void BeforeRender(Camera camera)
        {
            if (camera != _camera)
                return;
            // The size of this render: another mod's target is on the camera by now.
            _renderWidth = camera.pixelWidth;
            _renderHeight = camera.pixelHeight;
        }

        private bool Make(int width, int height)
        {
            if ((long)width * height > Limit)
                return false;
            _texture = new RenderTexture(width, height, 0, RenderTextureFormat.RFloat, RenderTextureReadWrite.Linear)
            {
                name = "RealGlassUnderShownDepth",
                hideFlags = HideFlags.HideAndDontSave,
                filterMode = FilterMode.Point,
                wrapMode = TextureWrapMode.Clamp,
            };
            if (_texture.Create())
                return true;
            Free();
            return false;
        }

        private void Free()
        {
            if (_texture == null)
                return;
            _texture.Release();
            if (Application.isPlaying) Object.Destroy(_texture);
            else Object.DestroyImmediate(_texture);
            _texture = null;
        }

        /// <summary>The texture let go and the camera's hook taken off (a size that could not be made is tried again at the next dive).</summary>
        public void Detach()
        {
            if (_hooked)
                Camera.onPreCull -= BeforeRender;
            _hooked = false;
            _refusedWidth = 0;
            _refusedHeight = 0;
            _failedWidth = 0;
            _failedHeight = 0;
            Free();
        }
    }
}
