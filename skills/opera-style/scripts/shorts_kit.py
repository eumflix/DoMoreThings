"""쇼츠(세로 9:16) + 구간(--range) 렌더 공통 도구. 예제 make_show.py 들이 가져다 쓴다.

왜 필요한가: 인형극 영상 코드는 1280x720 가로 무대를 한 장씩 그린다. 세로 쇼츠는 같은 무대를 **가상 카메라(9:16 창)로 비춰**
만든다 — 말하는 인물을 따라 창이 좌우로 부드럽게 움직이고(컷인), 자막은 가로 자막을 잘라 쓰지 않고 **세로용 큰 자막**을 따로 올린다.
그래서 쇼 코드의 frame(t) 는 `frame(t, subs=True)` 로 자막을 끌 수 있어야 한다.

쇼 코드가 하는 일(예제 3개에 이미 적용):
    import shorts_kit as kit
    opts = kit.parse(sys.argv[1:])
    ... kit.run(opts, frame_fn=frame, T=T, W=W, H=H, FPS=FPS, voice=VOICE, audio_delay=OFF,
               focus_fn=focus, sub_fn=sub_for, default_out=ROOT / "x.mp4")

명령줄 (render_dual.py 가 부르는 '렌더 계약'):
    python make_show.py render [draft] --range T0 T1 --aspect 9:16|16:9 --out FILE [--part 1/8] [--title 문구] [--end-card 문구]
    python make_show.py test [draft] --aspect 9:16 [시각 …]        세로 미리보기 프레임 + preview/grid_v.jpg
시각 T0 T1 은 영상 시각(초). draft 는 저화질(가로 640x360, 세로 360x640).
세로 최종본은 가로 1280x720 무대의 405x720 창을 720x1280 으로 키운 것이라 가로본보다 약간 부드럽다 (한계: SKILL.md 참고).
"""
import argparse
import functools
import math
import os
import pathlib
import subprocess
import sys

import cv2
import numpy as np
from PIL import Image, ImageDraw, ImageFont

HERE = pathlib.Path(__file__).resolve().parent
FONT_CANDIDATES = [HERE.parent / "fonts" / "NanumBarunpenB.ttf", "C:/Windows/Fonts/NanumBarunpenB.ttf",
                   "C:/Windows/Fonts/malgunbd.ttf", "/usr/share/fonts/truetype/nanum/NanumGothicBold.ttf"]


AV_RATIO = 0.10   # 세로 자막 아바타 높이 = 화면 높이의 이 비율 (절대 px 아님: 해상도가 달라도 같은 모습, 자막 줄 수가 바뀌어도 크기 고정)
AV_OVERLAP = 0.12 # 아바타 아래쪽 이 비율만 자막 띠 '앞'에서 띠 위로 살짝 걸친다(띠 뒤로 숨기지 않음)
SUB_Y = 0.66   # 세로 자막 띠 위치(화면 높이 비율). 인물 몸통을 가리면 쇼 코드가 kit.SUB_Y = 0.74 처럼 내린다(맨 아래 15%는 비워 둠)


class Opts:
    mode = "test"
    draft = False
    range = None
    aspect = "16:9"
    out = None
    part = ""
    title = ""
    end_card = ""
    rest = ()


def parse(argv):
    """`render [draft] --range … --aspect … --out …` / `test [draft] --aspect 9:16 시각…`. 모르는 값은 rest 로 남긴다."""
    ap = argparse.ArgumentParser(add_help=False)
    ap.add_argument("mode", nargs="?", default="test")
    ap.add_argument("--range", nargs=2, type=float)
    ap.add_argument("--aspect", choices=["9:16", "16:9"], default="16:9")
    ap.add_argument("--out")
    ap.add_argument("--part", default="")
    ap.add_argument("--title", default="")
    ap.add_argument("--end-card", dest="end_card", default="")
    a, rest = ap.parse_known_args(argv)
    o = Opts()
    o.mode, o.range, o.aspect, o.out, o.part, o.title, o.end_card = a.mode, a.range, a.aspect, a.out, a.part, a.title, a.end_card
    o.draft = "draft" in rest or os.environ.get("DRAFT") == "1"
    o.rest = tuple(x for x in rest if x != "draft")
    return o


