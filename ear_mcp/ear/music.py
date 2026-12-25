"""음악 분석. 모든 시각은 원본 파일 기준 초."""
import warnings
import numpy as np
import librosa
from scipy.ndimage import median_filter, gaussian_filter1d
from .audio import load

warnings.filterwarnings("ignore")
SR = 22050; HOP = 441                                   # 0.02초
KO = ["도", "도#", "레", "미b", "미", "파", "파#", "솔", "라b", "라", "시b", "시"]
EN = ["C", "C#", "D", "Eb", "E", "F", "F#", "G", "Ab", "A", "Bb", "B"]
MAJ = np.array([.748, .060, .488, .082, .670, .460, .096, .715, .104, .366, .057, .400])   # Temperley
MIN = np.array([.712, .084, .474, .618, .049, .460, .105, .747, .404, .067, .133, .330])


def name(m):
    m = int(round(m)); return f"{KO[m % 12]}({EN[m % 12]}{m // 12 - 1})"


def loud(x, sr=SR, hop=HOP, smooth=.5):
    e = librosa.feature.rms(y=x, frame_length=2048, hop_length=hop)[0]
    e = np.sqrt(gaussian_filter1d(e ** 2, smooth * sr / hop))
    return 20 * np.log10(e + 1e-6)


def key(x):
    c = librosa.feature.chroma_cqt(y=x, sr=SR, norm=None)
    c = np.sqrt(c / (c.sum(0, keepdims=True) + 1e-6) * (c.sum(0) > c.sum(0).max() * .02)).mean(1)
    c = np.maximum(0, c - .3 * np.roll(c, 7) - .1 * np.roll(c, 4))      # 셋째·다섯째 배음이 딸림음·3음처럼 보이는 것 줄이기
    r = sorted(((np.corrcoef(np.roll(p, k), c)[0, 1], f"{EN[k]} {q}") for k in range(12)
                for p, q in ((MAJ, "장조"), (MIN, "단조"))), reverse=True)
    return r[0][1], r[1][1], "높음" if r[0][0] > .8 and r[0][0] - r[1][0] > .15 else "보통" if r[0][0] - r[1][0] > .06 else "낮음"


def beats(x, offset=0.0):
    o = librosa.onset.onset_strength(y=x, sr=SR, hop_length=512)
    t, b = librosa.beat.beat_track(onset_envelope=o, sr=SR, hop_length=512, trim=False)
    b = librosa.frames_to_time(b, sr=SR, hop_length=512)
    if len(b) < 4: return 0.0, [], 0.0, "낮음"
    d = np.diff(b); bpm = 60 / np.median(d); cv = float(np.std(d) / np.mean(d))
    on = librosa.onset.onset_detect(onset_envelope=o, sr=SR, hop_length=512, units="time")
    hit = np.mean([np.min(abs(on - v)) < .07 for v in b]) if len(on) else 0
    # 구간마다 다른 빠르기로 세면(예: 129 와 185) 믿지 않는다
    seg = [librosa.beat.beat_track(onset_envelope=q, sr=SR, hop_length=512, trim=False)[1] for q in np.array_split(o, 3) if len(o) * 512 / SR >= 24]
    seg = [60 / np.median(np.diff(q) * 512 / SR) for q in seg if len(q) > 4]
    if any(abs(v / bpm - 1) > .08 for v in seg): return float(bpm), [round(float(v) + offset, 3) for v in b], cv, "낮음"
    conf = "높음" if cv < .06 and hit > .75 else "보통" if cv < .12 and hit > .5 else "낮음"
    return float(bpm), [round(float(v) + offset, 3) for v in b], cv, conf


