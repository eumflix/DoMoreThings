#!/usr/bin/env python3
"""참고 구현 + 시험용: '렌더 계약'을 지키는 가장 작은 쇼 코드. 표준 라이브러리 + ffmpeg 만 씀.

그림(인형)은 그리지 않고, 장면별 색 배경 + 인물 이름 + 자막만 올린다. 실제 작품의 make_show.py 는
이 파일의 *명령줄 규칙과 시간 계산*(--range / --aspect / --part / --end-card, 영상 시각 = 음성 시각 + 0.9초)을
그대로 따르고, 화면 그리기만 인형·배경 코드로 바꾸면 된다.

  python mini_make_show.py demo-audio [--dir 폴더]        음성 대신 쓸 '삑삑' 소리 + timing.json 만들기 (음성 없이 시험할 때)
  python mini_make_show.py render [draft] [--dir 폴더] [--range T0 T1] [--aspect 9:16|16:9] [--out 파일]
                                  [--part 1/3] [--title 문구] [--end-card 문구]
폴더 안에 script.json, timing.json, voice.wav 가 있어야 한다.
"""
import argparse
import json
import os
import shutil
import subprocess
import sys
import tempfile

OFF, TAIL = 0.9, 1.1
PALETTE = ["0x2b3a55", "0x4a2f4f", "0x2f4f43", "0x55402b", "0x2b4f55", "0x4f2f2f"]
PART_TAG = {"prologue": "막 열리기 전", "epilogue": "막 닫힌 뒤"}
FONTS = ["C:/Windows/Fonts/malgunbd.ttf", "C:/Windows/Fonts/malgun.ttf",
         "/usr/share/fonts/truetype/nanum/NanumGothicBold.ttf", "/System/Library/Fonts/AppleSDGothicNeo.ttc"]


def font():
    for f in FONTS:
        if os.path.exists(f):
            return f
    return None


def esc_path(p):
    return p.replace("\\", "/").replace(":", "\\:")


def wrap(text, n):
    out, cur = [], ""
    for ch in text:
        cur += ch
        if len(cur) >= n and ch in " ,.?!…":
            out.append(cur.strip())
            cur = ""
        elif len(cur) >= n + 6:
            out.append(cur.strip())
            cur = ""
    if cur.strip():
        out.append(cur.strip())
    return "\n".join(out)


def load(d):
    with open(os.path.join(d, "script.json"), encoding="utf-8") as f:
        sc = json.load(f)
    with open(os.path.join(d, "timing.json"), encoding="utf-8") as f:
        tm = json.load(f)
    return sc, tm


def demo_audio(d):
    sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "scripts"))
    import script_plan
    sc, _ = None, None
    with open(os.path.join(d, "script.json"), encoding="utf-8") as f:
        sc = json.load(f)
    t, segs = 0.0, []
    for ln in script_plan.flat_lines(sc):
        dur = max(0.8, ln["est"] - script_plan.LINE_PAUSE)
        segs.append([round(t, 2), round(t + dur, 2), ln["who"]])
        t += dur + 0.6
    total = round(t, 2)
    gate = "+".join(f"between(t\\,{a}\\,{b})" for a, b, _ in segs)
    expr = f"0.25*sin(2*PI*(200+60*mod(floor(t*2)\\,3))*t)*({gate})"
    subprocess.run(["ffmpeg", "-y", "-loglevel", "error", "-f", "lavfi", "-i", f"aevalsrc=exprs={expr}:s=44100:d={total}",
                    "-ac", "1", os.path.join(d, "voice.wav")], check=True)
    with open(os.path.join(d, "timing.json"), "w", encoding="utf-8") as f:
        json.dump({"dur": total, "segs": segs}, f, ensure_ascii=False)
    print(f"데모 음성 {total}초, 대사 {len(segs)}줄 → voice.wav, timing.json")


