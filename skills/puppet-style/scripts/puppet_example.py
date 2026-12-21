"""[예제] 빨간 망토 종이인형극 애니메이션. 에셋 번호(assets/<시트>/NN.png)·장면 함수·SUBS 를 바꿔 새 이야기에 쓴다.
빨간 망토 종이인형극 애니메이션 (코드로 컷아웃을 움직임).
python puppet.py test   → 장면별 대표 프레임 PNG (preview/)
python puppet.py render → puppet_show.mp4 (음악·자막 포함)
"""
import sys, os, math, random, subprocess, pathlib, json
import numpy as np
import cv2
from PIL import Image, ImageDraw, ImageFont

ROOT = pathlib.Path(__file__).parent
W, H, FPS = 1280, 720, 30
DY = 0          # 자막 띠에 발이 가리지 않게 모든 컷아웃을 위로 올림
BGM_MIX = ROOT / "bgm_mix.wav"     # scripts/bgm_build.py mix 가 만든 '장면별 음악 이어 붙임' (있으면 이것을 쓴다)
AUDIO = BGM_MIX if BGM_MIX.exists() else ROOT / "bgm.mp3"   # bgm.mp3 = 예전 방식(곡 하나 통째로, 짧은 시험용)
VOICE = ROOT / "voice.wav"         # 있으면 음악 위에 섞는다 (영상 길이는 음악 파일 길이 = bgm_mix 의 total)

# ----------------------------------------------------------------- 에셋
_RAW = {}
_CACHE = {}


def raw(name):
    if name not in _RAW:
        sheet, idx = name.split(":")
        p = ROOT / "assets" / sheet / f"{int(idx):02d}.png"
        im = cv2.imread(str(p), cv2.IMREAD_UNCHANGED).astype(np.float32)
        im[..., :3] *= im[..., 3:4] / 255.0                    # 미리 곱한 알파
        _RAW[name] = im
    return _RAW[name]


def nat_h(name):
    return raw(name).shape[0]


# 시트별 크기 기준(픽셀 높이로 맞출 대표 포즈)
REF = {"girl": ("girl:1", 300), "wolf": ("wolf:1", 330), "people": ("people:2", 440)}
FACT = {k: v[1] / nat_h(v[0]) for k, v in REF.items()}


def hof(name):
    return nat_h(name) * FACT[name.split(":")[0]]


def sprite(name, h=None, w=None):
    src = raw(name)
    if h is None and w is None:
        h = hof(name)
    if h is None:
        h = src.shape[0] * w / src.shape[1]
    h = int(round(h / 3) * 3)                                   # 크기 캐시 단위
    key = (name, h)
    if key not in _CACHE:
        s = h / src.shape[0]
        tw = max(2, int(round(src.shape[1] * s)))
        _CACHE[key] = cv2.resize(src, (tw, max(2, h)), interpolation=cv2.INTER_AREA)
    return _CACHE[key]


def contact(c, x, y, rx, ry, a=0.30):
    """바닥에 닿는 부분의 부드러운 타원 그림자."""
    x0, y0 = int(x - rx - 30), int(y - ry - 30)
    x1, y1 = int(x + rx + 30), int(y + ry + 30)
    cx0, cy0, cx1, cy1 = max(x0, 0), max(y0, 0), min(x1, W), min(y1, H)
    if cx1 <= cx0 or cy1 <= cy0:
        return
    m = np.zeros((cy1 - cy0, cx1 - cx0), np.float32)
    cv2.ellipse(m, (int(x - cx0), int(y - cy0)), (int(rx), int(max(2, ry))), 0, 0, 360, 1.0, -1, cv2.LINE_AA)
    m = cv2.GaussianBlur(m, (0, 0), max(3, ry * 0.45))[..., None] * a
    c[cy0:cy1, cx0:cx1] *= (1 - m)


def blit(c, name, x, y, h=None, w=None, rot=0.0, sx=1.0, sy=1.0, flip=False, alpha=1.0,
         shadow=False, anchor=(0.5, 1.0), ground=False):
    """c(float32 BGR) 위에 컷아웃을 그림. (x,y)=기준점(기본: 발밑 가운데)."""
    if alpha <= 0.003:
        return
    y = y - DY
    sp = sprite(name, h, w)
    th, tw = sp.shape[:2]
    if ground:
        contact(c, x, y - 3, tw * sx * 0.42, max(6, tw * 0.06), 0.34)
    ax, ay = anchor[0] * tw, anchor[1] * th
    f = -1.0 if flip else 1.0
    r = math.radians(rot)
    cs, sn = math.cos(r), math.sin(r)
    # M = T(x,y) R(rot) S(sx*f, sy) T(-ax,-ay)
    A = np.array([[cs * sx * f, -sn * sy, 0], [sn * sx * f, cs * sy, 0], [0, 0, 1]], np.float64)
    if flip:
        ax = tw - ax
    M = np.array([[1, 0, x], [0, 1, y], [0, 0, 1]], np.float64) @ A @ np.array([[1, 0, -ax], [0, 1, -ay], [0, 0, 1]], np.float64)
    if shadow and not ground and anchor == (0.5, 1.0):
        contact(c, x, y - 2, tw * sx * 0.34, max(5, tw * 0.05), 0.30)
    pad = 22 if shadow else 2
    corners = np.array([[0, 0, 1], [tw, 0, 1], [tw, th, 1], [0, th, 1]], np.float64).T
    pts = (M @ corners)[:2]
    x0, y0 = int(math.floor(pts[0].min())) - pad, int(math.floor(pts[1].min())) - pad
    x1, y1 = int(math.ceil(pts[0].max())) + pad, int(math.ceil(pts[1].max())) + pad
    cx0, cy0, cx1, cy1 = max(x0, 0), max(y0, 0), min(x1, W), min(y1, H)
    if cx1 <= cx0 or cy1 <= cy0:
        return
    M2 = np.array([[1, 0, -cx0], [0, 1, -cy0], [0, 0, 1]], np.float64) @ M
    src = sp[:, ::-1] if False else sp
    if flip:
        src = sp[:, ::-1]
    out = cv2.warpAffine(src, M2[:2], (cx1 - cx0, cy1 - cy0), flags=cv2.INTER_LINEAR,
                         borderMode=cv2.BORDER_CONSTANT, borderValue=(0, 0, 0, 0))
    roi = c[cy0:cy1, cx0:cx1]
    a = out[..., 3:4] / 255.0
    if shadow:
        sh = cv2.GaussianBlur(a[..., 0], (0, 0), 5)
        sh = np.roll(sh, (7, 5), axis=(0, 1))[..., None] * 0.28 * alpha
        roi *= (1 - sh)
    roi[:] = roi * (1 - a * alpha) + out[..., :3] * alpha


