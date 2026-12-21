"""대화 wav 의 말 사이 무음을 줄여 voice.wav 로 저장하고, 말 구간 타이밍(timing.json)을 만든다."""
import wave, json, numpy as np, pathlib
R = pathlib.Path(__file__).parent
SRC = R / "gemini_dialogue_124244.wav"
GAP = 0.30                      # 말 사이 최대 무음(초)
w = wave.open(str(SRC)); sr = w.getframerate()
x = np.frombuffer(w.readframes(w.getnframes()), np.int16).astype(np.float32)
h = int(sr * 0.05)
e = np.array([np.abs(x[i:i + h]).mean() for i in range(0, len(x) - h, h)])
on = e > e.max() * 0.04
segs, s = [], None
for i, v in enumerate(on):
    if v and s is None: s = i
    if not v and s is not None: segs.append([s * 0.05, i * 0.05]); s = None
if s is not None: segs.append([s * 0.05, len(on) * 0.05])
m = []
for a, b in segs:
    if m and a - m[-1][1] < 0.3: m[-1][1] = b
    else: m.append([a, b])
# 화자(목소리 높낮이로 구분됨: 소녀 높음, 할아버지 낮음) — 줄 순서 G H G H G
SPK = ["G"] * 3 + ["H"] * 3 + ["G"] * 3 + ["H"] * 2 + ["G"] * 4
assert len(m) == len(SPK), len(m)
PAD = 0.12
parts, newsegs, t_new = [], [], 0.0
for k, (a, b) in enumerate(m):
    a0 = max(0.0, a - PAD)
    b0 = min(len(x) / sr, b + PAD)
    if k + 1 < len(m):
        gap = m[k + 1][0] - b
        keep = min(gap, GAP)                       # 이 구간 뒤에 남길 무음
        b0 = min(b0, b + keep / 2 + 0.02)
        nxt_pad = keep - (b0 - b)
    else:
        nxt_pad = 0.25
    seg = x[int(a0 * sr):int(b0 * sr)]
    lead = (a - a0)
    newsegs.append([round(t_new + lead, 3), round(t_new + lead + (b - a), 3), SPK[k]])
    parts.append(seg)
    sil = max(0.0, nxt_pad)
    parts.append(np.zeros(int(sil * sr), np.float32))
    t_new += (len(seg) / sr) + sil
y = np.concatenate(parts)
# 앞쪽 시작 부분 짧은 페이드
f = int(0.01 * sr); y[:f] *= np.linspace(0, 1, f); y[-f:] *= np.linspace(1, 0, f)
out = wave.open(str(R / "voice.wav"), "wb"); out.setnchannels(1); out.setsampwidth(2); out.setframerate(sr)
out.writeframes(np.clip(y, -32768, 32767).astype(np.int16).tobytes()); out.close()
json.dump({"dur": len(y) / sr, "segs": newsegs}, open(R / "timing.json", "w"))
print("dur", round(len(y) / sr, 2)); print(newsegs)

