# AsyncReadManager.Read komutu yığında duruyordu; okuma sürerken bellek değişince yanlış konum okunuyor / yığın bozuluyordu. Komut kalıcı belleğe alındı.
import sys
f=sys.argv[1];t=open(f,encoding='utf8',newline='').read()
nl='\r\n' if '\r\n' in t else '\n'
D=[('var command = new ReadCommand { Buffer = m_Input.GetUnsafePtr(), Offset = file.Position, Size = bytes };',
    'if (!m_ReadCommand.IsCreated) m_ReadCommand = new NativeArray<ReadCommand>(1, Allocator.Persistent);'+nl+'                    m_ReadCommand[0] = new ReadCommand { Buffer = m_Input.GetUnsafePtr(), Offset = file.Position, Size = bytes };'),
   ('var command = new ReadCommand { Buffer = m_Compressed.GetUnsafePtr(), Offset = file.Position, Size = m_Compressed.Length };',
    'if (!m_ReadCommand.IsCreated) m_ReadCommand = new NativeArray<ReadCommand>(1, Allocator.Persistent);'+nl+'                m_ReadCommand[0] = new ReadCommand { Buffer = m_Compressed.GetUnsafePtr(), Offset = file.Position, Size = m_Compressed.Length };'),
   ('            if (m_Input.IsCreated) m_Input.Dispose();'+nl+'            if (m_Results.IsCreated) m_Results.Dispose();',
    '            if (m_ReadCommand.IsCreated) m_ReadCommand.Dispose();'+nl+'            if (m_Input.IsCreated) m_Input.Dispose();'+nl+'            if (m_Results.IsCreated) m_Results.Dispose();'),
   ('        unsafe void StartConversion(bool directRead = false)','        NativeArray<ReadCommand> m_ReadCommand; // okuma bitene kadar yaşamalı'+nl+nl+'        unsafe void StartConversion(bool directRead = false)')]
for a,b in D:
    assert t.count(a)==1,(t.count(a),a[:70]);t=t.replace(a,b)
assert t.count('&command')==2;t=t.replace('&command','(ReadCommand*)m_ReadCommand.GetUnsafePtr()')
open(f,'w',encoding='utf8',newline='').write(t);print('tamam')