# ----------------------------------------------------------------- 보조
def sm(x):
    x = min(1.0, max(0.0, x))
    return x * x * (3 - 2 * x)


def kf(t, pts):
    """(시간, 값) 키프레임 사이를 부드럽게 보간."""
    if t <= pts[0][0]:
        return pts[0][1]
    for (t0, v0), (t1, v1) in zip(pts, pts[1:]):
        if t <= t1:
            return v0 + (v1 - v0) * sm((t - t0) / (t1 - t0))
    return pts[-1][1]


def pop(t, t0, dur=0.45):
    """스프링처럼 튀어나오는 배율 0→1(살짝 오버슈트)."""
    x = (t - t0) / dur
    if x <= 0:
        return 0.0
    if x >= 1:
        return 1.0
    return 1 - math.exp(-6 * x) * math.cos(9 * x)


def hexbgr(s):
    s = s.lstrip("#")
    return (int(s[4:6], 16), int(s[2:4], 16), int(s[0:2], 16))


# ----------------------------------------------------------------- 배경
def vgrad(h, top, bot):
    t = np.linspace(0, 1, h)[:, None, None]
    return (np.array(top, np.float32) * (1 - t) + np.array(bot, np.float32) * t)


def hills(wt, base, amp, color, seed, periods=(1, 2, 3, 5)):
    rnd = random.Random(seed)
    x = np.arange(wt)
    y = np.zeros(wt)
    for k in periods:
        y += amp / k * np.sin(2 * np.pi * k * x / wt + rnd.random() * 6.28)
    top = (base + y).astype(int)
    img = np.zeros((H, wt, 4), np.float32)
    rows = np.arange(H)[:, None]
    mask = rows >= top[None, :]
    img[mask] = (*color, 255)
    # 윗선 살짝 부드럽게
    img[..., 3] = cv2.GaussianBlur(img[..., 3], (0, 0), 1.3)
    return img


SKY = np.zeros((H, W, 3), np.float32)
SKY[:] = vgrad(H, hexbgr("#9fd3ea"), hexbgr("#fdf1d6"))
HILL_F = hills(W * 3, 470, 28, hexbgr("#b7d9a4"), 3)
HILL_M = hills(W * 3, 520, 24, hexbgr("#9bc98a"), 8)
GROUND = np.zeros((H, W, 3), np.float32)
GROUND[:] = SKY
_g = vgrad(H - 575, hexbgr("#86bb6d"), hexbgr("#6ca55a"))
GROUND_ARR = None
_rng = np.random.RandomState(5)
_noise = _rng.normal(0, 1, (H, W)).astype(np.float32)
_noise = cv2.GaussianBlur(_noise, (0, 0), 2.2) * 9
GRAIN = (_rng.normal(0, 1, (H, W)).astype(np.float32) * 3.2)[..., None]
yy, xx = np.mgrid[0:H, 0:W]
VIG = (1 - 0.38 * (((xx - W / 2) / (W / 2)) ** 2 + ((yy - H / 2) / (H / 2)) ** 2) ** 1.2).astype(np.float32)[..., None]
VIG = np.clip(VIG, 0.55, 1.0)

INT_WALL = np.zeros((H, W, 3), np.float32)
INT_WALL[:] = vgrad(H, hexbgr("#f6e6c9"), hexbgr("#ecd3a8"))
for xs in range(0, W, 96):                                       # 은은한 세로 줄무늬 벽지
    INT_WALL[:, xs:xs + 48] *= 0.985
rr = random.Random(2)
for _ in range(120):                                              # 작은 꽃무늬 점
    px, py = rr.randrange(W), rr.randrange(60, 520)
    cv2.circle(INT_WALL, (px, py), 3, hexbgr("#e8b9a4"), -1, cv2.LINE_AA)
    cv2.circle(INT_WALL, (px, py), 1, hexbgr("#f3d98f"), -1, cv2.LINE_AA)
FLOOR_Y = 500
fl = vgrad(H - FLOOR_Y, hexbgr("#c9995f"), hexbgr("#a97a46"))
INT_WALL[FLOOR_Y:] = fl
for i, xs in enumerate(range(-40, W + 120, 130)):                 # 마룻바닥 이음선(원근)
    cv2.line(INT_WALL, (int(W / 2 + (xs - W / 2) * 0.55), FLOOR_Y), (xs, H), hexbgr("#8f6536"), 2, cv2.LINE_AA)
for yline in (600, 650, 705):
    cv2.line(INT_WALL, (0, yline), (W, yline), hexbgr("#9a6d3b"), 1, cv2.LINE_AA)
cv2.rectangle(INT_WALL, (0, FLOOR_Y - 16), (W, FLOOR_Y), hexbgr("#f4efe4"), -1)        # 걸레받이
cv2.line(INT_WALL, (0, FLOOR_Y), (W, FLOOR_Y), hexbgr("#b9a688"), 2, cv2.LINE_AA)