def render(a):
    sc, tm = load(a.dir)
    total = tm["dur"] + OFF + TAIL
    t0, t1 = (a.range if a.range else (0.0, total))
    t1 = min(t1, total)
    D = round(t1 - t0, 3)
    vertical = a.aspect == "9:16"
    W, H = (720, 1280) if vertical else (1280, 720)
    if a.draft:
        W, H = W // 2, H // 2
    sub_size = int((W if vertical else H) * (0.058 if vertical else 0.062))
    small = int(sub_size * 0.62)
    wrap_n = 13 if vertical else 24
    chars = {c["id"]: c for c in sc.get("characters", [])}
    scenes_by_line = [(s, ln) for s in sc["scenes"] for ln in s["lines"]]
    tmp = tempfile.mkdtemp(prefix="mini_show_")
    ff = font()
    fontopt = f":fontfile='{esc_path(ff)}'" if ff else ""
    filters, n = [], [0]

    def text(content, size, y, color="white", enable=None, box=True):
        n[0] += 1
        name = f"t{n[0]}.txt"
        with open(os.path.join(tmp, name), "w", encoding="utf-8", newline="") as f:
            f.write(content)
        s = (f"drawtext=textfile={name}:expansion=none{fontopt}:fontsize={size}:fontcolor={color}:x=(w-text_w)/2:y={y}"
             f":line_spacing=8" + (":box=1:boxcolor=black@0.45:boxborderw=14" if box else ""))
        if enable:
            s += f":enable='between(t,{enable[0]:.3f},{enable[1]:.3f})'"
        filters.append(s)

    # 장면 배경색 (장면이 시작되는 첫 대사 ~ 끝나는 마지막 대사)
    k = 0
    for si, s in enumerate(sc["scenes"]):
        first, last = k, k + len(s["lines"]) - 1
        k += len(s["lines"])
        a0 = tm["segs"][first][0] + OFF - 0.4 - t0 if first else -1
        a1 = tm["segs"][last][1] + OFF + 0.4 - t0 if last < len(tm["segs"]) - 1 else D + 1
        filters.append(f"drawbox=x=0:y=0:w=iw:h=ih:color={PALETTE[si % len(PALETTE)]}:t=fill:enable='between(t,{a0:.3f},{a1:.3f})'")
        if a1 > 0 and a0 < D:
            tag = f" [{PART_TAG[s['part']]}]" if s.get("part") in PART_TAG else ""
            text(f"{s['id']} · {s.get('place', '')}{tag}", small, int(H * 0.09 if vertical else H * 0.06), "white@0.8",
                 (max(0, a0), min(D, a1)), box=False)
    if a.part:
        text(f"{a.part}편  {a.title or ''}".strip(), int(sub_size * 1.0), int(H * 0.035), "yellow", (0, D), box=False)
    elif a.title:
        text(a.title, int(sub_size * 1.0), int(H * 0.035), "yellow", (0, D), box=False)
    # 자막
    for (s, ln), (st, en, _w) in zip(scenes_by_line, tm["segs"]):
        a0, a1 = st + OFF - 0.05 - t0, en + OFF + 0.25 - t0
        if a1 <= 0 or a0 >= D:
            continue
        name = chars.get(ln["who"], {}).get("name", ln["who"])
        text(name, small, int(H * 0.52), "0xffd27f", (max(0, a0), min(D, a1)), box=False)
        text(wrap(ln["text"], wrap_n), sub_size, int(H * 0.58), "white", (max(0, a0), min(D, a1)))
    if a.end_card:
        text(wrap(a.end_card, wrap_n), int(sub_size * 1.1), int(H * 0.26), "yellow", (max(0, D - 2.2), D))
    vf = ",".join(filters + ["format=yuv420p"])
    ms = int(OFF * 1000)
    af = f"adelay={ms}|{ms},atrim=start={t0:.3f}:duration={D:.3f},asetpts=PTS-STARTPTS,apad=whole_dur={D:.3f}"
    voice = os.path.abspath(os.path.join(a.dir, "voice.wav"))
    out = os.path.abspath(a.out)
    os.makedirs(os.path.dirname(out) or ".", exist_ok=True)
    cmd = ["ffmpeg", "-y", "-loglevel", "error", "-f", "lavfi", "-i", f"color=c=0x202838:s={W}x{H}:r=30:d={D}",
           "-i", voice, "-vf", vf, "-af", af, "-t", f"{D}", "-c:v", "libx264", "-crf", "30" if a.draft else "21",
           "-preset", "veryfast", "-c:a", "aac", "-b:a", "96k", "-movflags", "+faststart", out]
    try:
        r = subprocess.run(cmd, cwd=tmp, capture_output=True, text=True, encoding="utf-8", errors="replace")
    finally:
        pass
    shutil.rmtree(tmp, ignore_errors=True)
    if r.returncode != 0:
        print(r.stderr[-600:], file=sys.stderr)
        return r.returncode
    print(f"{out}  {W}x{H}  {D:.1f}초")
    return 0


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("cmd", choices=["demo-audio", "render"])
    ap.add_argument("draft", nargs="?", choices=["draft"])
    ap.add_argument("--dir", default=".")
    ap.add_argument("--range", nargs=2, type=float)
    ap.add_argument("--aspect", choices=["9:16", "16:9"], default="16:9")
    ap.add_argument("--out", default="out.mp4")
    ap.add_argument("--part", default="")
    ap.add_argument("--title", default="")
    ap.add_argument("--end-card", dest="end_card", default="")
    a = ap.parse_args(argv)
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8")
    if not shutil.which("ffmpeg"):
        print("ffmpeg 가 필요합니다", file=sys.stderr)
        return 2
    if a.cmd == "demo-audio":
        demo_audio(a.dir)
        return 0
    return render(a)


if __name__ == "__main__":
    sys.exit(main())
