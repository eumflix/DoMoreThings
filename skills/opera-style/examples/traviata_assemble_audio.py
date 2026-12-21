"""나레이션(mp3) + 대사 wav 를 이어 붙여 voice.wav 와 timeline.json 을 만든다.
python assemble_audio.py   (대사 파일이 아직 없는 블록은 글자 수로 길이를 잡은 무음으로 대신 넣고 placeholder 로 표시)
"""
import json, re, subprocess, sys, wave, pathlib
import numpy as np
sys.path.insert(0, str(pathlib.Path(__file__).parent))
import story
from story import BLOCKS, SLOTS, NECK

ROOT = pathlib.Path(__file__).parent
AUD = ROOT / "audio"
SR = 44100
TMP = AUD / "tmp"
TMP.mkdir(exist_ok=True)


def load(path):
    out = TMP / (pathlib.Path(path).stem + "_44k.wav")
    if not out.exists() or out.stat().st_mtime < pathlib.Path(path).stat().st_mtime:
        subprocess.run(["ffmpeg", "-y", "-loglevel", "error", "-i", str(path), "-ac", "1", "-ar", str(SR), str(out)], check=True)
    w = wave.open(str(out))
    return np.frombuffer(w.readframes(w.getnframes()), np.int16).astype(np.float32) / 32768


def rms_db(x, win=0.02):
    n = int(SR * win)
    m = len(x) // n
    e = np.sqrt((x[:m * n].reshape(m, n) ** 2).mean(1))
    return 20 * np.log10(e + 1e-7), win


def pauses(x, thr=-31.0, mind=0.12):
    db, win = rms_db(x)
    q = db < thr
    out, i = [], 0
    while i < len(q):
        if q[i]:
            j = i
            while j < len(q) and q[j]:
                j += 1
            if (j - i) * win >= mind:
                out.append((i * win, j * win))
            i = j
        else:
            i += 1
    return out


# ---------------------------------------------------------------- 나레이션 경계
narr = load(AUD / "narr_src.mp3") if (AUD / "narr_src.mp3").exists() else None
fz = {o["line"]: o for o in json.load(open(AUD / "fz.json", encoding="utf-8"))}
order = []         # (key, text, t0, t1)  key = 줄번호 또는 'neck'
for k in sorted(fz):
    o = fz[k]
    if o["t0"] is None:          # 편지 대사(140~142)는 나레이션에 없음
        continue
    order.append((k, re.sub(r"\(.*?\)", "", o["text"]).strip(), o["t0"], o["t1"]))
    if k == 160:
        order.append(("neck", "", NECK["t0"], NECK["t1"]))
# 줄 1 은 ASR 이 어긋난다: 수동
order[0] = (1, order[0][1], 1.6, 4.3)
order[1] = (2, order[1][1], 6.4, 14.2) if order[1][0] == 2 else order[1]

PZ = pauses(narr, -31.0, 0.12)
T_NARR = len(narr) / SR


def snap(ta, tb):
    lo, hi = ta - 0.6, tb + 0.6
    c = [(min(b, hi) - max(a, lo), a, b) for a, b in PZ if b > lo and a < hi]
    if not c:
        return (ta + tb) / 2
    d, a, b = max(c)
    return (a + b) / 2


B = [0.0]
for i in range(len(order) - 1):
    B.append(snap(order[i][3], order[i + 1][2]))
B.append(T_NARR)