def wants(o, T):
    """kit 으로 그려야 하는가: 세로이거나, 전체가 아닌 구간이거나. (가로 전체는 쇼 코드의 원래 경로를 쓴다)"""
    if o.aspect == "9:16":
        return True
    if o.range and (o.range[0] > 0.05 or o.range[1] < T - 0.05):
        return True
    return False


def font(size):
    for f in FONT_CANDIDATES:
        if os.path.exists(str(f)):
            return ImageFont.truetype(str(f), size)
    return ImageFont.load_default()


def smooth(fn, t, tau=0.4, span=1.4, step=0.1):
    """fn(t) 를 지난 span 초 동안 지수 가중 평균 — 장면이 바뀔 때 카메라가 부드럽게 따라간다 (상태 없음 → 어느 시각에서 시작해도 같다)."""
    num = den = 0.0
    k = 0.0
    while k <= span + 1e-9:
        w = math.exp(-k / tau)
        num += w * fn(max(0.0, t - k))
        den += w
        k += step
    return num / den


def ease_focus(t, targets, lead=1.0, dur=1.3):
    """세로 카메라 가운데 x 를 '말하기 전에 미리, 천천히(S자)' 옮긴다 — 화자가 바뀔 때 휙 튀는 버벅임 방지.
    targets: [(그 화자 말이 시작되는 영상 시각, cx), ...] 시간순. 새 화자 말 시작 lead 초 전부터 dur 초에 걸쳐 다음 cx 로 이동.
    (kit.smooth 는 계단 모양 목표를 따라가면 순간 속도가 매우 커서 — 시험에서 최대 1850px/s — 화자 전환이 버벅였다. 이 함수는 283px/s 로 내려갔다)
    focus(t) 안에서:  return kit.ease_focus(t, [(SEGS[i][0] + OFF, FOCUS_X[i]) for i in range(len(SEGS))])"""
    x = float(targets[0][1])
    for (_, c0), (ts, c1) in zip(targets, targets[1:]):
        if c1 == c0:
            continue
        u = min(1.0, max(0.0, (t - (ts - lead)) / dur))
        x += (c1 - c0) * u * u * (3 - 2 * u)
    return x


def crop_window(cx, zoom, W, H):
    hc = H / max(1.0, zoom)
    wc = hc * 9 / 16
    x0 = min(max(cx - wc / 2, 0), W - wc)
    y0 = (H - hc) / 2
    return int(round(x0)), int(round(y0)), int(round(wc)), int(round(hc))


def vertical(img, cx, zoom, ow, oh):
    H, W = img.shape[:2]
    x0, y0, wc, hc = crop_window(cx, zoom, W, H)
    part = img[y0:y0 + hc, x0:x0 + wc]
    interp = cv2.INTER_AREA if ow < wc else cv2.INTER_CUBIC
    return cv2.resize(part, (ow, oh), interpolation=interp)


# ---------------------------------------------------------------- 세로 오버레이 (캐시)
def _blend(frame, layer, y0, alpha=1.0):
    h = layer.shape[0]
    roi = frame[y0:y0 + h]
    a = layer[..., 3:4] / 255.0 * alpha
    roi[:] = (roi * (1 - a) + layer[..., :3][..., ::-1] * a).astype(np.uint8)


def _wrap(text, f, maxw, d):
    """띄어쓰기에서 줄을 바꾼다 (한 단어가 한 줄보다 길 때만 글자 단위로 끊음)."""
    lines, cur = [], ""
    for word in text.split():
        trial = (cur + " " + word).strip()
        if d.textlength(trial, font=f) <= maxw:
            cur = trial
            continue
        if cur:
            lines.append(cur)
            cur = ""
        while d.textlength(word, font=f) > maxw:
            i = len(word)
            while i > 1 and d.textlength(word[:i], font=f) > maxw:
                i -= 1
            lines.append(word[:i])
            word = word[i:]
        cur = word
    if cur:
        lines.append(cur)
    return lines


