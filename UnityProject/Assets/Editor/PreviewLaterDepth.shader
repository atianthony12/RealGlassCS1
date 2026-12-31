// Stand-ins for another mod's passes that run after the view from under the water and go by the depth
// texture (2026-12-31, the author's report: the buildings' silhouettes over the water). Both read the
// GLOBAL _CameraDepthTexture, whatever is bound there by then. Preview and tests only.
//   0 READ: what such a pass finds at each pixel -- r: 1 = sky (Linear01Depth past 0.9999), g: the eye
//     depth (m), b: the raw value (WaterUnderDepthTest).
//   1 HAZE: a haze by distance over the finished picture, none on the sky: a pale light by
//     1 - e^(-eye depth / 800 m), drawn on a cube round the camera (foam-render -LaterDepth).
Shader "Hidden/RealGlassPreviewLaterDepth"
{
    SubShader
    {
        Pass
        {
            ZWrite Off ZTest Always Cull Off Blend Off
            CGPROGRAM
            #pragma target 3.5
            #pragma vertex vert_img
            #pragma fragment frag
            #include "UnityCG.cginc"
            UNITY_DECLARE_DEPTH_TEXTURE(_CameraDepthTexture);

            float4 frag(v2f_img i) : SV_Target
            {
                float raw = SAMPLE_DEPTH_TEXTURE_LOD(_CameraDepthTexture, float4(i.uv, 0.0, 0.0));
                return float4(Linear01Depth(raw) > 0.9999 ? 1.0 : 0.0, LinearEyeDepth(raw), raw, 1.0);
            }
            ENDCG
        }

        Pass
        {
            ZWrite Off ZTest Always Cull Off Blend SrcAlpha OneMinusSrcAlpha
            CGPROGRAM
            #pragma target 3.5
            #pragma vertex vert
            #pragma fragment frag
            #include "UnityCG.cginc"
            UNITY_DECLARE_DEPTH_TEXTURE(_CameraDepthTexture);

            struct v2f
            {
                float4 pos : SV_POSITION;
                float4 screen : TEXCOORD0;
            };

            v2f vert(float4 vertex : POSITION)
            {
                v2f o;
                o.pos = mul(UNITY_MATRIX_VP, float4(_WorldSpaceCameraPos + vertex.xyz * 500.0, 1.0));
                #if defined(UNITY_REVERSED_Z)
                o.pos.z = 1.0e-6 * o.pos.w;
                #else
                o.pos.z = 0.999999 * o.pos.w;
                #endif
                o.screen = ComputeScreenPos(o.pos);
                return o;
            }

            float4 frag(v2f i) : SV_Target
            {
                float raw = SAMPLE_DEPTH_TEXTURE_LOD(_CameraDepthTexture, float4(i.screen.xy / i.screen.w, 0.0, 0.0));
                float haze = Linear01Depth(raw) > 0.9999 ? 0.0 : 1.0 - exp(-LinearEyeDepth(raw) / 800.0);
                return float4(0.55, 0.62, 0.70, haze);
            }
            ENDCG
        }
    }
    Fallback Off
}