def bg_interior(c):
    c[:] = INT_WALL


def tile(img, off):
    wt = img.shape[1]
    off = int(off) % wt
    return np.concatenate([img[:, off:], img[:, :off]], axis=1)[:, :W]


def over(c, rgba):
    a = rgba[..., 3:4] / 255.0
    c[:] = c * (1 - a) + rgba[..., :3] * a


def bg_exterior(c, scroll, t, lift=0):
    c[:] = SKY
    # 해
    blit(c, "sky:1", 1090, 190, h=190 + 6 * math.sin(t * 1.6), rot=t * 5, anchor=(0.5, 0.5))
    # 구름
    for i, (nm, x0, yv, sp, hh) in enumerate([("sky:2", 200, 110, 14, 90), ("sky:6", 650, 70, 10, 110), ("sky:7", 1000, 150, 18, 80)]):
        x = (x0 - sp * t - scroll * 0.04) % 1700 - 200
        blit(c, nm, x, yv, h=hh, anchor=(0.5, 0.5), alpha=0.95)
    over(c, np.roll(tile(HILL_F, scroll * 0.10), -lift, axis=0))
    over(c, np.roll(tile(HILL_M, scroll * 0.22), -lift, axis=0))
    c[560 - lift:] = _gfill(c)[560 - lift:]


_GFILL = None


def _gfill(c):
    global _GFILL
    if _GFILL is None:
        g = np.zeros((H, W, 3), np.float32)
        g[:] = vgrad(H, hexbgr("#8cc072"), hexbgr("#66a057"))
        # 지평선 부근 살짝 밝게
        g += _noise[..., None] * 0.7
        _GFILL = g
    return _GFILL


def path_strip(c, scroll):
    pts = np.array([[500, 575], [820, 575], [W + 80, H], [-80, H]], np.int32)
    over_mask = np.zeros((H, W), np.uint8)
    cv2.fillPoly(over_mask, [pts], 255)
    over_mask = cv2.GaussianBlur(over_mask, (0, 0), 2).astype(np.float32)[..., None] / 255.0
    col = np.array(hexbgr("#e6cf9c"), np.float32)
    c[:] = c * (1 - over_mask * 0.9) + col * over_mask * 0.9


# ----------------------------------------------------------------- 무대(커튼)
def make_curtain(wp, hp, seed):
    img = np.zeros((hp, wp, 3), np.float32)
    x = np.arange(wp)[None, :, None]
    fold = 0.82 + 0.18 * np.sin(x / wp * 2 * np.pi * 5.0) + 0.06 * np.sin(x / wp * 2 * np.pi * 13.0)
    base = np.array(hexbgr("#b3222c"), np.float32)
    img[:] = base * fold
    img *= vgrad(hp, (1.0,) * 3, (0.78,) * 3)
    return img


CURT = make_curtain(700, H, 1)


def draw_curtains(c, open_frac, t):
    """open_frac 0=닫힘 1=활짝. 좌우 커튼 + 위쪽 장식."""
    vis = 120 + (1 - open_frac) * 520
    sway = 3 * math.sin(t * 1.3)
    for side in (0, 1):
        v = int(vis + sway * (1 if side == 0 else -1))
        panel = CURT[:, :700]
        if side == 0:
            x0 = 0
            seg = panel[:, 700 - v:700] if v < 700 else panel
            c[:, :seg.shape[1]] = seg
            cv2.line(c, (seg.shape[1], 0), (seg.shape[1], H), hexbgr("#e8c15a"), 3, cv2.LINE_AA)
        else:
            seg = panel[:, :v] if v < 700 else panel
            c[:, W - seg.shape[1]:] = seg[:, ::-1]
            cv2.line(c, (W - seg.shape[1], 0), (W - seg.shape[1], H), hexbgr("#e8c15a"), 3, cv2.LINE_AA)
    # 위 장식(스칼럽)
    cv2.rectangle(c, (0, 0), (W, 46), hexbgr("#8f1a24"), -1)
    for i in range(0, W + 80, 80):
        cv2.ellipse(c, (i, 46), (40, 30), 0, 0, 180, hexbgr("#a51f2a"), -1, cv2.LINE_AA)
        cv2.ellipse(c, (i, 46), (40, 30), 0, 0, 180, hexbgr("#e8c15a"), 3, cv2.LINE_AA)
    cv2.line(c, (0, 46), (W, 46), hexbgr("#e8c15a"), 4, cv2.LINE_AA)


# ----------------------------------------------------------------- 파티클
def hearts(c, t, t0, n=9, x0=640, y0=520, spread=260, name_pool=("sky:11", "sky:13", "sky:14"), dur=3.2, size=46):
    rnd = random.Random(11)
    for i in range(n):
        ts = t0 + i * 0.23
        lt = t - ts
        if lt < 0 or lt > dur:
            continue
        ox = (rnd.random() - 0.5) * spread
        x = x0 + ox + 18 * math.sin(lt * 3 + i)
        y = y0 - lt * 95
        a = min(1, lt * 4) * min(1, (dur - lt) * 2.2)
        s = size * (0.75 + 0.5 * rnd.random()) * (0.8 + 0.2 * math.sin(lt * 6 + i))
        blit(c, name_pool[i % len(name_pool)], x, y, h=s, anchor=(0.5, 0.5), alpha=a, rot=8 * math.sin(lt * 2 + i))


def sparkle(c, x, y, t, t0, size=90):
    lt = t - t0
    if lt < 0 or lt > 0.9:
        return
    s = size * math.sin(math.pi * lt / 0.9)
    blit(c, "sky:12", x, y, h=max(4, s), anchor=(0.5, 0.5), rot=lt * 120)