@functools.lru_cache(maxsize=256)
def sub_layer(name, color, text, ow):
    """세로 자막: 화면 아래 1/3 의 둥근 띠 (이름 칩 + 큰 글자, 줄바꿈). 아바타는 compose_vertical 이 띠 왼쪽 위에 따로 올린다."""
    size = int(ow * 0.062)
    f, fs = font(size), font(int(size * 0.62))
    d0 = ImageDraw.Draw(Image.new("RGB", (4, 4)))
    lines = _wrap(text, f, ow - 120, d0)
    lh = int(size * 1.28)
    bh = lh * len(lines) + 34 + (int(size * 0.8) if name else 0)
    img = Image.new("RGBA", (ow, bh + 8), (0, 0, 0, 0))
    d = ImageDraw.Draw(img)
    d.rounded_rectangle((28, 4, ow - 28, bh + 4), 26, fill=(18, 12, 12, 190))
    y = 18
    if name:
        d.text((52, y), name, font=fs, fill=tuple(color) + (255,), stroke_width=2, stroke_fill=(20, 10, 10, 255))
        y += int(size * 0.8)
    for ln in lines:
        d.text((ow / 2, y), ln, font=f, fill=(255, 250, 235, 255), anchor="ma", stroke_width=3, stroke_fill=(25, 12, 12, 255))
        y += lh
    return np.array(img).astype(np.float32)


@functools.lru_cache(maxsize=16)
def head_layer(part, title, ow, oh):
    """맨 위 8% 안: 편 배지 + 제목."""
    img = Image.new("RGBA", (ow, int(oh * 0.11)), (0, 0, 0, 0))
    d = ImageDraw.Draw(img)
    g = Image.new("L", img.size, 0)
    gd = ImageDraw.Draw(g)
    for y in range(img.size[1]):
        gd.line((0, y, ow, y), fill=int(150 * (1 - y / img.size[1])))
    img.putalpha(g)
    size = int(ow * 0.052)
    f = font(size)
    y = int(oh * 0.014)
    if part:
        d.rounded_rectangle((24, y, 24 + d.textlength(part + "편", font=f) + 28, y + size + 14), 16, fill=(250, 200, 60, 255))
        d.text((38, y + 5), part + "편", font=f, fill=(40, 25, 5, 255))
    if title:
        x = 24 + (d.textlength(part + "편", font=f) + 28 + 16 if part else 0)
        d.text((x, y + 5), title, font=f, fill=(255, 245, 210, 255), stroke_width=3, stroke_fill=(25, 12, 12, 255))
    return np.array(img).astype(np.float32)


@functools.lru_cache(maxsize=8)
def card_layer(text, ow, oh):
    f = font(int(ow * 0.075))
    d0 = ImageDraw.Draw(Image.new("RGB", (4, 4)))
    lines = _wrap(text, f, ow - 140, d0)
    lh = int(ow * 0.1)
    bh = lh * len(lines) + 60
    img = Image.new("RGBA", (ow, bh), (0, 0, 0, 0))
    d = ImageDraw.Draw(img)
    d.rounded_rectangle((40, 0, ow - 40, bh - 6), 30, fill=(15, 10, 10, 205))
    y = 30
    for ln in lines:
        d.text((ow / 2, y), ln, font=f, fill=(255, 226, 120, 255), anchor="ma", stroke_width=3, stroke_fill=(25, 12, 12, 255))
        y += lh
    return np.array(img).astype(np.float32)


def _paste_rgba(frame, pil_img, x, y, alpha=1.0):
    """RGBA(PIL) 를 frame(BGR uint8) 의 (x, y) 에 합성 (화면 밖으로 나간 부분은 잘라냄)."""
    arr = np.array(pil_img.convert("RGBA")).astype(np.float32)
    h, w = arr.shape[:2]
    fx0, fy0 = max(0, x), max(0, y)
    fx1, fy1 = min(frame.shape[1], x + w), min(frame.shape[0], y + h)
    if fx1 <= fx0 or fy1 <= fy0:
        return
    sub = arr[fy0 - y:fy1 - y, fx0 - x:fx1 - x]
    a = sub[..., 3:4] / 255.0 * alpha
    roi = frame[fy0:fy1, fx0:fx1]
    roi[:] = (roi * (1 - a) + sub[..., :3][..., ::-1] * a).astype(np.uint8)


