R='C:/spirula/unity_test/proje/Packages/org.nesnausk.gaussian-splatting/Runtime/'
def degis(f,ler):
    s=open(R+f,encoding='utf8',newline='').read().replace('\r\n','\n')
    for a,b in ler: assert s.count(a)==1,(s.count(a),a[:60]);s=s.replace(a,b)
    open(R+f,'w',encoding='utf8',newline='\n').write(s)
degis('GaussianSplatURPFeature.cs',[('sorted ? (RenderTargetIdentifier)data.GaussianSplatRT : null;','sorted ? (RenderTargetIdentifier)data.GaussianSplatRT : default(RenderTargetIdentifier?);'),('sorted ? cameraDepth : null;','sorted ? cameraDepth : default(RenderTargetIdentifier?);')])
# 64 MB'tan büyük dosyada eşzamansız okuma bazen eksik bildiriyor: o parçayı düz okumayla yinele
degis('GaussianSplatLoadOperation.cs',[
('unsafe void StartConversion()','unsafe void StartConversion(bool directRead = false)'),
('                if (m_Stream is FileStream file)\n                {\n                    // Read batch','                if (!directRead && m_Stream is FileStream file)\n                {\n                    // Read batch'),
('                    throw new EndOfStreamException("Could not read PLY vertex data");\n','''                {
                    UnityEngine.Debug.LogWarning($"PLY async read: status {m_Read.Status}, {m_Read.GetBytesRead()} / {(long)m_BatchLength * m_Ply.stride} bytes at splat {m_Start}; reading directly");
                    m_Read.Dispose();
                    m_Read = default;
                    StartConversion(true);
                    return;
                }
''')])