def dust(c, x, y, t, t0, n=5):
    for i in range(n):
        lt = t - (t0 + i * 0.07)
        if lt < 0 or lt > 0.7:
            continue
        r = 10 + 30 * lt
        a = 0.45 * (1 - lt / 0.7)
        ov = c.copy()
        cv2.circle(ov, (int(x - 40 * lt - i * 12), int(y - DY - 10 - 20 * lt)), int(r), (200, 220, 235), -1, cv2.LINE_AA)
        cv2.addWeighted(ov, a, c, 1 - a, 0, c)


def petals(c, t, n=26, seed=4):
    rnd = random.Random(seed)
    for i in range(n):
        sp = 40 + rnd.random() * 50
        x0 = rnd.random() * W
        ph = rnd.random() * 10
        x = (x0 + 30 * math.sin(t * 1.2 + ph) + t * 12) % W
        y = (-20 + (t * sp + ph * 60)) % (H + 40) - 20
        col = rnd.choice(["#f5a3b7", "#ffd86b", "#ffffff", "#f7c4d4"])
        ov = c
        pts = np.array([[x, y - 5], [x + 4, y], [x, y + 5], [x - 4, y]], np.int32)
        cv2.fillConvexPoly(ov, pts, hexbgr(col), cv2.LINE_AA)


def butterfly(c, name, cx, cy, t, ph, size=60, rx=90, ry=40):
    x = cx + rx * math.sin(t * 1.1 + ph)
    y = cy + ry * math.sin(t * 1.9 + ph * 2)
    flap = abs(math.sin(t * 11 + ph)) * 0.75 + 0.25
    ang = 14 * math.cos(t * 1.1 + ph)
    blit(c, name, x, y, h=size, anchor=(0.5, 0.5), sx=flap, rot=ang)


def bird(c, name, t, t0, y0, speed, size=70, flip=False):
    lt = t - t0
    if lt < 0:
        return
    x = -120 + speed * lt
    if x > W + 120:
        return
    y = y0 + 22 * math.sin(lt * 2.4)
    blit(c, name, x, y, h=size, anchor=(0.5, 0.5), rot=-6 + 6 * math.sin(lt * 7), sy=0.92 + 0.08 * math.sin(lt * 14))


# ----------------------------------------------------------------- 인물 동작
def walk_cycle(t, freq=1.9, amp=14):
    s = abs(math.sin(2 * math.pi * freq * t / 2))
    return amp * s, 3.2 * math.sin(math.pi * freq * t), 1 - 0.035 * (1 - s)


def idle(t, ph=0.0, amp=4, sway=1.6, freq=1.0):
    return amp * math.sin(t * 2 * math.pi * freq + ph) * 0.5 + amp * 0.5, sway * math.sin(t * 2 * math.pi * freq * 0.6 + ph)


# ----------------------------------------------------------------- 장면
def scene1(c, t, T):
    bg_interior(c)
    blit(c, "interior:8", 560, 215, h=120, rot=2 * math.sin(t * 0.9))
    blit(c, "interior:4", 930, 400, w=300)
    blit(c, "interior:6", 250, 330, h=200)
    blit(c, "interior:7", 170, 650, w=330, ground=True)
    blit(c, "interior:9", 640, 672, w=470, anchor=(0.5, 0.5))
    # 엄마
    mom_pose = "people:1" if t < T * 0.48 else "people:2"
    bob, sw = idle(t, 0.5, 5)
    pp = pop(t, T * 0.48, 0.35)
    kk = 1.0 + (0.06 * (1 - pp) if t > T * 0.48 else 0)
    blit(c, mom_pose, 985, 640 - bob * 0.3, rot=sw, sy=kk, shadow=True)
    # 소녀: 걸어 들어와 멈춤
    arrive = T * 0.42
    gx = kf(t, [(0.0, -140), (arrive, 600)])
    if t < arrive:
        b, r, s = walk_cycle(t, 2.0, 12)
        blit(c, "girl:2", gx, 650 - b, rot=r, sy=s, shadow=True)
    else:
        b, r = idle(t, 0, 5)
        lean = 4 * math.sin((t - arrive) * 3) * max(0, 1 - (t - arrive) / 1.2)
        blit(c, "girl:1", gx, 650 - b * 0.5, rot=r + lean, shadow=True)
    sparkle(c, 820, 420, t, T * 0.48)
    sparkle(c, 700, 350, t, T * 0.52, 60)


def forest_common(c, t, scroll, girl_vis=True):
    bg_exterior(c, scroll, t)
    path_strip(c, scroll)


def tree_row(c, scroll, items, fac):
    for wx, nm, hh, fy in items:
        x = wx - scroll * fac
        if -300 < x < W + 300:
            blit(c, nm, x, fy, h=hh, shadow=False)


def scene2(c, t, T):
    sp = 130.0
    scroll = sp * t
    forest_common(c, t, scroll)
    # 먼 오두막
    blit(c, "sky:3", 1500 - scroll * 0.42, 585, h=170)
    tree_row(c, scroll, [(260, "nature:1", 330, 590), (760, "nature:2", 370, 595), (1230, "nature:1", 300, 588),
                         (1700, "nature:2", 380, 595), (2150, "nature:1", 340, 590)], 0.55)
    tree_row(c, scroll, [(100, "nature:3", 120, 622), (560, "nature:4", 100, 620), (1050, "nature:3", 125, 623), (1500, "nature:4", 95, 622)], 0.7)
    # 새, 나비
    bird(c, "sky:4", t, 0.8, 130, 150, 64)
    bird(c, "sky:8", t, 3.0, 190, 130, 56)
    # 소녀
    b, r, s = walk_cycle(t, 2.1, 15)
    blit(c, "girl:2", 470, 655 - b, rot=r, sy=s, shadow=True)
    butterfly(c, "nature:6", 760, 360, t, 0.0, 58)
    butterfly(c, "nature:12", 330, 330, t, 2.0, 50)
    butterfly(c, "nature:11", 980, 300, t, 4.0, 54, 70, 50)
    # 앞쪽 꽃·풀
    fg = [(80, "nature:7", 120, 706), (420, "nature:9", 105, 712), (790, "nature:8", 130, 708), (1130, "nature:7", 112, 710),
          (1480, "nature:9", 120, 710), (1850, "nature:8", 125, 706), (610, "nature:5", 70, 700)]
    for wx, nm, hh, fy in fg:
        x = wx - scroll * 1.25
        if -200 < x < W + 200:
            blit(c, nm, x, fy, h=hh, rot=2.5 * math.sin(t * 2.0 + wx))


