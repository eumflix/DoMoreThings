"""말 받아 적기: 글자는 Whisper, 시각은 실제 소리의 시작·끝."""
import difflib, pathlib, re
from functools import lru_cache
from .audio import load, sounding

SR = 16000
MODEL = pathlib.Path(__file__).parents[1] / "models" / "faster-whisper-medium"


# Whisper 가 말이 없는 곳에서 지어내는 단골 문장
FAKE = re.compile(r"^(다음 (영상|시간)에[서]? 만나요|(시청|구독).{0,14}감사합니다|구독과 좋아요.*|한글 ?자막.*|자막.{0,10}(제공|제작).*|MBC 뉴스.*)[.!~ ]*$")


@lru_cache(1)
def model():
    from faster_whisper import WhisperModel
    return WhisperModel(str(MODEL), device="cpu", compute_type="int8", cpu_threads=6)


def chunks(reg, limit=26.0):
    """말구간을 limit 초 이하 덩어리로 묶는다. 넘치면 뒤쪽 절반에서 가장 긴 쉼에서 자른다."""
    out, i = [], 0
    while i < len(reg):
        j = i
        while j + 1 < len(reg) and reg[j + 1][1] - reg[i][0] <= limit:
            j += 1
        if j + 1 < len(reg) and j > i:
            c = [k for k in range(i, j + 1) if reg[k][1] - reg[i][0] >= limit * .4] or [j]
            j = max(c, key=lambda k: reg[k + 1][0] - reg[k][1])
        out.append((reg[i][0], reg[j][1])); i = j + 1
    return out


def snap(words, reg, tol=1.3):
    """쉼마다 가장 알맞은 단어 사이를 골라 시각을 실제 소리에 맞춘다 (순서 유지)."""
    if not words or not reg:
        return words
    w = [list(x) for x in words]
    gaps = [(a[1], b[0]) for a, b in zip(reg, reg[1:]) if w[0][0] - tol < a[1] and b[0] < w[-1][1] + tol]
    nb = len(w) - 1; INF = 1e9
    def cost(g, k):
        t = (w[k][1] + w[k + 1][0]) / 2
        d = max(0, gaps[g][0] - t, t - gaps[g][1])
        if d > tol: return INF
        return d + (0 if re.search(r"[.!?…]$", w[k][2]) else .25 if w[k][2].endswith(",") else .5) - (gaps[g][1] - gaps[g][0]) * .3
    # best[g][k]: 쉼 g 까지 보고 단어 사이 k 까지 썼을 때의 최소 비용. 못 맞추는 쉼은 건너뜀(비용 .9)
    best = [[0.0] * (nb + 1)]; back = []
    for g in range(len(gaps)):
        row, bk = [best[-1][0] + .9], [0]
        for k in range(1, nb + 1):
            o = [(best[-1][k] + .9, 0), (row[k - 1], 1), (best[-1][k - 1] + cost(g, k - 1), 2)]
            v, m = min(o); row.append(v); bk.append(m)
        best.append(row); back.append(bk)
    g, k = len(gaps), nb
    while g:
        m = back[g - 1][k]
        if m == 0: g -= 1
        elif m == 1: k -= 1
        else:
            w[k - 1][1], w[k][0] = gaps[g - 1]; g -= 1; k -= 1
    w[0][0] = min((r[0] for r in reg), key=lambda t: abs(t - w[0][0]))
    w[-1][1] = min((r[1] for r in reg), key=lambda t: abs(t - w[-1][1]))
    for i, x in enumerate(w):
        x[1] = max(x[1], x[0] + .02)
        if i + 1 < len(w) and w[i + 1][0] < x[0]: w[i + 1][0] = x[1]
    return [tuple(x) for x in w]


def words(path, start=0.0, dur=None, language="ko", dropped=None):
    x = load(path, SR, start, dur); reg = sounding(x, SR); W = []
    for a, b in chunks(reg):
        a0 = max(0, a - .2); y = x[int(a0 * SR):int((b + .3) * SR)]
        s, _ = model().transcribe(y, language=language, word_timestamps=True, beam_size=5,
                                  condition_on_previous_text=False)
        s = list(s)
        for z in s:
            if FAKE.match(z.text.strip()) and dropped is not None: dropped.append((round(z.start + a0 + start, 1), z.text.strip()))
        s = [z for z in s if not FAKE.match(z.text.strip())]
        ws = [(q.start + a0, q.end + a0, q.word.strip()) for z in s for q in z.words]
        W += snap(ws, [r for r in reg if a - .01 <= r[0] and r[1] <= b + .01])
    return [(round(float(p) + start, 2), round(float(q) + start, 2), t) for p, q, t in W]


def match_script(W, lines):
    """대본 줄마다 (시작, 끝, 일치율). 인식이 조금 틀려도 글자 순서로 맞춘다."""
    n = lambda s: re.sub(r"[\W_]", "", s)
    hs = [(c, i) for i, w in enumerate(W) for c in n(w[2])]
    ls = [(c, i) for i, l in enumerate(lines) for c in n(l)]
    hit = [[] for _ in lines]
    for a, b, k in difflib.SequenceMatcher(None, [c for c, _ in ls], [c for c, _ in hs], autojunk=False).get_matching_blocks():
        for d in range(k): hit[ls[a + d][1]].append(hs[b + d][1])
    return [(W[min(h)][0], W[max(h)][1], round(len(h) / max(1, len(n(l))), 2)) if len(h) >= .4 * len(n(l)) else None
            for h, l in zip(hit, lines)]
