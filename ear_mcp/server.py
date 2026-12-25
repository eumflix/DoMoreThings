"""귀 MCP: 소리 파일을 PC 안에서 분석해 짧은 요약과 자세한 파일로 돌려준다. 원본은 읽기만 하고, 밖으로 보내지 않는다."""
import csv, os, re, sys, threading, time, uuid
from pathlib import Path
from typing import Literal

ROOT = Path(__file__).parent
sys.path.insert(0, str(ROOT))
os.environ.setdefault("HF_HUB_OFFLINE", "1")
from mcp.server.mcpserver import MCPServer  # noqa: E402

OUT = ROOT / "out"
mcp = MCPServer("ear", instructions="""소리 파일(mp3·wav·m4a·mp4 등)을 실제로 분석하는 도구. 크레딧 0, PC 안에서만 처리.
음악·음성의 빠르기, 조성, 셈여림, 격한 순간, 박자, 음높이·음정, 연주 비교, 받아쓰기·자막 시각이 필요하면 쓴다.
- path 에는 PC 의 파일 경로나 유튜브 영상 주소를 그대로 넣는다. 유튜브는 소리만 임시로 받고 하루 뒤 지운다 (영상 저장용이 아님).
- 처음이면 listen, 연출 시점은 moments, 박자 맞춤은 beats, 음이름·음정·억양은 pitch, 두 연주는 compare, 말·자막은 transcribe.
- 결과의 '믿을 만한 정도'를 사용자에게 그대로 전한다. 낮음이면 사실처럼 말하지 않는다. 소리를 숫자로 잰 것이지 감상한 것이 아니다.
- pitch 는 한 번에 한 음인 소리(독창·독주·말)용. 합주·반주가 있으면 틀릴 수 있다고 알린다.
- 대본이 있으면 transcribe 의 script 에 넣는다 (시각과 글자 모두 정확해짐). 자막 글자는 받아쓰기 말고 대본을 쓴다.
- 자세한 값은 결과에 적힌 파일에 있다. 필요할 때만 일부를 읽는다.""")
JOBS = {}; LOCK = threading.Lock()


def job(fn, *paths, wait=50):
    i = uuid.uuid4().hex[:6]; J = JOBS[i] = dict(t=time.time(), out=None, ev=threading.Event())
    def go():
        try:
            with LOCK:
                from ear.youtube import local
                J["out"] = fn(*[local(p) for p in paths])
        except Exception as e: J["out"] = f"[실패] {e}"
        J["ev"].set()
    threading.Thread(target=go, daemon=True).start(); return status(i, wait)


def status(i, wait=50):
    J = JOBS.get(i)
    if not J: return "그런 작업이 없습니다 (서버가 다시 켜졌으면 다시 요청하세요)."
    return J["out"] if J["ev"].wait(min(55, max(0, wait))) else f"분석 중 ({time.time() - J['t']:.0f}초 지남). 다른 일을 하다가 ear_status('{i}') 로 확인."


def dest(path, tag, ext):
    OUT.mkdir(exist_ok=True); return OUT / f"{re.sub(r'[^0-9A-Za-z가-힣_-]+', '_', Path(path).stem)[:40]}_{tag}_{time.strftime('%m%d_%H%M%S')}.{ext}"


def table(path, tag, head, rows):
    f = dest(path, tag, "csv")
    with open(f, "w", newline="", encoding="utf-8-sig") as h: w = csv.writer(h); w.writerow(head); w.writerows(rows)
    return f


def plt():
    import matplotlib; matplotlib.use("Agg"); import matplotlib.pyplot as p
    p.rcParams.update({"font.family": "Malgun Gothic", "axes.unicode_minus": False}); return p


def ts(t): return f"{int(t // 60)}:{t % 60:04.1f}"


@mcp.tool()
def listen(path: str, start: float = 0, duration: float = 0) -> str:
    """소리 파일 훑어 듣기: 길이, 빠르기, 조성(추정), 셈여림 흐름. duration=0 이면 끝까지."""
    def f(path):
        from ear import music
        o = music.overview(path, start, duration or None)
        s = "\n".join(f"  {ts(a)}~{ts(b)} {'■' * max(1, min(10, round(5 + v / 2)))} {v:+.0f}dB" for a, b, v in o["sections"])
        return (f"{Path(path).name}: {ts(o['dur'])}\n빠르기 약 {o['bpm']:.0f} BPM (믿을 만한 정도 {o['bpm_conf']}, 절반·두 배로 셀 수도 있음)\n"
                f"조성 {o['key']} (추정, {o['key_conf']}; 다음 후보 {o['key2']})\n셈여림 폭 {o['range_db']:.0f}dB, 가장 큰 곳 {ts(o['peak'])}\n흐름(보통 크기 대비):\n{s}\n말만 있는 파일이면 빠르기·조성은 무시.")
    return job(f, path)