def forest_static(c, t, scroll, cottage_x=None):
    bg_exterior(c, scroll, t)
    path_strip(c, scroll)
    if cottage_x:
        blit(c, "sky:3", cottage_x, 585, h=150)
    tree_row(c, scroll, [(150, "nature:2", 330, 590), (640, "nature:1", 300, 588)], 0.55)


def scene3(c, t, T):
    forest_static(c, t, 700)
    bird(c, "sky:5", t, 0.5, 150, 120, 52)
    # 늑대가 나무 뒤에서 살금살금 나온다 (나무 앞에 그려서 가림)
    wx = kf(t, [(0.0, 1140), (T * 0.30, 1020), (T * 0.45, 1020), (T * 0.62, 830), (T, 800)])
    shake = 0.0
    if T * 0.62 < t < T * 0.9:
        shake = 4.5 * math.sin(t * 26) * min(1, (t - T * 0.62) * 3)
    wb, wr = idle(t, 1.0, 5, 2)
    blit(c, "wolf:1", wx, 650 - wb * 0.4, rot=wr + shake, flip=True, shadow=True)
    blit(c, "nature:1", 1090, 650, h=560, shadow=True)       # 큰 나무(앞)
    # 소녀
    gb, gr = idle(t, 0, 5)
    tilt = 7 * sm((t - T * 0.5) / 1.0) * (1 if t < T * 0.9 else 1)
    blit(c, "girl:1", 400, 655 - gb * 0.5, rot=gr + tilt, shadow=True)
    # 꼬르륵 물결
    if T * 0.62 < t < T * 0.92:
        for i in range(3):
            lt = (t * 2.2 + i * 0.33) % 1
            r = 14 + 26 * lt
            ov = c.copy()
            cv2.ellipse(ov, (int(wx - 6), int(520 - DY)), (int(r * 1.6), int(r * 0.7)), 0, 200, 340, (70, 60, 120), 4, cv2.LINE_AA)
            cv2.addWeighted(ov, 0.55 * (1 - lt), c, 1 - 0.55 * (1 - lt), 0, c)
    for wxx, nm, hh, fy in [(120, "nature:7", 120, 708), (700, "nature:9", 105, 712), (980, "nature:8", 120, 708), (1230, "nature:5", 80, 706)]:
        blit(c, nm, wxx, fy, h=hh, rot=2.5 * math.sin(t * 2 + wxx))
    butterfly(c, "nature:6", 620, 330, t, 1.0, 54)


def scene4(c, t, T):
    forest_static(c, t, 1100, 1060)
    bird(c, "sky:4", t, 1.5, 170, 140, 56)
    # 늑대: 지름길로 후다닥
    t0 = T * 0.08
    wx = kf(t, [(0, 690), (t0, 690), (t0 + T * 0.40, 1540)])
    if t > t0 and wx < W + 200:
        hop = abs(math.sin(t * 13)) * 24
        blit(c, "wolf:2", wx, 640 - hop, h=170, rot=-4 * math.sin(t * 13), shadow=True)
        dust(c, wx - 140, 640, t, t0 + 0.0)
        for k in range(3):
            dust(c, wx - 110, 640, t, t0 + 0.35 * (k + 1), 3)
    elif t <= t0:
        blit(c, "wolf:1", wx, 640, flip=True, shadow=True)
    # 소녀: 꽃 따기
    gb, gr = idle(t, 0.3, 4)
    squat = 1 + 0.02 * math.sin(t * 2.5)
    blit(c, "girl:3", 430, 655 - gb * 0.3, sy=squat, rot=gr, shadow=True)
    # 꽃들이 살랑
    for wxx, nm, hh, fy in [(110, "nature:7", 125, 708), (770, "nature:9", 115, 712), (930, "nature:8", 130, 708),
                            (1150, "nature:7", 120, 710), (640, "nature:10", 70, 706)]:
        blit(c, nm, wxx, fy, h=hh, rot=3 * math.sin(t * 2.2 + wxx))
    butterfly(c, "nature:11", 560, 360, t, 0.5, 56)
    butterfly(c, "nature:12", 900, 330, t, 3.1, 48)


