using UnityEngine;

/// <summary>
/// A stand-in for another mod's image effect after the view from under the water (WaterUnderDepthTest):
/// writes what it finds in the global depth texture (Editor/PreviewLaterDepth.shader's pass 0) and
/// passes the picture on. Not under Editor: Unity adds no component from an editor script.
/// </summary>
[ExecuteInEditMode]
public sealed class PreviewLaterEffect : MonoBehaviour
{
    public Material Reader;
    public RenderTexture Read;
    /// <summary>How often it ran (a test that never ran it would pass on nothing).</summary>
    public int Ran;

    private void OnRenderImage(RenderTexture source, RenderTexture destination)
    {
        Ran++;
        if (Reader != null && Read != null)
            Graphics.Blit(source, Read, Reader, 0);
        Graphics.Blit(source, destination);
    }
}