@mcp.tool()
def moments(path: str, count: int = 8, start: float = 0, duration: float = 0) -> str:
    """격한 순간·갑자기 커지거나 잦아드는 순간의 시각 (번개, 장면 전환, 카메라 연출 시점용)."""
    def f(path):
        from ear import music
        return "\n".join(f"{t:.2f}초 ({ts(t)}) {k} {v:+.0f}dB" for t, k, v in music.moments(path, start, duration or None, max(1, min(30, count)))) or "뚜렷한 변화가 없습니다."
    return job(f, path)


@mcp.tool()
def beats(path: str, start: float = 0, duration: float = 0) -> str:
    """박마다의 시각 (인형 움직임·컷을 박자에 맞출 때). 자유로운 빠르기의 노래에서는 믿기 어렵다."""
    def f(path):
        from ear import audio, music
        bpm, b, cv, c = music.beats(audio.load(path, music.SR, start, duration or None), start)
        if not b: return "박자를 찾지 못했습니다."
        g = table(path, "beats", ["초"], [[v] for v in b])
        return f"약 {bpm:.0f} BPM, 박 {len(b)}개, 믿을 만한 정도 {c} (박 간격 흔들림 {cv:.0%})\n처음 16박: {b[:16]}\n전체: {g}"
    return job(f, path)


@mcp.tool()
def pitch(path: str, start: float = 0, duration: float = 0, reference_hz: float = 440) -> str:
    """음높이·음정: 음이름, 시각, 길이, 음정 오차(센트), 떨림. 독창·독주·말소리용. 표와 그래프 저장. 한 번에 5분까지."""
    def f(path):
        from ear import audio, music
        import numpy as np
        d = duration or len(audio.load(path, 8000, start)) / 8000
        if d > 300: return "[안내] 5분이 넘습니다. start 와 duration 으로 나눠 주세요."
        r = music.pitch(path, start, d); N = r["notes"]
        if not N: return "뚜렷한 음높이가 없습니다."
        if reference_hz != 440:
            sh = 12 * np.log2(440 / reference_hz)
            for n in N: v = n["midi"] + n["cents"] / 100 + sh; n.update(midi=int(round(v)), name=music.name(v), cents=int(round((v - round(v)) * 100)))
        g = table(path, "pitch", ["시작초", "길이초", "음", "MIDI", "센트", "떨림폭센트"], [[n["t"], n["dur"], n["name"], n["midi"], n["cents"], n["wobble"]] for n in N])
        p = plt(); fig, ax = p.subplots(figsize=(14, 5)); ax.plot(r["t"], r["midi"], lw=1.2, color="#8a3ffc")
        ax.set_yticks(range(min(n["midi"] for n in N) - 1, max(n["midi"] for n in N) + 2)); ax.set_yticklabels([music.name(m) for m in ax.get_yticks()], fontsize=8)
        ax.grid(alpha=.3); ax.set_xlabel("초"); ax.set_title(f"{Path(path).name} 음높이"); im = dest(path, "pitch", "png"); fig.savefig(im, dpi=110, bbox_inches="tight"); p.close(fig)
        L = [n for n in N if n["dur"] >= .15] or N; hi = max(L, key=lambda n: n["midi"]); lo = min(L, key=lambda n: n["midi"]); c = [n["cents"] for n in L]
        off = sorted(L, key=lambda n: -abs(n["cents"]))[:5]
        return (f"음 {len(N)}개, 음높이가 잡힌 비율 {r['voiced']:.0%}" + (" → 여러 소리가 섞였거나 말·타악기일 수 있어 믿기 어려움" if r["voiced"] < .7 else "") +
                f"\n최고음 {hi['name']} {hi['t']}초 / 최저음 {lo['name']} {lo['t']}초\n음정: 전체 치우침 {np.median(c):+.0f}센트, 평균 벗어남 {np.mean(np.abs(c)):.0f}센트 (100센트=반음)\n"
                f"가장 벗어난 음: " + ", ".join(f"{n['t']}초 {n['name']} {n['cents']:+d}" for n in off) +
                "\n처음 24음: " + " ".join(n["name"] for n in N[:24]) + f"\n표: {g}\n그래프: {im}")
    return job(f, path)


