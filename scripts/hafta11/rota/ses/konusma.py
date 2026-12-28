# Piper ile Türkçe konuşma üretir (tts), Whisper ile geri okur (oku).
# Modeller indir/ klasörüne açılır: vits-piper-tr_TR-fahrettin-medium ve sherpa-onnx-whisper-small (sherpa-onnx sürüm sayfası)
import sherpa_onnx as so, numpy as np
W='indir/sherpa-onnx-whisper-small/small-'
asr=so.OfflineRecognizer.from_whisper(encoder=W+'encoder.int8.onnx',decoder=W+'decoder.int8.onnx',tokens=W+'tokens.txt',language='tr',task='transcribe',num_threads=2)
from piper import PiperVoice, SynthesisConfig
class A: pass
class V:
    def __init__(s,v,ls,ns,nw): s.v=PiperVoice.load(f'indir/vits-piper-tr_TR-{v}-medium/tr_TR-{v}-medium.onnx'); s.c=SynthesisConfig(length_scale=ls,noise_scale=ns,noise_w_scale=nw,normalize_audio=True)
    def generate(s,m):
        a=A(); p=list(s.v.synthesize(m,s.c)); a.samples=np.concatenate([x.audio_float_array for x in p]); a.sample_rate=p[0].sample_rate; return a
def tts(v,ls=1.0,ns=.5,nw=.6): return V(v,ls,ns,nw)
def oku(x,hz):
    x=np.concatenate([np.zeros(int(hz*.4)),x,np.zeros(int(hz*.6))]).astype(np.float32)
    s=asr.create_stream(); s.accept_waveform(hz,x); asr.decode_stream(s); return s.result.text.strip()
