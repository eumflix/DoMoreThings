#!/usr/bin/env python3
"""세비야의 이발사(1막 도입) 40초 — 납작 펠트 컷아웃 예시(`reference/felt_style.md`). 음성 없음, 자막만.
에셋(assets/ros|cnt|fig|prop/01-03.png, assets/bg.png)은 작품 폴더에 따로 만든다. 이 파일을 작품 폴더로 복사하고 SK 경로를 스킬 폴더로 맞춘다.
  python barber_felt_show.py test            -> preview/ 스크린샷 + grid.jpg
  python barber_felt_show.py render [draft]  -> barber_felt[_draft].mp4  (--bgm 파일 이 있으면 섞음)
"""
import sys, math, subprocess, pathlib
import numpy as np
import cv2
from PIL import Image, ImageDraw, ImageFont, ImageFilter

HERE = pathlib.Path(__file__).parent
A = HERE / "assets"
SK = HERE.parent                      # skills/opera-style (이 파일은 examples/ 안에 있다)
sys.path.insert(0, str(SK / "scripts"))
from stage_curtain import Curtain
import shorts_kit as kit

W, H, FPS, T = 1280, 720, 30, 40.0
FONT_B = str(SK / "fonts" / "NanumBarunpenB.ttf")


def sm(x):
    x = min(1, max(0, x))
    return x * x * (3 - 2 * x)


def load(p):
    return cv2.imread(str(p), cv2.IMREAD_UNCHANGED)


SPR = {}
for who in ("ros", "cnt", "fig"):
    for i in (1, 2, 3):
        SPR[(who, i)] = load(A / who / f"{i:02d}.png")
DOOR = load(A / "prop" / "01.png")
BALC = load(A / "prop" / "02.png")
BG = cv2.resize(load(A / "bg.png"), (W, H), interpolation=cv2.INTER_AREA)
CURT = Curtain(W, H)

# 인물 키(px): 포즈 1 의 높이를 기준으로 같은 배율을 모든 포즈에 쓴다
STAND_H = {"cnt": 410, "fig": 420, "ros": 335}
SCALE = {w: STAND_H[w] / SPR[(w, 1)].shape[0] for w in STAND_H}
_cache = {}


def sprite(who, pose, k):
    key = (who, pose, round(k, 4))
    if key not in _cache:
        s = SPR[(who, pose)]
        _cache[key] = cv2.resize(s, (max(2, int(s.shape[1] * k)), max(2, int(s.shape[0] * k))), interpolation=cv2.INTER_AREA)
    return _cache[key]


def blit(c, s, x, y_bottom, rot=0.0, flip=False, alpha=1.0, shadow=True):
    """s: BGRA uint8. (x, y_bottom) = 발밑 중앙. rot: 도(발밑 기준)."""
    if flip:
        s = s[:, ::-1]
    h, w = s.shape[:2]
    if abs(rot) > 0.01:
        pad = int(h * 0.25)
        big = cv2.copyMakeBorder(s, pad, 0, pad, pad, cv2.BORDER_CONSTANT, value=(0, 0, 0, 0))
        M = cv2.getRotationMatrix2D((pad + w / 2, pad + h), rot, 1.0)
        s = cv2.warpAffine(big, M, (big.shape[1], big.shape[0]), flags=cv2.INTER_LINEAR, borderValue=(0, 0, 0, 0))
        ox, oy = pad + w / 2, pad + h
    else:
        ox, oy = w / 2, h
    h, w = s.shape[:2]
    x0, y0 = int(round(x - ox)), int(round(y_bottom - oy))
    a = s[..., 3].astype(np.float32) / 255.0 * alpha
    if shadow:   # 펠트 조각이 바닥·뒤에 드리우는 아주 약한 그림자
        sh = cv2.GaussianBlur(a, (0, 0), 3) * 0.33
        _paste(c, np.zeros((h, w, 3), np.float32), sh, x0 + 5, y0 + 7)
    _paste(c, s[..., :3].astype(np.float32), a, x0, y0)


def _paste(c, rgb, a, x0, y0):
    h, w = a.shape
    fx0, fy0, fx1, fy1 = max(0, x0), max(0, y0), min(W, x0 + w), min(H, y0 + h)
    if fx1 <= fx0 or fy1 <= fy0:
        return
    al = a[fy0 - y0:fy1 - y0, fx0 - x0:fx1 - x0, None]
    c[fy0:fy1, fx0:fx1] = c[fy0:fy1, fx0:fx1] * (1 - al) + rgb[fy0 - y0:fy1 - y0, fx0 - x0:fx1 - x0] * al