# ---------------------------------------------------------------- 대사 분할
def split_dialogue(x, n_turns, texts):
    """대사 wav 를 줄별로 나눈다. 도구가 줄 사이에 넣은 '정확히 0' 무음을 1순위 경계로 쓰고,
    (말 끊기 줄처럼) 무음이 없는 경계는 글자 수 비례로 가장 가까운 자연 무음에서 자른다. 반환: [(시작샘플, 끝샘플)]"""
    ch = [max(2, len(re.sub(r"[\s\.\,\!\?~]", "", t))) for t in texts]
    z = (np.abs(x) < 1e-9).astype(np.int8)       # 24k→44.1k 리샘플 뒤에도 0 무음은 거의 0
    zz = (np.abs(x) < 2e-4).astype(np.int8)
    d = np.diff(np.concatenate([[0], zz, [0]]))
    st, en = np.where(d == 1)[0], np.where(d == -1)[0]
    zr = [(a, b) for a, b in zip(st, en) if (b - a) / SR >= 0.12]
    lead = zr[0][1] if zr and zr[0][0] == 0 else 0
    tail = zr[-1][0] if zr and zr[-1][1] == len(x) else len(x)
    zr = [(a, b) for a, b in zr if a > 0 and b < len(x)]
    # 말 덩어리: 0 무음으로 나뉜 구간
    edges = [lead] + [(a + b) // 2 for a, b in zr] + [tail]
    chunks = [(edges[i], edges[i + 1]) for i in range(len(edges) - 1)]
    S = len(chunks)
    # 줄 → 덩어리 배정 (각 덩어리에 1줄 이상, 글자 비례) DP
    if S > n_turns:
        # 무음이 더 많으면 짧은 덩어리를 이웃에 합친다
        while len(chunks) > n_turns:
            k = int(np.argmin([b - a for a, b in chunks]))
            if k == 0:
                chunks[0:2] = [(chunks[0][0], chunks[1][1])]
            else:
                chunks[k - 1:k + 1] = [(chunks[k - 1][0], chunks[k][1])]
        S = len(chunks)
    tot = sum(ch)
    dur = [b - a for a, b in chunks]
    totd = sum(dur)
    # f[s][i]: 덩어리 s 까지 i 줄 배정 비용
    INF = 1e18
    f = np.full((S + 1, n_turns + 1), INF); g = np.zeros((S + 1, n_turns + 1), dtype=int)
    f[0][0] = 0
    cs = np.concatenate([[0], np.cumsum(ch)])
    for s in range(1, S + 1):
        for i in range(s, n_turns - (S - s) + 1):
            for p in range(s - 1, i):
                if f[s - 1][p] >= INF:
                    continue
                share = (cs[i] - cs[p]) / tot
                v = f[s - 1][p] + (share - dur[s - 1] / totd) ** 2
                if v < f[s][i]:
                    f[s][i], g[s][i] = v, p
    assign = []
    i = n_turns
    for s in range(S, 0, -1):
        p = g[s][i]
        assign.append((p, i))
        i = p
    assign = assign[::-1]
    db, win = rms_db(x)
    thr = db.max() - 38
    segs = []
    for (a, b), (p, i) in zip(chunks, assign):
        m = i - p
        if m == 1:
            segs.append((a, b))
            continue
        # 덩어리 안에서 m-1 곳을 자연 무음에서 자른다
        cand = []
        fr0, fr1 = int(a / SR / win), int(b / SR / win)
        k = fr0
        while k < fr1:
            if db[k] < thr:
                j = k
                while j < fr1 and db[j] < thr:
                    j += 1
                if (j - k) * win >= 0.05:
                    cand.append(((k + j) / 2 * win * SR, (j - k)))
                k = j
            else:
                k += 1
        cuts = []
        sub = ch[p:i]
        subtot = sum(sub)
        acc = 0
        for t in range(m - 1):
            acc += sub[t]
            target = a + (b - a) * acc / subtot
            if cand:
                c = min(cand, key=lambda q: abs(q[0] - target))[0]
            else:
                c = target
            cuts.append(int(c))
        e2 = [a] + cuts + [b]
        for t in range(m):
            segs.append((e2[t], e2[t + 1]))
    out = []
    for a, b in segs:
        a, b = int(a), int(b)
        # 앞뒤 무음 다듬기
        while a < b and abs(x[a]) < 2e-3:
            a += 1
        while b > a and abs(x[b - 1]) < 2e-3:
            b -= 1
        out.append((max(0, a - 80), min(len(x), b + 80)))
    return out

def crop_seg(x, a, c, f0, f1):
    """대사 한 줄(x[a:c])에서 글자 비율 f0~f1 부분만 남긴다. 경계는 가장 가까운 자연 무음에서 자른다."""
    seg = x[a:c]
    dur = len(seg) / SR
    pz = pauses(seg, -33.0, 0.08)
    vo, cur_ = [], 0.0
    for p0, p1 in pz:
        if p0 > cur_:
            vo.append((cur_, p0))
        cur_ = p1
    if cur_ < dur:
        vo.append((cur_, dur))
    tot = sum(b_ - a_ for a_, b_ in vo)

    def at(f):
        need = f * tot
        for a_, b_ in vo:
            if need <= b_ - a_:
                return a_ + need
            need -= b_ - a_
        return dur

    def snapto(s):
        best = min(pz, key=lambda q: abs((q[0] + q[1]) / 2 - s), default=None)
        if best is not None and abs((best[0] + best[1]) / 2 - s) < 0.7:
            return (best[0] + best[1]) / 2
        return s
    s0 = 0.0 if f0 <= 0.001 else snapto(at(f0))
    s1 = dur if f1 >= 0.999 else snapto(at(f1))
    print("  crop", round(f0, 2), round(f1, 2), "->", round(s0, 2), round(s1, 2), "/", round(dur, 2))
    return a + int(s0 * SR), a + int(s1 * SR)


def ph(n):
    return np.zeros(int(SR * n), np.float32)


def squeeze(x, maxs=0.55):
    """줄 안쪽의 긴 무음(말줄임표)을 maxs 초로 줄인다."""
    db, win = rms_db(x)
    thr = db.max() - 38
    n = int(SR * win)
    out, i, m = [], 0, len(db)
    while i < m:
        if db[i] < thr:
            j = i
            while j < m and db[j] < thr:
                j += 1
            keep = min(j - i, int(maxs / win))
            out.append(x[i * n:(i + keep) * n])
            i = j
        else:
            out.append(x[i * n:(i + 1) * n])
            i += 1
    return np.concatenate(out) if out else x


def fade(x, ms=8):
    n = int(SR * ms / 1000)
    if len(x) > 2 * n:
        x = x.copy()
        x[:n] *= np.linspace(0, 1, n)
        x[-n:] *= np.linspace(1, 0, n)
    return x


parts, tl, cur = [], [], 0.0


def add(x):
    global cur
    parts.append(x)
    cur += len(x) / SR


# 나레이션이 인물 대사를 흉내 내는 구간 → 제미나이 목소리로 덧입힘 (원본 나레이션 시각 기준)
def _clip(name):
    x = load(pathlib.Path(story.DLG) / name)
    a, b = 0, len(x)
    while a < b and abs(x[a]) < 2e-3:
        a += 1
    while b > a and abs(x[b - 1]) < 2e-3:
        b -= 1
    return squeeze(x[a:b], 0.35)


def _split2(x, ratio):
    db, win = rms_db(x)
    n = int(SR * win)
    tgt = ratio * len(x) / SR
    best, bs = None, 1e9
    for p0, p1 in pauses(x, -35.0, 0.12):
        m = (p0 + p1) / 2
        if abs(m - tgt) < bs:
            best, bs = m, abs(m - tgt)
    c = int((best if best is not None else tgt) * SR)
    return x[:c], x[c:]


def _gain(x, ref):
    r1 = np.sqrt((ref ** 2).mean()) + 1e-7
    r0 = np.sqrt((x ** 2).mean()) + 1e-7
    return x * float(min(2.5, r1 / r0))


_OV = {}
_c6 = _clip("gemini_tts_214429.wav")
_OV[6] = (29.70, 31.70, _c6)
_c7 = _clip("gemini_tts_214451.wav")
_p0, _p1 = _split2(_c7, len(re.sub(r"\s", "", "그거 아세요? 이 여자는 저와 동거했던 사이입니다!")) / 56.0)
_OV[127] = (fz[127]["t0"] - 0.10, None, _p0)
_OV[128] = (None, fz[128]["t1"] + 0.10, _p1)


def add_narr(i):
    key, text, t0, t1 = order[i]
    a, b = int(B[i] * SR), int(B[i + 1] * SR)
    s = cur
    if key in _OV:
        ra, rb, ov = _OV[key]
        ra = a if ra is None else max(a, int(ra * SR))
        rb = b if rb is None else min(b, int(rb * SR))
        ref = narr[ra:rb]
        add(np.concatenate([narr[a:ra], fade(_gain(ov, ref)) * 1.0, narr[rb:b]]))
        tl.append(dict(type="narr", key=key, text=text, t0=s, t1=cur, sp0=s + max(0, t0 - B[i]), sp1=cur - max(0, B[i + 1] - t1 - 0.0) if False else cur - 0.2))
        return
    add(narr[a:b])
    tl.append(dict(type="narr", key=key, text=text, t0=s, t1=cur, sp0=s + max(0, t0 - B[i]), sp1=s + min(B[i + 1] - B[i], t1 - B[i])))


def add_block(bid):
    b = BLOCKS[bid]
    add(ph(0.35))
    s0 = cur
    otu = b.get("orig_turns", b["turns"])
    texts = [t[1] for t in otu]
    fn = b.get("file")
    turns = []
    if fn and (pathlib.Path(story.DLG) / fn).exists():
        x = load(pathlib.Path(story.DLG) / fn)
        segs_all = split_dialogue(x, len(otu), texts)
        kinfo = b.get("keep") or [(i, None) for i in range(len(otu))]
        segs = []
        for oi, ct in kinfo:
            a, c = segs_all[oi]
            if ct:
                full = otu[oi][1]
                n = lambda s: len(re.sub(r"[\s\.\,\!\?~]", "", s))
                p = full.index(ct)
                f0 = n(full[:p]) / n(full)
                f1 = (n(full[:p]) + n(ct)) / n(full)
                a, c = crop_seg(x, a, c, f0, f1)
            segs.append((a, c))
        for (spk, text, pose, shot), (a, c) in zip(b["turns"], segs):
            add(ph(0.12))
            s = cur
            add(fade(squeeze(x[a:c])))
            turns.append(dict(spk=spk, text=text, t0=s, t1=cur))
            add(ph(0.38))
        placeholder = False
    else:
        for spk, text, pose, shot in b["turns"]:
            add(ph(0.12))
            s = cur
            add(ph(max(1.0, len(re.sub(r"\s", "", text)) / 6.0)))
            turns.append(dict(spk=spk, text=text, t0=s, t1=cur))
            add(ph(0.38))
        placeholder = True
    tl.append(dict(type="block", id=bid, t0=s0, t1=cur, placeholder=placeholder, turns=turns))
    add(ph(0.15))


done = set()
for i, (key, *_r) in enumerate(order):
    add_narr(i)
    for bid in SLOTS.get(key, []):
        add_block(bid)
    # 목걸이 해설은 D13b 뒤: D13b 가 160 뒤에 이미 들어가고, neck 해설 뒤에 D14
voice = np.concatenate(parts)
voice = np.clip(voice * 0.95, -1, 1)
w = wave.open(str(AUD / "voice.wav"), "wb")
w.setnchannels(1); w.setsampwidth(2); w.setframerate(SR)
w.writeframes((voice * 32767).astype(np.int16).tobytes()); w.close()
json.dump(dict(dur=len(voice) / SR, items=tl), open(AUD / "timeline.json", "w", encoding="utf-8"), ensure_ascii=False, indent=1)
print("total", round(len(voice) / SR, 1), "s;", sum(1 for t in tl if t["type"] == "block" and t["placeholder"]), "placeholder blocks")
for t in tl:
    if t["type"] == "block":
        print(t["id"], round(t["t0"], 1), round(t["t1"], 1), "PH" if t["placeholder"] else "", [round(x["t1"] - x["t0"], 1) for x in t["turns"]])