def scene5(c, t, T):
    bg_interior(c)
    blit(c, "interior:4", 300, 400, w=290)
    blit(c, "interior:8", 700, 210, h=118, rot=2 * math.sin(t * 0.9))
    blit(c, "interior:9", 700, 676, w=520, anchor=(0.5, 0.5))
    blit(c, "interior:2", 1105, 600, h=470, shadow=True, ground=True)             # 옷장(닫힘)
    # 늑대: 이불 뒤에서 할머니인 척
    wb = 4 * math.sin(t * 2.2)
    wolf_rot = 2.2 * math.sin(t * 1.4)
    blit(c, "wolf:3", 815, 523 + wb, w=190, rot=wolf_rot)
    blit(c, "interior:1", 800, 665, w=470, shadow=True, ground=True)
    # 땀방울
    if t > T * 0.5:
        lt = (t - T * 0.5) % 1.4
        blit(c, "sky:1", 0, 0, h=2, alpha=0) if False else None
        cv2.ellipse(c, (int(900), int(330 - DY + lt * 60)), (6, 10), 0, 0, 360, (240, 190, 110), -1, cv2.LINE_AA)
    # 소녀가 들어와 손가락질
    gx = kf(t, [(0, -140), (T * 0.30, 420)])
    if t < T * 0.30:
        b, r, s = walk_cycle(t, 2.0, 12)
        blit(c, "girl:2", gx, 650 - b, rot=r, sy=s, shadow=True)
    else:
        wig = 3.5 * math.sin((t - T * 0.3) * 6)
        b, r = idle(t, 0.0, 4)
        blit(c, "girl:4", gx, 655 - b * 0.4, rot=r + wig * 0.6, shadow=True)


def scene6(c, t, T):
    bg_interior(c)
    blit(c, "interior:4", 330, 400, w=280)
    blit(c, "interior:9", 640, 676, w=520, anchor=(0.5, 0.5))
    blit(c, "interior:1", 160, 665, w=400, shadow=True, ground=True)
    blit(c, "interior:3", 1090, 600, h=470, shadow=True, ground=True)             # 옷장(열림)
    # 늑대: 모자·안경 떨어짐 → 부끄러워 떨림
    wxp = 760
    tcap = T * 0.18
    shake = 3.0 * math.sin(t * 20) * (1 if t > tcap else 0) * max(0.25, 1 - (t - tcap) / (T * 0.7))
    wb, wr = idle(t, 0.9, 4, 1.2)
    blit(c, "wolf:4", wxp, 650 - wb * 0.4, rot=wr + shake, flip=True, shadow=True)
    # 모자: 머리 위에서 튕겨 바닥으로
    if t < tcap:
        blit(c, "props:6", wxp - 5, 335, w=130, rot=-4)
    else:
        lt = t - tcap
        x = wxp - 5 + 130 * min(lt, 1.2) / 1.2 * 1.0
        yb = 335 + 330 * min(1, (lt / 0.75) ** 2) if lt < 0.75 else 665 - 62 * abs(math.sin((lt - 0.75) * 7)) * max(0, 1 - (lt - 0.75) * 0.9)
        blit(c, "props:6", x, yb, w=130, rot=-4 + lt * 220 * max(0, 1 - lt / 1.2))
    if t < tcap + 0.15:
        blit(c, "props:7", wxp - 20, 400, w=110, rot=-3)
    else:
        lt = t - tcap - 0.15
        x = wxp - 20 - 90 * min(lt, 1.0)
        yb = 400 + 262 * min(1, (lt / 0.65) ** 2) if lt < 0.65 else 662 - 30 * abs(math.sin((lt - 0.65) * 8)) * max(0, 1 - (lt - 0.65))
        blit(c, "props:7", x, yb, w=110, rot=-3 - lt * 160 * max(0, 1 - lt / 1.0))
    # 소녀: 쿠키 건넴
    gb, gr = idle(t, 0.2, 4)
    offer = 6 * math.sin(t * 4) * (1 if t > T * 0.3 else 0)
    blit(c, "girl:5", 470 + offer * 0.3, 655 - gb * 0.4, rot=gr, shadow=True)
    # 할머니가 옷장에서 쏙
    gp = pop(t, T * 0.52, 0.5)
    if gp > 0:
        blit(c, "people:4", 1090, 640, sx=gp, sy=gp, rot=2 * math.sin(t * 2.4), shadow=True, h=hof("people:4"))
    hearts(c, t, T * 0.78, 5, 900, 480, 180, dur=2.4, size=40)
    sparkle(c, 1070, 330, t, T * 0.52, 80)


def scene7(c, t, T):
    bg_interior(c)
    blit(c, "interior:4", 930, 400, w=290)
    blit(c, "interior:6", 270, 330, h=200)
    blit(c, "interior:8", 640, 215, h=118, rot=2 * math.sin(t * 0.9))
    blit(c, "interior:9", 640, 676, w=560, anchor=(0.5, 0.5))
    # 늑대: 쿠키 우물우물
    chew = 1 + 0.035 * math.sin(t * 15)
    wb, wr = idle(t, 0.0, 5, 1.5)
    blit(c, "wolf:5", 470, 665 - wb * 0.3, sy=chew, sx=2 - chew, rot=wr, shadow=True)
    # 소녀: 깡충깡충
    hop = abs(math.sin(t * 5.2)) * 26
    blit(c, "girl:6", 760, 655 - hop, rot=4 * math.sin(t * 5.2), sy=1 + 0.03 * (1 - abs(math.sin(t * 5.2))), shadow=True)
    # 할머니: 안으러 걸어옴
    gx = kf(t, [(0, 1230), (T * 0.5, 1000)])
    if t < T * 0.5:
        b, r, s = walk_cycle(t, 1.6, 8)
        blit(c, "people:5", gx, 645 - b, rot=r, sy=s, shadow=True, flip=True)
    else:
        b, r = idle(t, 0.4, 4)
        blit(c, "people:5", gx, 645 - b * 0.4, rot=r, shadow=True, flip=True)
    hearts(c, t, T * 0.35, 10, 640, 500, 300, dur=3.0, size=44)
    sparkle(c, 560, 330, t, T * 0.45, 70)