def compose_vertical(img, t, t0, t1, o, ow, oh, focus_fn, sub_fn, W):
    f = focus_fn(t) if focus_fn else (W / 2, 1.0)
    cx, zoom = (f, 1.0) if isinstance(f, (int, float)) else (f[0], f[1])
    out = vertical(img, cx, zoom, ow, oh)
    if o.part or o.title:
        _blend(out, head_layer(o.part, o.title, ow, oh), 0)
    sb = sub_fn(t) if sub_fn else None
    if sb:
        name, color, text, al = sb[:4]
        av = sb[4] if len(sb) > 4 else None                 # 선택: 말하는 인물의 아바타(RGBA, 머리~어깨 컷아웃)
        lay = sub_layer(name or "", tuple(color), text, ow)
        y0 = int(oh * SUB_Y)
        _blend(out, lay, y0, al)
        if av is not None:      # 띠 '위에'(앞) 그린다 — 오른쪽 위(왼쪽 위의 이름 칩을 가리지 않게), 높이는 화면 비율
            ah = int(oh * AV_RATIO)
            aw = int(av.size[0] * ah / av.size[1])
            _paste_rgba(out, av.resize((aw, ah), Image.LANCZOS), ow - aw - int(ow * 0.05), y0 - ah + int(ah * AV_OVERLAP), al)
    if o.end_card and t >= t1 - 2.3:
        lay = card_layer(o.end_card, ow, oh)
        k = min(1.0, (t - (t1 - 2.3)) / 0.3)
        _blend(out, lay, int(oh * 0.3), k)
    return out


def _fade(out, t, t0, t1, T):
    f = 1.0
    if t0 > 0.05:
        f = min(f, (t - t0) / 0.25)
    if t1 < T - 0.05:
        f = min(f, (t1 - t) / 0.3)
    f = float(min(1.0, max(0.0, f)))
    return out if f >= 0.999 else (out * f).astype(np.uint8)


def sizes(o, W, H):
    if o.aspect == "9:16":
        return (360, 640) if o.draft else (720, 1280)
    return (640, 360) if o.draft else (W, H)


def audio_args(voice, delay, T, bgm=None):
    """전체 길이 렌더용 ffmpeg 오디오 입력 인자: 음성(+ bgm_mix.wav 가 있으면 섞음)."""
    ms = int(round(delay * 1000))
    vf = (f"adelay={ms}|{ms}," if ms else "") + f"apad=whole_dur={T:.3f}"
    if bgm and pathlib.Path(bgm).exists():
        return ["-i", str(voice), "-i", str(bgm), "-filter_complex",
                f"[1:a]aformat=sample_rates=44100:channel_layouts=stereo,{vf}[v];[2:a]apad=whole_dur={T:.3f}[b];[v][b]amix=inputs=2:normalize=0:duration=first[a]",
                "-map", "0:v", "-map", "[a]"]
    return ["-i", str(voice), "-af", vf]