def ground_shadow(c, x, y, wid, alpha=0.35):
    m = np.zeros((H, W), np.float32)
    cv2.ellipse(m, (int(x), int(y)), (int(wid / 2), 11), 0, 0, 360, 1.0, -1, cv2.LINE_AA)
    m = cv2.GaussianBlur(m, (0, 0), 6) * alpha
    c *= (1 - m[..., None])


# ------------------------------------------------------------ 장면 배치
CX_COUNT, CX_FIG_END, GROUND = 650, 975, 662
DOOR_K, BALC_W = 360 / DOOR.shape[0], 360
DOOR_X, SLAB_Y = 345, 470
BALC_K = BALC_W / BALC.shape[1]
SLAB_REL = 0.62

SUBS = [  # (시작, 끝, 화자, 대사)   — 오페라 원문의 의역
    (6.9, 11.0, "cnt", "하늘에 고운 새벽빛이 번져 와요… 로지나, 창가로 나와 줘요!"),
    (11.3, 14.6, "cnt", "내 노래가 들리나요? 이 마음을 담은 노래가…"),
    (15.0, 19.3, "cnt", "…아무도 나오지 않는군. 오늘도 헛수고인가."),
    (21.0, 25.6, "fig", "나는 이 마을의 만능 일꾼! 이발도 편지도 사랑도 맡기시오!"),
    (26.0, 29.4, "fig", "물론 수고비는 두둑이… 금화 한 닢이면 충분하죠."),
    (30.0, 33.0, "ros", "(속삭이며) 저 노래의 주인공이 바로 당신이었군요…"),
    (33.6, 36.4, "cnt", "답장이다! 그녀도 나를 마음에 두고 있어!"),
]
NAMES = {"cnt": "백작", "fig": "피가로", "ros": "로지나"}
BAR = {"cnt": ((64, 112, 205), 12), "fig": ((226, 160, 38), 26), "ros": ((222, 76, 98), 33)}   # RGB, 둥글기
AV_SRC = {"cnt": ("cnt", 1), "fig": ("fig", 1), "ros": ("ros", 1)}


def count_pose(t):
    return 1 if t < 14.8 else (3 if t < 23.3 else (1 if t < 33.0 else 2))


def fig_pose(t):
    return 2 if t < 23.0 else (1 if t < 25.9 else (3 if t < 29.8 else 2))


def ros_pose(t):
    return 1 if t < 31.2 else (2 if t < 33.2 else 3)


def speaker(t):
    for a, b, w, _ in SUBS:
        if a <= t <= b:
            return w
    return None


def bob(t, who, spk, ph=0.0):
    idle = math.sin(t * 2.0 + ph) * 1.8
    talk = abs(math.sin(t * 9.0 + ph)) * 7.0 if spk == who else 0.0
    sway = math.sin(t * 1.3 + ph) * 0.8 + (math.sin(t * 7.0 + ph) * 1.2 if spk == who else 0.0)
    return -(idle + talk), sway


# ------------------------------------------------------------ 자막바
_ch = {}


AV_FRAC = {"cnt": 0.26, "fig": 0.26, "ros": 0.35}


