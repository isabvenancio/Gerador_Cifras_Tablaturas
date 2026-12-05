"""Gera um WAV de violão sintético (Karplus-Strong) para testar o pipeline.

Uso: python ferramentas/sintetizar_progressao.py saida.wav G,D,Em,C
"""
import sys, numpy as np, wave
sr = 22050
FORMAS = {"G":[43,47,50,55,59,67],"D":[50,57,62,66],"Em":[40,47,52,55,59,64],"C":[48,52,55,60,64],"Am":[45,52,57,60,64],"F":[41,48,53,57,60,65]}
def ks(m, dur):
    f = 440*2**((m-69)/12); n = int(sr/f); buf = np.random.uniform(-1,1,n); out = np.zeros(int(sr*dur))
    for i in range(len(out)):
        out[i] = buf[i % n]; buf[i % n] = 0.996*0.5*(buf[i % n] + buf[(i+1) % n])
    return out
seq = sys.argv[2].split(","); dur = 2.0
audio = np.zeros(int(sr*dur*len(seq))+sr)
for k, nome in enumerate(seq):
    for rep in range(2):  # duas batidas por acorde
        t0 = k*dur + rep*1.0
        for j, m in enumerate(FORMAS[nome]):
            s = int((t0 + 0.015*j)*sr); x = ks(m, 1.2)*0.25
            audio[s:s+len(x)] += x
audio /= np.abs(audio).max()*1.1
with wave.open(sys.argv[1], "wb") as w:
    w.setnchannels(1); w.setsampwidth(2); w.setframerate(sr); w.writeframes((audio*32767).astype(np.int16).tobytes())
