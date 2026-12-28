R='C:/spirula/unity_test/proje/';K='Packages/org.nesnausk.gaussian-splatting/'
def degis(f,ler):
    s=open(R+f,encoding='utf8',newline='').read().replace('\r\n','\n')
    for a,b,*n in ler: assert s.count(a)==(n[0] if n else 1),(s.count(a),a[:70]);s=s.replace(a,b)
    open(R+f,'w',encoding='utf8',newline='\n').write(s)
degis(K+'Shaders/Resources/GaussianSplatUtilities.compute',[
('uint _SplatCount;\n','uint _SplatCount;\nStructuredBuffer<uint> _SplatVisible; // optional subset of splats to draw\nuint _SplatVisibleCount;\n'),
('    uint idx = id.x;\n    if (idx >= _SplatCount)\n        return;\n\n    SplatData splat = LoadSplatGeometry(idx);','    uint idx = id.x;\n    if (idx >= _SplatCount)\n        return;\n    uint src = _SplatVisibleCount != 0 ? _SplatVisible[idx] : idx;\n\n    SplatData splat = LoadSplatGeometry(src);'),
('LoadSplatColor(idx, splat);','LoadSplatColor(src, splat);')])
degis(K+'Runtime/GaussianSplatRenderer.cs',[
('m_GpuView != null && m_GpuView.count == m_SplatCount &&','m_GpuView != null && m_GpuView.count >= m_SplatCount &&'),
('m_GpuSortKeys.count == sortCount &&','m_GpuSortKeys.count >= sortCount &&'),
('count += gs.splatCount;','count += gs.drawCount;'),('if (gs.splatCount > splatLimit)','if (gs.drawCount > splatLimit)'),('offset += gs.splatCount;','offset += gs.drawCount;'),
('        public int splatCount => m_SplatCount;','''        public int splatCount => m_SplatCount;

        GraphicsBuffer m_Visible, m_NoVisible;
        int m_VisibleCount;
        internal int drawCount => m_Visible != null ? m_VisibleCount : m_SplatCount;
        // Draw only the listed splats (uint indices). The caller owns the buffer; null draws everything.
        public void SetVisibleSplats(GraphicsBuffer indices, int count)
        {
            m_Visible = count > 0 ? indices : null;
            m_VisibleCount = m_Visible != null ? Math.Min(count, indices.count) : 0;
            InvalidateTemporalHistory();
        }'''),
('            cmb.SetComputeIntParam(cs, Props.SplatCount, m_SplatCount);','''            cmb.SetComputeIntParam(cs, Props.SplatCount, drawCount);
            m_NoVisible ??= new GraphicsBuffer(GraphicsBuffer.Target.Structured, 1, 4);
            cmb.SetComputeBufferParam(cs, kernelIndex, "_SplatVisible", m_Visible ?? m_NoVisible);
            cmb.SetComputeIntParam(cs, "_SplatVisibleCount", m_Visible != null ? m_VisibleCount : 0);'''),
('(m_SplatCount + (int)gsX - 1)/(int)gsX','(drawCount + (int)gsX - 1)/(int)gsX'),
('            m_SplatCount = 0;\n','            m_SplatCount = 0;\n            m_NoVisible?.Dispose();\n            m_NoVisible = null;\n')])
