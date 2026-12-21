"""음성 쉼을 줄이고 살짝 빠르게(atempo) 만들어 voice.wav + timing.json 저장."""
import wave, json, subprocess, pathlib
import numpy as np

ROOT = pathlib.Path(__file__).parent
SRC = ROOT / "gemini_tts_154029.wav"
TEMPO = 1.12
SEGS = [(0.05, 1.7), (3.3, 3.7), (4.9, 6.25), (8.15, 11.05), (11.75, 11.85), (12.25, 12.35), (12.7, 13.85),
        (15.1, 15.55), (15.9, 19.65), (20.95, 21.45), (22.9, 24.0), (25.75, 29.4), (30.6, 31.55), (31.95, 32.9)]
# 각 쉼(세그먼트 i 와 i+1 사이)에 남길 길이
GAPS = [0.4, 0.3, 0.5, 0.3, 0.3, 0.3, 0.5, 0.3, 0.5, 0.35, 0.5, 0.4, 0.3]
PAD = 0.06

w = wave.open(str(SRC)); sr = w.getframerate()
a = np.frombuffer(w.readframes(w.getnframes()), np.int16).astype(np.float32)
out, maps, cur = [], [], 0.0
for i, (s, e) in enumerate(SEGS):
    s0, e0 = max(0, s - PAD), min(len(a) / sr, e + PAD)
    piece = a[int(s0 * sr):int(e0 * sr)]
    maps.append((s0, e0, cur))
    out.append(piece); cur += len(piece) / sr
    if i < len(GAPS):
        g = max(0.0, GAPS[i] - 2 * PAD)
        out.append(np.zeros(int(g * sr), np.float32)); cur += g
y = np.concatenate(out)
tmp = ROOT / "_tight.wav"
with wave.open(str(tmp), "wb") as o:
    o.setnchannels(1); o.setsampwidth(2); o.setframerate(sr)
    o.writeframes(np.clip(y, -32768, 32767).astype(np.int16).tobytes())
subprocess.run(["ffmpeg", "-y", "-loglevel", "error", "-i", str(tmp), "-af", f"atempo={TEMPO}", str(ROOT / "voice.wav")], check=True)
tmp.unlink()
json.dump({"tempo": TEMPO, "maps": maps, "dur": cur / TEMPO}, open(ROOT / "timing.json", "w"))
print("voice.wav", round(cur / TEMPO, 2), "s")