def scene8(c, t, T):
    bg_exterior(c, 200 + t * 10, t, lift=150)
    # 풀밭 + 큰 나무들
    blit(c, "nature:2", 110, 600, h=470, shadow=False)
    blit(c, "nature:1", 1190, 600, h=430, shadow=False)
    blit(c, "nature:3", 330, 612, h=110)
    blit(c, "nature:4", 960, 608, h=95)
    bird(c, "sky:4", t, 0.4, 150, 160, 60)
    bird(c, "sky:5", t, 2.2, 230, 120, 52)
    # 피크닉 담요
    blit(c, "props:8", 640, 708, w=700, anchor=(0.5, 1.0), shadow=True)
    # 인물들이 앉아 있음(숨쉬듯 살랑)
    def seat(nm, x, y, ph, hh=None, flip=False):
        b, r = idle(t, ph, 5, 2.2)
        blit(c, nm, x, y - b * 0.3, rot=r, shadow=True, flip=flip, h=hh)
    seat("people:3", 880, 650, 0.2)
    seat("wolf:6", 440, 650, 1.0, 300)
    seat("girl:7", 655, 668, 2.0)
    seat("people:6", 1020, 650, 3.0, 330)
    for wxx, nm, hh, fy in [(70, "nature:7", 120, 712), (250, "nature:9", 100, 714), (1050, "nature:8", 118, 712), (1230, "nature:7", 120, 710), (520, "nature:10", 62, 708)]:
        blit(c, nm, wxx, fy, h=hh, rot=3 * math.sin(t * 2 + wxx))
    butterfly(c, "nature:6", 560, 330, t, 0.2, 58)
    butterfly(c, "nature:11", 860, 300, t, 2.6, 54)
    butterfly(c, "nature:12", 300, 290, t, 4.4, 50)
    hearts(c, t, 1.0, 9, 640, 430, 700, dur=3.6, size=42)
    petals(c, t)


SCENES = [scene1, scene2, scene3, scene4, scene5, scene6, scene7, scene8]
WEIGHTS = [1.0, 1.1, 1.0, 0.9, 1.1, 1.1, 1.0, 1.25]
# 장면마다 음악(SCENES 와 같은 순서). 분위기가 바뀌는 장면에서 음악도 바뀌고, 같은 값이 이어지면 한 곡으로 이어진다.
#   {"type":"mood","mood":"..."} 새로 만들 분위기 음악 | {"type":"aria"|"song","composer":..,"title":..} 이름 있는 곡(저작권 없는 음원만) | {"type":"none"}
MUSIC = [{"type": "mood", "mood": "calm, gentle opening"}] * 3 + [{"type": "mood", "mood": "playful, bouncy"}] * 3 + [{"type": "mood", "mood": "warm, resolving ending"}] * 2
SUBS = [
    '옛날 옛날, 빨간 망토를 입은 꼬마 아가씨가 살았어요.\n엄마가 말했어요. "할머니께 쿠키를 갖다 드리렴."',
    '꼬마 아가씨는 콧노래를 부르며 숲길을 걸었어요.\n꽃도 나비도 반갑게 인사를 건넸지요.',
    '그때 커다란 늑대가 나타났어요.\n꼬르륵… 늑대의 배에서 소리가 났어요.',
    '늑대는 지름길로 먼저 달려갔어요.\n꼬마 아가씨는 꽃을 따며 천천히 걸었어요.',
    '할머니 침대에는 늑대가 누워 있었어요.\n"귀가 왜 이렇게 커요?" 꼬마 아가씨가 물었어요.',
    '들통난 늑대는 얼굴이 빨개졌어요.\n꼬마 아가씨는 깔깔 웃으며 쿠키를 내밀었어요.',
    '아삭아삭, 늑대는 쿠키를 먹고 활짝 웃었어요.\n옷장에 숨어 있던 할머니도 무사히 나왔지요.',
    '그날부터 늑대는 외롭지 않았어요.\n모두 함께 쿠키를 나눠 먹으며 오래오래 행복했답니다.',
]
FONT = ImageFont.truetype("C:/Windows/Fonts/malgunbd.ttf", 32)   # 맑은 고딕 굵게
XF = 0.7


def sub_layer(text):
    img = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    d = ImageDraw.Draw(img)
    lines = text.split("\n")
    lh = 46
    tw = max(d.textlength(l, font=FONT) for l in lines)
    bw, bh = tw + 56, lh * len(lines) + 24
    x0, y0 = (W - bw) / 2, H - bh - 22
    d.rounded_rectangle((x0, y0, x0 + bw, y0 + bh), 18, fill=(20, 10, 10, 150))
    for i, l in enumerate(lines):
        w = d.textlength(l, font=FONT)
        d.text(((W - w) / 2, y0 + 12 + i * lh), l, font=FONT, fill=(255, 250, 235, 255), stroke_width=3, stroke_fill=(30, 15, 10, 255))
    return np.array(img).astype(np.float32)


def build_timeline(D):
    unit = D / sum(WEIGHTS)
    starts, durs = [], []
    t = 0.0
    for w in WEIGHTS:
        starts.append(t)
        durs.append(w * unit)
        t += w * unit
    return starts, durs


def frame_at(t, starts, durs, sublayers):
    c = np.zeros((H, W, 3), np.float32)
    # 어떤 장면(들)이 보이는가
    idx = [i for i in range(len(SCENES)) if starts[i] - XF / 2 <= t <= starts[i] + durs[i] + XF / 2]
    if not idx:
        idx = [len(SCENES) - 1]
    if len(idx) == 1:
        i = idx[0]
        SCENES[i](c, max(0, t - starts[i]), durs[i])
    else:
        i, j = idx[0], idx[-1]
        a = sm((t - (starts[j] - XF / 2)) / XF)
        ca = np.zeros_like(c)
        SCENES[i](ca, t - starts[i], durs[i])
        SCENES[j](c, max(0, t - starts[j]), durs[j])
        c = ca * (1 - a) + c * a
    return c