@mcp.tool()
def compare(path_a: str, path_b: str, label_a: str = "A", label_b: str = "B") -> str:
    """같은 곡의 두 연주 비교: 어디서 누가 빠르고 큰지. 그래프 저장. 15분 이하."""
    def f(path_a, path_b):
        from ear import music
        import numpy as np
        r = music.compare(path_a, path_b)
        if not len(r["t"]): return "너무 짧아 비교하지 못했습니다."
        p = plt(); fig, ax = p.subplots(2, 1, figsize=(13, 7), sharex=True); ax[0].plot(r["t"], r["ratio"], color="#8a3ffc"); ax[0].axhline(1, color="gray", lw=.8)
        ax[0].set_ylabel(f"{label_b} 빠르기 / {label_a}"); ax[1].plot(r["t"], r["la"], label=label_a); ax[1].plot(r["t"], r["lb"], label=label_b); ax[1].legend(); ax[1].set_ylabel("크기(dB, 각자 보통 대비)"); ax[1].set_xlabel(f"{label_a} 기준 초")
        im = dest(path_a, "compare", "png"); fig.savefig(im, dpi=110, bbox_inches="tight"); p.close(fig)
        g = table(path_a, "compare", [f"{label_a}초", f"{label_b}초", "빠르기비", f"{label_a}dB", f"{label_b}dB"], np.round(np.c_[r["t"], r["tb"], r["ratio"], r["la"], r["lb"]], 2).tolist())
        i, j = int(np.argmax(r["ratio"])), int(np.argmin(r["ratio"])); warn = "\n[주의] 서로 다른 곡이거나 편곡이 많이 달라 보입니다. 결과를 믿지 마세요." if r["cost"] > .25 else ""
        return (f"길이 {label_a} {ts(r['dur'][0])}, {label_b} {ts(r['dur'][1])}\n{label_b} 가 가장 빠른 곳: {label_a} 기준 {ts(r['t'][i])} ({r['ratio'][i]:.2f}배) / 가장 느린 곳: {ts(r['t'][j])} ({r['ratio'][j]:.2f}배)"
                f"{warn}\n그래프: {im}\n표: {g}")
    return job(f, path_a, path_b)


@mcp.tool()
def transcribe(path: str, script: str = "", start: float = 0, duration: float = 0, language: str = "ko") -> str:
    """말 받아 적기와 시각. script 에 대본을 한 줄씩 넣으면 줄마다 시작·끝을 찾는다. SRT 자막 저장. 녹음 길이의 절반쯤 걸림."""
    def f(path):
        from ear import speech
        drop = []; W = speech.words(path, start, duration or None, language, drop)
        if not W: return "말소리를 찾지 못했습니다."
        lines = [l.strip() for l in script.splitlines() if l.strip()]; miss = []
        if lines:
            M = speech.match_script(W, lines); cue = [(m[0], m[1], l, m[2]) for m, l in zip(M, lines) if m]; miss = [l for m, l in zip(M, lines) if not m]
        else:
            cue, c = [], []
            for k, w in enumerate(W):
                c.append(w); nx = W[k + 1][0] - w[1] if k + 1 < len(W) else 9
                if nx > .6 or re.search(r"[.!?…]$", w[2]) or sum(len(z[2]) + 1 for z in c) > 38: cue.append((c[0][0], c[-1][1], " ".join(z[2] for z in c), 1)); c = []
        st = lambda t: f"{int(t // 3600):02}:{int(t // 60 % 60):02}:{int(t % 60):02},{int(round(t % 1 * 1000)) % 1000:03}"
        g = dest(path, "자막", "srt"); g.write_text("\n".join(f"{i}\n{st(a)} --> {st(b)}\n{l}\n" for i, (a, b, l, _) in enumerate(cue, 1)), encoding="utf-8")
        show = "\n".join(f"{a:.2f}~{b:.2f} {l}" + (f"  (일치 {q:.0%}, 확인 필요)" if q < .8 else "") for a, b, l, q in cue[:40])
        return (show + (f"\n… 모두 {len(cue)}줄" if len(cue) > 40 else "") + (f"\n대본에 있지만 못 찾은 줄: {miss}" if miss else "") +
                (f"\n지어낸 말로 보여 뺀 것: {drop}" if drop else "") + f"\n자막 파일: {g}")
    return job(f, path)


@mcp.tool()
def ear_status(job_id: str, wait_seconds: int = 50) -> str:
    """오래 걸리는 분석의 결과 확인 (최대 55초 기다림)."""
    return status(job_id, wait_seconds)


if __name__ == "__main__":
    mcp.run()
