"""Eklenti 2.0.0'a iki hızlandırma (kaynak kopyada; GitHub sürümü ugs/ altında değişmeden durur)
1) Dörtgen, saydamlığın 1/255 altına indiği yarıçapta biter: bu pikseller zaten atılıyordu, görüntü aynı kalır.
2) Önden arkaya çizim parçalara bölünür; dolan (alfa > 0,996) pikseller şablon (stencil) ile işaretlenir, arkadakiler hiç hesaplanmaz."""
import re
R='C:/spirula/unity_test/proje/Packages/org.nesnausk.gaussian-splatting/'
def degis(f,ler):
    s=open(R+f,encoding='utf8',newline='').read().replace('\r\n','\n')
    for a,b in ler:
        assert s.count(a)==1,(f,s.count(a),a[:70]);s=s.replace(a,b)
    open(R+f,'w',encoding='utf8',newline='\n').write(s)
degis('Shaders/Resources/GaussianSplats.shader',[
('            Cull Off\n            \nCGPROGRAM','            Cull Off\n            Stencil { Ref 8 ReadMask 8 Comp NotEqual Pass Keep }\n            \nCGPROGRAM'),
('uint sgu_frameOffset;\n}\n','uint sgu_frameOffset;\n}\nuint _SplatInstanceOffset;\nuint _SplatTightQuad;\n'),
('    v2f o = (v2f)0;\n','    v2f o = (v2f)0;\n    instID += _SplatInstanceOffset;\n'),
('		quadPos *= 2;\n','		// exp(-r^2)*a < 1/255 is discarded in the fragment shader anyway, so end the quad there\n		quadPos *= _SplatTightQuad != 0 ? min(2.0, sqrt(max(0.0, log(255.0 * max((float)o.col.a, 1e-6))))) : 2.0;\n')])
degis('Shaders/Resources/GaussianSplatUtilities.compute',[
('_SplatSortDistances[outputIndex] = FloatToSortableUint(depth);','// culled splats go last, so front-to-back batches contain visible splats only\n        _SplatSortDistances[outputIndex] = asuint(view.pos.x) == 0x7f800000u ? 0xffffffffu : FloatToSortableUint(depth);')])
s=open(R+'Shaders/Resources/GaussianComposite.shader',encoding='utf8').read()
open(R+'Shaders/Resources/GaussianSaturated.shader','w',encoding='utf8',newline='\n').write('''// Marks pixels whose accumulated splat alpha is saturated, so splats behind them fail the stencil test
Shader "Hidden/Gaussian Splatting/Saturated"
{
    SubShader
    {
        Pass
        {
            ZWrite Off
            ZTest Always
            Cull Off
            ColorMask 0
            Stencil { Ref 8 WriteMask 8 Comp Always Pass Replace }
CGPROGRAM
#pragma vertex vert
#pragma fragment frag
#pragma require compute
#pragma use_dxc
#include "UnityCG.cginc"
Texture2D _GaussianSplatRT;
float4 vert (uint vtxID : SV_VertexID) : SV_POSITION
{
    float2 quadPos = float2(vtxID&1, (vtxID>>1)&1) * 4.0 - 1.0;
    return float4(quadPos, 1, 1);
}
half4 frag (float4 pos : SV_POSITION) : SV_Target
{
    if (_GaussianSplatRT.Load(int3(pos.xy, 0)).a < 0.996) discard;
    return 0;
}
ENDCG
        }
    }
}
''')
degis('Runtime/GaussianSplatRenderer.cs',[
('        public static GaussianSplatRenderSystem instance =>','''        // front-to-back batches (fractions of all splats); empty = one draw call as in the original plugin
        internal static float[] s_BatchEnds = {.04f, .09f, .15f, .24f, .36f};
        internal static bool s_TightQuads = true;
        internal RenderTargetIdentifier? m_EarlyOutColor, m_EarlyOutDepth;
        Material m_MatSaturated;
        static readonly int s_InstanceOffset = Shader.PropertyToID("_SplatInstanceOffset"), s_TightQuad = Shader.PropertyToID("_SplatTightQuad");
        public static GaussianSplatRenderSystem instance =>'''),
('''            cmb.DrawProcedural(m_QuadIndexBuffer, Matrix4x4.identity, m_MatSplats, 0, MeshTopology.Triangles, 6, m_SplatCount, mpb);
''','''            cmb.SetGlobalInteger(s_TightQuad, s_TightQuads ? 1 : 0);
            int start = 0;
            if (!stochastic && m_EarlyOutColor.HasValue && m_EarlyOutDepth.HasValue && s_BatchEnds.Length > 0)
            {
                if (m_MatSaturated == null) m_MatSaturated = new Material(Resources.Load<Shader>("GaussianSaturated"));
                foreach (float f in s_BatchEnds)
                {
                    int end = (int)(f * m_SplatCount);
                    cmb.SetGlobalInteger(s_InstanceOffset, start);
                    cmb.DrawProcedural(m_QuadIndexBuffer, Matrix4x4.identity, m_MatSplats, 0, MeshTopology.Triangles, 6, end - start, mpb);
                    start = end;
                    cmb.SetRenderTarget(m_EarlyOutDepth.Value, m_EarlyOutDepth.Value);
                    cmb.SetViewport(new Rect(0, 0, width, height));
                    cmb.DrawProcedural(Matrix4x4.identity, m_MatSaturated, 0, MeshTopology.Triangles, 3);
                    cmb.SetRenderTarget(m_EarlyOutColor.Value, m_EarlyOutDepth.Value);
                    cmb.SetViewport(new Rect(0, 0, width, height));
                }
            }
            cmb.SetGlobalInteger(s_InstanceOffset, start);
            cmb.DrawProcedural(m_QuadIndexBuffer, Matrix4x4.identity, m_MatSplats, 0, MeshTopology.Triangles, 6, m_SplatCount - start, mpb);
''')])
degis('Runtime/GaussianSplatURPFeature.cs',[
('                    Material matComposite = system.SortAndRenderSplats(','''                    bool sorted = data.Filter == StochasticTemporalFilter.None;
                    system.m_EarlyOutColor = sorted ? (RenderTargetIdentifier)data.GaussianSplatRT : null;
                    system.m_EarlyOutDepth = sorted ? cameraDepth : null;
                    Material matComposite = system.SortAndRenderSplats(''')])