def finish(c, t, D, starts, durs, sublayers):
    # 종이 질감 + 비네팅
    c += GRAIN
    c *= VIG
    # 커튼 (열림→닫힘)
    open_frac = sm(t / 1.6) * (1 - sm((t - (D - 2.4)) / 2.0))
    draw_curtains(c, open_frac, t)
    # 자막
    for i in range(len(SCENES)):
        a0, b0 = starts[i] + 0.35, starts[i] + durs[i] - 0.15
        if a0 <= t <= b0:
            a = min(1, (t - a0) / 0.4) * min(1, (b0 - t) / 0.3)
            if i == 0:
                a *= sm((t - 1.2) / 0.5)
            lay = sublayers[i]
            al = lay[..., 3:4] / 255.0 * a
            c[:] = c * (1 - al) + lay[..., :3][..., ::-1] * al
    # 시작/끝 페이드
    f = sm(t / 0.5) * (1 - sm((t - (D - 0.6)) / 0.55))
    c *= f
    return np.clip(c, 0, 255).astype(np.uint8)


def audio_in(D):
    """음악 + (voice.wav 가 있으면) 음성. bgm_mix.wav 는 장면별 페이드로 이미 이어져 있고 음성 아래로 낮춰져 있으므로 그대로,
    bgm.mp3(예전 방식)는 처음·끝만 페이드한다."""
    mus = "anull" if AUDIO == BGM_MIX else f"afade=t=in:st=0:d=1,afade=t=out:st={D-3:.2f}:d=3"
    if not VOICE.exists():
        return ["-i", str(AUDIO), "-af", mus]
    return ["-i", str(AUDIO), "-i", str(VOICE), "-filter_complex",
            f"[1:a]aformat=sample_rates=44100:channel_layouts=stereo,{mus}[m];[2:a]aformat=sample_rates=44100:channel_layouts=stereo,apad=whole_dur={D:.3f}[v];"
            f"[m][v]amix=inputs=2:normalize=0:duration=first[a]", "-map", "0:v", "-map", "[a]"]


def main():
    mode = sys.argv[1] if len(sys.argv) > 1 else "test"
    if os.environ.get("TOTAL"):          # 음악을 만들기 전(times 모드): 영상 전체 길이를 직접 지정  예) TOTAL=480 python puppet_example.py times
        D = float(os.environ["TOTAL"])
    else:
        D = float(subprocess.check_output(["ffprobe", "-v", "error", "-show_entries", "format=duration", "-of", "csv=p=0", str(AUDIO)]).decode().strip())
    starts, durs = build_timeline(D)
    if mode == "times":      # 장면 시각표 → bgm_build.py scenes 의 입력
        json.dump({"total": round(D, 2), "scenes": [{"id": f"scene{i + 1}", "start": round(starts[i], 2), "end": round(starts[i] + durs[i], 2), "music": MUSIC[i]}
                                                    for i in range(len(SCENES))]}, open(ROOT / "scene_times.json", "w", encoding="utf-8"), ensure_ascii=False, indent=1)
        print("scene_times.json 저장 (총", round(D, 1), "초)")
        return
    sublayers = [sub_layer(s) for s in SUBS]
    if mode == "test":
        (ROOT / "preview").mkdir(exist_ok=True)
        pts = sys.argv[2:] or None
        for i in range(len(SCENES)):
            for frac in (0.25, 0.7):
                t = starts[i] + durs[i] * frac
                c = frame_at(t, starts, durs, sublayers)
                im = finish(c, t, D, starts, durs, sublayers)
                cv2.imwrite(str(ROOT / "preview" / f"s{i+1}_{int(frac*100)}.jpg"), im, [cv2.IMWRITE_JPEG_QUALITY, 88])
        ims = [cv2.resize(cv2.imread(str(ROOT / "preview" / f"s{i+1}_{int(fr*100)}.jpg")), (640, 360)) for i in range(len(SCENES)) for fr in (0.25, 0.7)]
        while len(ims) % 3:
            ims.append(np.zeros_like(ims[0]))
        cv2.imwrite(str(ROOT / "preview" / "grid.jpg"), np.vstack([np.hstack(ims[i:i + 3]) for i in range(0, len(ims), 3)]))
        print("preview done", [round(s, 1) for s in starts], round(D, 2))
        return
    # render = 고화질(1280x720), render draft = 초안(640x360, 저화질·모노, 약 25MB 목표)
    draft = len(sys.argv) > 2 and sys.argv[2] == "draft"
    out = ROOT / ("puppet_show_draft.mp4" if draft else "puppet_show.mp4")
    n = int(D * FPS)
    vopt = ["-vf", "scale=640:360", "-crf", "30", "-preset", "veryfast"] if draft else ["-crf", "21"]
    aopt = ["-b:a", "40k", "-ar", "32000", "-ac", "1"] if draft else ["-b:a", "128k", "-ar", "44100", "-ac", "2"]
    cmd = ["ffmpeg", "-y", "-loglevel", "error", "-f", "rawvideo", "-pix_fmt", "bgr24", "-s", f"{W}x{H}", "-r", str(FPS), "-i", "-",
           *audio_in(D), "-c:v", "libx264", "-pix_fmt", "yuv420p",
           "-profile:v", "main", "-level", "4.0", *vopt, "-c:a", "aac", *aopt,
           "-movflags", "+faststart", "-t", f"{D:.3f}", str(out)]
    p = subprocess.Popen(cmd, stdin=subprocess.PIPE)
    for k in range(n):
        t = k / FPS
        c = frame_at(t, starts, durs, sublayers)
        p.stdin.write(finish(c, t, D, starts, durs, sublayers).tobytes())
        if k % 150 == 0:
            print("frame", k, "/", n, flush=True)
    p.stdin.close()
    p.wait()
    print("saved", out)


if __name__ == "__main__":
    main()