def avatar(who):
    if who in _ch:
        return _ch[who]
    s = SPR[AV_SRC[who]]
    a = s[..., 3] > 40
    ys, xs = np.nonzero(a)
    y0, y1 = ys.min(), ys.max()
    hh = int((y1 - y0) * AV_FRAC.get(who, 0.26))     # 머리~어깨 (몸 키 대비 비율, 인물별: 로지나는 머리 장식·큰 머리 때문에 더 길게)
    top = s[y0:y0 + hh]
    cols = np.nonzero((top[..., 3] > 40).any(0))[0]
    top = top[:, cols.min():cols.max() + 1]          # 좌우로 자르지 않고 어깨까지 전부 (잘림 방지)
    AH = AVH
    AW = int(top.shape[1] * AH / top.shape[0])
    im = Image.fromarray(cv2.cvtColor(top, cv2.COLOR_BGRA2RGBA)).resize((AW * 3, AH * 3), Image.LANCZOS)
    al = im.getchannel("A")
    out = al.filter(ImageFilter.MaxFilter(13)).filter(ImageFilter.GaussianBlur(1.2))
    white = Image.new("RGBA", im.size, (255, 255, 255, 255)); white.putalpha(out)
    sh = Image.new("RGBA", im.size, (0, 0, 0, 255)); sh.putalpha(out.filter(ImageFilter.GaussianBlur(9)).point(lambda v: int(v * 0.5)))
    can = Image.new("RGBA", (im.size[0] + 40, im.size[1] + 40), (0, 0, 0, 0))
    can.alpha_composite(sh, (24, 30)); can.alpha_composite(white, (20, 20)); can.alpha_composite(im, (20, 20))
    _ch[who] = can.resize((can.size[0] // 3, can.size[1] // 3), Image.LANCZOS)
    return _ch[who]


def bar_layer(who, text):
    key = ("bar", who, text)
    if key in _ch:
        return _ch[key]
    col, rad = BAR[who]
    f, fs = ImageFont.truetype(FONT_B, 34), ImageFont.truetype(FONT_B, 26)
    BW, BH, NAME_W = int(W * 0.75), BAR_H, int(BAR_H * 2.4)
    av = avatar(who)
    top_pad = av.size[1] + 8
    lay = Image.new("RGBA", (BW, BH + top_pad), (0, 0, 0, 0))
    y0 = top_pad
    d = ImageDraw.Draw(lay)
    d.rounded_rectangle((0, y0, BW, y0 + BH), rad, fill=col + (255,))
    d.rounded_rectangle((NAME_W, y0 + 7, BW - 8, y0 + BH - 7), max(6, rad - 8), fill=(255, 252, 246, 255))
    d.text((NAME_W / 2, y0 + BH / 2), NAMES[who], font=fs, fill=(255, 255, 255, 255), anchor="mm")
    d.text((NAME_W + (BW - 8 - NAME_W) / 2, y0 + BH / 2 - 1), text, font=f, fill=(28, 20, 22, 255), anchor="mm")
    lay.alpha_composite(av, (int(NAME_W / 2 - av.size[0] / 2), y0 - av.size[1] + int(av.size[1] * AV_OVERLAP)))   # 띠 앞에 그림
    _ch[key] = np.array(lay).astype(np.float32)
    return _ch[key]


def draw_sub(c, t):
    for a, b, who, text in SUBS:
        if a <= t <= b:
            al = min(1, (t - a) / 0.3) * min(1, (b - t) / 0.3)
            lay = bar_layer(who, text)
            x0, y0 = (W - lay.shape[1]) // 2, H - lay.shape[0] - 14
            _paste(c, lay[..., :3][..., ::-1], lay[..., 3] / 255.0 * al, x0, y0)


# ------------------------------------------------------------ 카드 (닫힌 커튼 앞, 코드로 만든 글자)
BAR_H = round(H * 0.086)      # 자막 띠 높이 = 화면 높이의 비율
AVH = round(H * 0.128)        # 아바타 높이 = 화면 높이의 비율
AV_OVERLAP = 0.12             # 아바타 아래 12% 만 띠 앞에서 걸침(띠 뒤로 숨기지 않음)
VERTICAL = False     # 세로 쇼츠 렌더일 때 카드 글자를 좁은 창(405px)에 맞게 줄바꿈


def _wrap(d, text, f, maxw):
    out, cur = [], ""
    for w in text.split(" "):
        t = (cur + " " + w).strip()
        if d.textlength(t, font=f) <= maxw or not cur:
            cur = t
        else:
            out.append(cur); cur = w
    return out + [cur]


def card(c, lines, a):
    img = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    d = ImageDraw.Draw(img)
    y = H * (0.22 if VERTICAL else 0.30)
    for text, size, col in lines:
        if VERTICAL:
            size = int(size * 0.62)
        f = ImageFont.truetype(FONT_B, size)
        for ln in (_wrap(d, text, f, 340) if VERTICAL else [text]):
            tw = d.textlength(ln, font=f)
            d.rounded_rectangle(((W - tw) / 2 - 18, y - 4, (W + tw) / 2 + 18, y + size * 1.25), 14, fill=(36, 14, 18, 150))
            d.text(((W - tw) / 2, y), ln, font=f, fill=col, stroke_width=2, stroke_fill=(40, 20, 10, 255))
            y += size * 1.3
        y += 18 if VERTICAL else 26
    arr = np.array(img).astype(np.float32)
    _paste(c, arr[..., :3][..., ::-1], arr[..., 3] / 255.0 * a, 0, 0)


GOLD, CREAM = (255, 226, 150, 255), (255, 250, 235, 255)
INTRO = [("세비야의 이발사", 70, GOLD), ("조아키노 로시니 · 1816년 초연", 34, CREAM), ("1막 도입 — 세비야의 밤, 로지나의 발코니 아래", 28, CREAM)]
OUTRO = [("— 막이 내립니다 —", 40, GOLD), ("로시니(1792–1868)의 희극 오페라 1막 첫머리를 줄여 옮겼습니다", 28, CREAM),
         ("대사는 원문 취지를 살린 의역입니다", 26, CREAM)]
T_OPEN0, T_OPEN1, T_CLOSE0, T_CLOSE1 = 4.4, 6.4, 36.8, 38.4


def letter(c, t):
    if not (31.4 <= t <= 33.3):
        return
    u = (t - 31.4) / 1.9
    x = 225 + (CX_COUNT - 30 - 225) * sm(u) + math.sin(u * 9) * 14
    y = 400 + (480 - 400) * u * u + 40 * u
    s = np.zeros((44, 64, 4), np.uint8)
    pil = Image.new("RGBA", (64, 44), (0, 0, 0, 0))
    d = ImageDraw.Draw(pil)
    d.rounded_rectangle((2, 4, 62, 40), 4, fill=(252, 248, 236, 255), outline=(150, 120, 100, 255), width=2)
    d.line((4, 6, 32, 26, 60, 6), fill=(150, 120, 100, 255), width=2)
    d.ellipse((28, 22, 36, 30), fill=(200, 60, 70, 255))
    arr = cv2.cvtColor(np.array(pil), cv2.COLOR_RGBA2BGRA)
    M = cv2.getRotationMatrix2D((32, 22), math.sin(u * 11) * 35, 1.0)
    arr = cv2.warpAffine(arr, M, (64, 44), borderValue=(0, 0, 0, 0))
    blit(c, arr, x, y + 22, shadow=True)


def scene(c, t):
    c[:] = BG.astype(np.float32)
    # 문(뒤) → 로지나 → 발코니 난간(앞)
    dk = DOOR_K
    ds = cv2.resize(DOOR, (int(DOOR.shape[1] * dk), int(DOOR.shape[0] * dk)), interpolation=cv2.INTER_AREA)
    blit(c, ds, DOOR_X, SLAB_Y + 18)
    spk = speaker(t)
    if t >= 29.8:
        u = sm((t - 29.8) / 0.5)
        k = SCALE["ros"]
        dy, rot = bob(t, "ros", spk, 1.0)
        blit(c, sprite("ros", ros_pose(t), k), DOOR_X + 6, SLAB_Y + 6 + (1 - u) * 24 + dy * 0.6, rot=rot, alpha=u)
    bs = cv2.resize(BALC, (int(BALC.shape[1] * BALC_K), int(BALC.shape[0] * BALC_K)), interpolation=cv2.INTER_AREA)
    blit(c, bs, DOOR_X, SLAB_Y - SLAB_REL * bs.shape[0] + bs.shape[0])
    # 길 위 인물
    ground_shadow(c, CX_COUNT, GROUND, 190)
    dy, rot = bob(t, "cnt", spk, 0.0)
    blit(c, sprite("cnt", count_pose(t), SCALE["cnt"]), CX_COUNT, GROUND + dy, rot=rot)
    if t >= 19.6:
        u = sm((t - 19.6) / 3.2)
        fx = 1450 + (CX_FIG_END - 1450) * u
        walking = u < 0.995
        dy, rot = bob(t, "fig", spk, 2.0)
        if walking:
            dy = -abs(math.sin(t * 8.0)) * 9
            rot = math.sin(t * 8.0) * 1.6
        ground_shadow(c, fx, GROUND, 200)
        blit(c, sprite("fig", fig_pose(t), SCALE["fig"]), fx, GROUND + dy, rot=rot, flip=True if False else False)
    letter(c, t)


def frame(t, subs=True):
    c = np.zeros((H, W, 3), np.float32)
    scene(c, t)
    c += GRAIN
    c *= VIG
    if t < T_OPEN0:
        of = 0.0
    elif t < T_OPEN1:
        of = sm((t - T_OPEN0) / (T_OPEN1 - T_OPEN0))
    elif t < T_CLOSE0:
        of = 1.0
    else:
        of = 1 - sm((t - T_CLOSE0) / (T_CLOSE1 - T_CLOSE0))
    CURT.draw(c, of, t)
    if t < T_OPEN0 + 0.6:
        card(c, INTRO, min(1, t / 0.8) * (1 - sm((t - (T_OPEN0 - 0.2)) / 0.8)))
    if t > T_CLOSE1 - 0.2:
        card(c, OUTRO, sm((t - (T_CLOSE1 - 0.2)) / 0.8))
    if subs and T_OPEN1 < t < T_CLOSE0:
        draw_sub(c, t)
    f = sm(t / 0.5) * (1 - sm((t - (T - 0.6)) / 0.55))
    return np.clip(c * f, 0, 255).astype(np.uint8)


rng = np.random.RandomState(5)
GRAIN = (rng.normal(0, 1, (H, W)).astype(np.float32) * 1.6)[..., None]
yy, xx = np.mgrid[0:H, 0:W].astype(np.float32)
VIG = (1 - 0.18 * (((xx - W / 2) / (W / 2)) ** 2 + ((yy - H / 2) / (H / 2)) ** 2))[..., None]


kit.SUB_Y = 0.74
FOCUS_T = [(0.0, 640), (6.9, CX_COUNT), (21.0, CX_FIG_END), (30.0, DOOR_X), (33.6, CX_COUNT), (36.4, 640)]
SILENT = HERE / "silent.wav"
KIT_KW = dict(frame_fn=None, T=T, W=W, H=H, FPS=FPS, voice=SILENT, audio_delay=0.0, bgm=HERE / "bgm_mix.wav", default_out=HERE / "barber_felt_short.mp4", root=HERE)


def focus(t):
    return kit.ease_focus(t, FOCUS_T)


def sub_for(t):
    for a, b, who, text in SUBS:
        if a <= t <= b:
            return (NAMES[who], BAR[who][0], text, min(1, (t - a) / 0.3) * min(1, (b - t) / 0.3), avatar(who))
    return None


def main():
    global VERTICAL
    o = kit.parse(sys.argv[1:])
    if o.aspect == "9:16" or o.range:
        VERTICAL = o.aspect == "9:16"
        if not SILENT.exists():
            subprocess.run(["ffmpeg", "-y", "-loglevel", "error", "-f", "lavfi", "-i", "anullsrc=r=44100:cl=stereo", "-t", f"{T:.2f}", str(SILENT)], check=True)
        kw = dict(KIT_KW, frame_fn=frame, focus_fn=focus, sub_fn=sub_for)
        if o.mode == "test":
            kit.preview(o, times=[float(x) for x in o.rest] or [2.0, 8.5, 17.0, 23.0, 26.5, 31.0, 34.0, 38.8], **kw)
            return
        sys.exit(kit.run(o, **kw))
    mode = sys.argv[1] if len(sys.argv) > 1 else "test"
    if mode == "test":
        d = HERE / "preview"; d.mkdir(exist_ok=True)
        ts = [float(x) for x in sys.argv[2:]] or [1.5, 5.4, 8.5, 12.5, 17.0, 22.0, 24.5, 28.0, 31.0, 34.0, 37.4, 39.0]
        ims = []
        for tt in ts:
            im = frame(tt)
            cv2.imwrite(str(d / f"f{tt:05.1f}.jpg"), im, [cv2.IMWRITE_JPEG_QUALITY, 90])
            ims.append(cv2.resize(im, (640, 360)))
        while len(ims) % 3:
            ims.append(np.zeros_like(ims[0]))
        cv2.imwrite(str(d / "grid.jpg"), np.vstack([np.hstack(ims[i:i + 3]) for i in range(0, len(ims), 3)]))
        print("preview", ts)
        return
    draft = "draft" in sys.argv
    bgm = None
    if "--bgm" in sys.argv:
        bgm = sys.argv[sys.argv.index("--bgm") + 1]
    out = HERE / ("barber_felt_draft.mp4" if draft else "barber_felt.mp4")
    size = "640x360" if draft else f"{W}x{H}"
    ain = ["-f", "lavfi", "-i", f"anullsrc=r=44100:cl=stereo"] if not bgm else ["-i", bgm]
    cmd = ["ffmpeg", "-y", "-loglevel", "error", "-f", "rawvideo", "-pix_fmt", "bgr24", "-s", f"{W}x{H}", "-r", str(FPS), "-i", "-"] + ain + \
          ["-vf", f"scale={size}", "-c:v", "libx264", "-pix_fmt", "yuv420p", "-crf", "30" if draft else "20", "-preset", "veryfast" if draft else "medium",
           "-c:a", "aac", "-b:a", "48k" if draft else "128k", "-shortest", "-t", f"{T:.2f}", "-movflags", "+faststart", str(out)]
    p = subprocess.Popen(cmd, stdin=subprocess.PIPE)
    for k in range(int(T * FPS)):
        p.stdin.write(frame(k / FPS).tobytes())
        if k % 150 == 0:
            print("frame", k, flush=True)
    p.stdin.close()
    p.wait()
    print("saved", out)


if __name__ == "__main__":
    main()