def run(o, *, frame_fn, T, W, H, FPS, voice, audio_delay=0.0, focus_fn=None, sub_fn=None, default_out=None, bgm=None, **_):
    """o.range(없으면 전체)를 o.aspect 로 렌더링해 mp4 로 저장. 성공 0."""
    t0, t1 = (o.range if o.range else (0.0, T))
    t1 = min(t1, T)
    D = t1 - t0
    ow, oh = sizes(o, W, H)
    out = pathlib.Path(o.out) if o.out else pathlib.Path(default_out or "out.mp4")
    out.parent.mkdir(parents=True, exist_ok=True)
    ms = int(round(audio_delay * 1000))
    af = (f"adelay={ms}|{ms}," if ms else "") + f"atrim=start={t0:.3f}:duration={D:.3f},asetpts=PTS-STARTPTS,apad=whole_dur={D:.3f}"
    venc = (["-c:v", "libx264", "-pix_fmt", "yuv420p", "-preset", "fast", "-b:v", "260k" if o.aspect == "9:16" else "190k", "-maxrate", "400k", "-bufsize", "800k"]
            if o.draft else ["-c:v", "libx264", "-pix_fmt", "yuv420p", "-profile:v", "main", "-level", "4.0", "-crf", "21"])
    aenc = (["-c:a", "aac", "-b:a", "48k", "-ar", "32000", "-ac", "1"] if o.draft else ["-c:a", "aac", "-b:a", "128k", "-ar", "44100", "-ac", "2"])
    ain = ["-i", str(voice), "-af", af]
    if bgm and pathlib.Path(bgm).exists():          # bgm_build.py mix 가 만든 bgm_mix.wav (영상 시각 기준, 음성 아래로 이미 낮춰져 있음)
        fi = 0.6 if t0 > 0.05 else 0.0               # 쇼츠를 구간으로 자를 때만 가장자리를 부드럽게
        fo = 0.9 if t1 < T - 0.05 else 0.0
        bf = f"atrim=start={t0:.3f}:duration={D:.3f},asetpts=PTS-STARTPTS,apad=whole_dur={D:.3f}"
        if fi:
            bf += f",afade=t=in:st=0:d={fi}:curve=qsin"
        if fo:
            bf += f",afade=t=out:st={max(0.0, D - fo):.3f}:d={fo}:curve=qsin"
        vf = (f"adelay={ms}|{ms}," if ms else "") + f"atrim=start={t0:.3f}:duration={D:.3f},asetpts=PTS-STARTPTS,apad=whole_dur={D:.3f}"
        ain = ["-i", str(voice), "-i", str(bgm), "-filter_complex",
               f"[1:a]aformat=sample_rates=44100:channel_layouts=stereo,{vf}[v];[2:a]{bf}[b];[v][b]amix=inputs=2:normalize=0:duration=first[a]", "-map", "0:v", "-map", "[a]"]
    cmd = ["ffmpeg", "-y", "-loglevel", "error", "-f", "rawvideo", "-pix_fmt", "bgr24", "-s", f"{ow}x{oh}", "-r", str(FPS), "-i", "-"] \
          + ain + venc + aenc + ["-movflags", "+faststart", "-t", f"{D:.3f}", str(out)]
    p = subprocess.Popen(cmd, stdin=subprocess.PIPE)
    k0, k1 = int(round(t0 * FPS)), int(round(t1 * FPS))
    try:
        for k in range(k0, k1):
            t = k / FPS
            if o.aspect == "9:16":
                img = frame_fn(t, subs=False)
                fr = compose_vertical(img, t, t0, t1, o, ow, oh, focus_fn, sub_fn, W)
            else:
                fr = frame_fn(t)
                if (ow, oh) != (W, H):
                    fr = cv2.resize(fr, (ow, oh), interpolation=cv2.INTER_AREA)
            fr = _fade(fr, t, t0, t1, T)
            p.stdin.write(np.ascontiguousarray(fr).tobytes())
            if (k - k0) % 150 == 0:
                print(f"frame {k - k0}/{k1 - k0}", flush=True)
        p.stdin.close()
    except BrokenPipeError:
        pass
    rc = p.wait()
    if rc == 0:
        print("saved", out, f"{ow}x{oh} {D:.1f}s")
    return rc


def preview(o, *, frame_fn, T, W, H, times, focus_fn=None, sub_fn=None, root=".", **_):
    """세로 미리보기: 시각마다 한 장 + grid_v.jpg (가로 프레임과 나란히 비교용 grid 는 쇼 코드의 test 가 따로 만든다)."""
    d = pathlib.Path(root) / "preview"
    d.mkdir(exist_ok=True)
    ow, oh = sizes(o, W, H)
    t0, t1 = (o.range if o.range else (0.0, T))
    ims = []
    for tt in times:
        img = frame_fn(tt, subs=False)
        fr = compose_vertical(img, tt, t0, t1, o, ow, oh, focus_fn, sub_fn, W)
        cv2.imwrite(str(d / f"v{tt:06.1f}.jpg"), fr, [cv2.IMWRITE_JPEG_QUALITY, 90])
        ims.append(cv2.resize(fr, (360, 640)))
    if not ims:
        return 0
    while len(ims) % 4:
        ims.append(np.zeros_like(ims[0]))
    rows = [np.hstack(ims[i:i + 4]) for i in range(0, len(ims), 4)]
    cv2.imwrite(str(d / "grid_v.jpg"), np.vstack(rows), [cv2.IMWRITE_JPEG_QUALITY, 85])
    print("세로 미리보기", len(times), "장 →", d / "grid_v.jpg")
    return 0