def overview(path, start=0, dur=None):
    x = load(path, SR, start, dur); T = len(x) / SR; L = loud(x); act = L > L.max() - 45
    bpm, _, cv, conf = beats(x, start); k = key(x); n = max(1, min(12, int(T // 5) or 1)); sec = []
    lv = L - np.percentile(L[act], 50)
    for i in range(n):
        s = lv[int(i * len(lv) / n):max(int((i + 1) * len(lv) / n), int(i * len(lv) / n) + 1)]
        v = float(np.median(s)); sec.append((start + T * i / n, start + T * (i + 1) / n, v))
    return dict(dur=T, bpm=bpm, bpm_conf=conf, key=k[0], key2=k[1], key_conf=k[2],
                range_db=float(np.percentile(L[act], 95) - np.percentile(L[act], 10)), sections=sec,
                peak=float(start + np.argmax(L) * HOP / SR))


def moments(path, start=0, dur=None, count=8):
    x = load(path, SR, start, dur); L = loud(x, smooth=.25); f = SR / HOP
    med = np.median(L[L > L.max() - 45]); w = int(1.0 * f); n = len(L); L2 = np.maximum(L, L.max() - 45)
    cs = np.r_[0, np.cumsum(L2)]; m = lambda a, b: (cs[b] - cs[a]) / max(1, b - a)
    jump = np.array([m(i, min(n, i + w)) - m(max(0, i - w), i) if i > 4 and i < n - 4 else 0 for i in range(n)])
    c = [(abs(jump[i]) / 6, i, "갑자기 커짐" if jump[i] > 0 else "갑자기 잦아듦", float(jump[i])) for i in range(1, n - 1)
         if abs(jump[i]) >= 4 and abs(jump[i]) == abs(jump[max(0, i - w):i + w]).max()]
    q = int(1.5 * f)
    c += [((L[i] - med) / 5, i, "가장 큰 순간" if L[i] >= L.max() - .01 else "크게 고조", float(L[i] - med)) for i in range(n)
          if L[i] == L[max(0, i - q):i + q + 1].max() and L[i] > med + 2]
    out = []
    for s, i, k, v in sorted(c, key=lambda z: -z[0]):
        if all(abs(i - o[1]) > .8 * f for o in out): out.append((s, i, k, v))
        if len(out) >= count: break
    return [(round(start + i / f, 2), k, round(v, 1)) for _, i, k, v in sorted(out, key=lambda z: z[1])]


def pitch(path, start=0, dur=None, low=55.0, high=2200.0):
    x = load(path, SR, start, dur)
    p, _, pr = librosa.pyin(x, fmin=low, fmax=high, sr=SR, hop_length=HOP, frame_length=2048 if low >= 110 else 4096, resolution=.05)
    L = librosa.feature.rms(y=x, frame_length=2048, hop_length=HOP)[0][:len(p)]
    p[L < L.max() * .01] = np.nan
    m = librosa.hz_to_midi(p); t = start + np.arange(len(m)) * HOP / SR; ok = ~np.isnan(m)
    # 같은 음을 다시 소리 낸 곳: 소리가 잠깐 꺼졌다 커지는 골짜기
    E = librosa.feature.rms(y=x, frame_length=1024, hop_length=HOP)[0][:len(p)]
    dip = [k for k in range(5, len(E) - 5) if E[k] == E[k - 3:k + 4].min() and E[k] < .5 * min(E[k - 5:k].max(), E[k + 1:k + 6].max())]
    for k in dip: ok[k] = False
    notes, i = [], 0
    while i < len(m):
        if not ok[i]: i += 1; continue
        j = i
        while j < len(m) and ok[j]: j += 1
        s = median_filter(m[i:j], 9, mode="nearest") if j - i >= 9 else m[i:j]
        a = 0
        while a < len(s):
            c = s[a]; b = a + 1
            while b < len(s) and abs(s[b] - c) < .75:
                c = np.median(s[a:b + 1]); b += 1
            if (b - a) * HOP / SR >= .08:
                v = float(np.median(m[i + a:i + b])); g = m[i + a:i + b]
                notes.append(dict(t=round(float(t[i + a]), 2), dur=round((b - a) * HOP / SR, 2), midi=int(round(v)),
                                  name=name(v), cents=int(round((v - round(v)) * 100)),
                                  wobble=int(round((np.percentile(g, 90) - np.percentile(g, 10)) * 50))))
            a = b
        i = j
    snd = L > L.max() * .05
    return dict(notes=notes, t=t, midi=m, voiced=float((ok & snd).sum() / max(1, snd.sum())), conf=float(np.nanmean(pr[ok])) if ok.any() else 0)


def compare(a, b):
    """같은 곡의 두 연주. A 시각마다 B 의 대응 시각, 빠르기 비율(>1 이면 B 가 빠름), 크기 차이."""
    h = 2048; X = [load(p, SR) for p in (a, b)]
    if max(map(len, X)) > SR * 900: raise ValueError("비교는 한 곡 15분까지입니다. 구간을 잘라 주세요.")
    C = [librosa.feature.chroma_cqt(y=x, sr=SR, hop_length=h) + 1e-3 for x in X]
    D, wp = librosa.sequence.dtw(C[0], C[1], metric="cosine"); wp = wp[::-1]
    cost = float(D[-1, -1] / len(wp)); ia = np.unique(wp[:, 0]); ib = np.array([wp[wp[:, 0] == i, 1].mean() for i in ia])
    s = h / SR; ta, tb = ia * s, gaussian_filter1d(ib, 2 / s) * s
    k = max(1, int(4 / s)); mid = np.arange(k, len(ta) - k, max(1, int(1 / s)))
    ratio = (ta[mid + k] - ta[mid - k]) / np.maximum(.05, tb[mid + k] - tb[mid - k])
    L = [loud(x, hop=h, smooth=1) for x in X]; L = [v - np.median(v[v > v.max() - 45]) for v in L]
    la = L[0][np.minimum(ia[mid], len(L[0]) - 1)]; lb = L[1][np.minimum((tb[mid] / s).astype(int), len(L[1]) - 1)]
    return dict(t=ta[mid], tb=tb[mid], ratio=ratio, la=la, lb=lb, cost=cost, dur=[len(x) / SR for x in X])
