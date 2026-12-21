"""마지막 잎새 (소녀 존시 + 할아버지 화가) 인형극.
python make_show.py test   → preview/ 프레임 + grid
python make_show.py render → last_leaf.mp4
python make_show.py render [draft] --range T0 T1 --aspect 9:16 --out FILE [--part 1/8] [--title 문구] [--end-card 문구]
                           → 세로 쇼츠 (scripts/shorts_kit.py, render_dual.py 가 부르는 '렌더 계약')
python make_show.py test --aspect 9:16 [시각…] → 세로 미리보기 preview/grid_v.jpg
"""
import sys, math, wave, json, subprocess, pathlib
import numpy as np
import cv2
from PIL import Image, ImageDraw, ImageFont

ROOT = pathlib.Path(__file__).parent
GREEK = ROOT.parent / "greek_man"
W, H, FPS = 1280, 720, 30
VOICE = ROOT / "voice.wav"
TM = json.load(open(ROOT / "timing.json"))
SEGS = TM["segs"]
OFF, TAIL = 0.9, 1.1
T = TM["dur"] + OFF + TAIL
MAN_H = 480                              # 할아버지 1번 포즈 키(px)
VAL_H = 96                               # 커튼 위 장식 높이


# ------------------------------------------------------------ 보조
def sm(x):
    x = min(1.0, max(0.0, x))
    return x * x * (3 - 2 * x)


def hexbgr(s):
    s = s.lstrip("#")
    return (int(s[4:6], 16), int(s[2:4], 16), int(s[0:2], 16))


def pop(t, t0, dur=0.4):
    x = (t - t0) / dur
    if x <= 0 or x >= 1:
        return 0.0
    return math.exp(-5 * x) * math.cos(10 * x)


# ------------------------------------------------------------ 스프라이트
sys.path.insert(0, r"C:\Users\USER\.claude\skills\opera-style\scripts")
from defringe import defringe          # 흰 테두리 + 안쪽 흰 틈(gaps) 제거
from stage_curtain import Curtain
import shorts_kit as kit                   # 세로 쇼츠·구간(--range) 렌더 공통 도구


class Spr:
    def __init__(self, path, scale, fringe=2, white=False, gaps=False, white_from=0.0, crop_w=1.0, clear_below=None, rim=0, rim_from=0.0, rim_top=0):
        im = cv2.imread(str(path), cv2.IMREAD_UNCHANGED)
        im = defringe(im, fringe, white, gaps, white_from=white_from, clear_below=clear_below, rim=rim, rim_from=rim_from, rim_top=rim_top).astype(np.float32)
        im[..., :3] *= im[..., 3:4] / 255.0
        if crop_w < 1.0:
            im = im[:, :int(im.shape[1] * crop_w)]                      # 오른쪽 잘린 면을 이불 속으로 숨기려고 미리 자름
        h, w = im.shape[:2]
        self.img = cv2.resize(im, (max(2, int(w * scale)), max(2, int(h * scale))), interpolation=cv2.INTER_AREA)
        self.h, self.w = self.img.shape[:2]
        a = self.img[..., 3]
        lo = a[int(self.h * 0.55):]
        cols = lo.sum(0)
        self.cx = float((cols * np.arange(len(cols))).sum() / max(cols.sum(), 1))   # 아랫부분 무게중심 x(px)


def draw(c, sp, x, y, sx=1.0, sy=1.0, rot=0.0, ax=None, ay=None, alpha=1.0, shadow=None, flip=False):
    """(ax,ay)=스프라이트 안의 기준점(px, 기본: 발밑 무게중심)을 화면 (x,y) 에 놓는다.
    shadow=(dx,dy,blur,세기): 뒤 벽/바닥에 비치는 부드러운 그림자."""
    th, tw = sp.h, sp.w
    if ax is None: ax = sp.cx if not flip else tw - sp.cx
    if ay is None: ay = th
    f = -1.0 if flip else 1.0
    r = math.radians(rot)
    cs, sn = math.cos(r), math.sin(r)
    A = np.array([[cs * sx * f, -sn * sy, 0], [sn * sx * f, cs * sy, 0], [0, 0, 1]], np.float64)
    M = np.array([[1, 0, x], [0, 1, y], [0, 0, 1]], np.float64) @ A @ np.array([[1, 0, -ax], [0, 1, -ay], [0, 0, 1]], np.float64)
    corners = np.array([[0, 0, 1], [tw, 0, 1], [tw, th, 1], [0, th, 1]], np.float64).T
    pts = (M @ corners)[:2]
    pad = 24 + (abs(shadow[0]) + abs(shadow[1]) + 3 * shadow[2] if shadow else 0)
    x0, y0 = int(pts[0].min() - pad), int(pts[1].min() - pad)
    x1, y1 = int(pts[0].max() + pad), int(pts[1].max() + pad)
    cx0, cy0, cx1, cy1 = max(x0, 0), max(y0, 0), min(x1, W), min(y1, H)
    if cx1 <= cx0 or cy1 <= cy0:
        return
    M2 = np.array([[1, 0, -cx0], [0, 1, -cy0], [0, 0, 1]], np.float64) @ M
    src = sp.img[:, ::-1] if flip else sp.img
    out = cv2.warpAffine(src, M2[:2], (cx1 - cx0, cy1 - cy0), flags=cv2.INTER_LINEAR,
                         borderMode=cv2.BORDER_CONSTANT, borderValue=(0, 0, 0, 0))
    roi = c[cy0:cy1, cx0:cx1]
    a = out[..., 3] / 255.0
    if shadow:
        dx, dy, blur, st = shadow
        sm_ = cv2.GaussianBlur(a.astype(np.float32), (0, 0), blur)
        sm_ = cv2.warpAffine(sm_, np.float32([[1, 0, dx], [0, 1, dy]]), (sm_.shape[1], sm_.shape[0]))
        roi *= (1 - sm_ * st * alpha)[..., None]
    a = a[..., None]
    roi[:] = roi * (1 - a * alpha) + out[..., :3] * alpha


def contact(c, x, y, rx, ry, a=0.35):
    x0, y0, x1, y1 = int(x - rx - 30), int(y - ry - 30), int(x + rx + 30), int(y + ry + 30)
    cx0, cy0, cx1, cy1 = max(x0, 0), max(y0, 0), min(x1, W), min(y1, H)
    m = np.zeros((cy1 - cy0, cx1 - cx0), np.float32)
    cv2.ellipse(m, (int(x - cx0), int(y - cy0)), (int(rx), int(max(2, ry))), 0, 0, 360, 1.0, -1, cv2.LINE_AA)
    m = cv2.GaussianBlur(m, (0, 0), max(3, ry * 0.5))[..., None] * a
    c[cy0:cy1, cx0:cx1] *= (1 - m)


# ------------------------------------------------------------ 에셋
def L(name, w=W, h=H):
    return np.array(Image.open(ROOT / name).convert("RGB").resize((w, h), Image.LANCZOS), np.float32)[..., ::-1].copy()


ROOM = L("flow_image_123912_1.webp")
BRICK_SRC = np.array(Image.open(ROOT / "flow_image_124025_1.webp").convert("RGB"), np.float32)[..., ::-1].copy()
STAGE = Curtain(W, H)                 # 위 물결 휘장만 + 양옆 좁게
CURT_IMG = np.array(Image.open(GREEK / "flow_image_121150_1.webp").convert("RGB").resize((W, H), Image.LANCZOS), np.float32)[..., ::-1].copy()

K = MAN_H / 835.0                                           # 할아버지·소녀 공통 배율
GPA = {i: Spr(ROOT / "v2" / "grandpa" / f"{i:02d}.png", K, 3, True, True) for i in range(1, 7)}
BED_W = 400                                                 # 화면에서 침대 폭(px): 존시 머리 폭의 약 3.9배(그림 기준)
GIRL_HEAD_W = 0.95 * 187.0 * K                               # 존시 머리 폭(머리카락 포함) = 할아버지 머리 폭의 0.95배
GS = K * 187.0 / 272.0 * 0.92                             # 존시(어른 여성): 머리 폭이 할아버지의 0.92배
GIRL_CROP = {i: 1.0 for i in range(1, 7)}
GIRL = {i: Spr(ROOT / "v2" / "girl" / f"{i:02d}.png", GIRL_HEAD_W / 365.0, 3, "smart", crop_w=GIRL_CROP[i]) for i in range(1, 7)}
BED = Spr(ROOT / "v2" / "bed" / "01.png", BED_W / 1362.0, 2, False, False, 0.0, rim=24, rim_from=0.45, rim_top=9)
QUILT = Spr(ROOT / "v2" / "bed" / "02.png", BED_W * 0.82 / 1499.0, 2, False, False, 0.0, rim=16)
WIN = Spr(ROOT / "v2" / "props" / "01.png", 0.66, 2, True, "prop")
VINE = Spr(ROOT / "v2" / "props" / "02.png", 0.56, 2, True, "prop")
LEAF = Spr(ROOT / "v2" / "props" / "03.png", 0.25, 2, True)
FALL = [Spr(ROOT / "v2" / "props" / "04.png", 0.10, 2, True), Spr(ROOT / "v2" / "props" / "05.png", 0.085, 2, True), Spr(ROOT / "v2" / "props" / "06.png", 0.09, 2, True)]
TABLE = Spr(ROOT / "v2" / "props" / "07.png", 0.50, 2, False, "prop", clear_below=0.5)
EASEL = Spr(ROOT / "v2" / "props" / "08.png", 0.50, 2, False, "prop", clear_below=0.62)
CHAIR = Spr(ROOT / "v2" / "props" / "09.png", 0.42, 2, True, "prop", clear_below=0.58)

# 배치
WIN_X, WIN_TOP = 960, 118                                   # 창문 중심 x, 위쪽 y
FLOOR_Y = 574
BED_X, BED_Y = 445, 664
WAIST_F, QUILT_BOT_F = 0.45, 0.80
GPA_X, GPA_Y = 770, 668
TABLE_X, TABLE_Y = 118, 622
EASEL_X, EASEL_Y = 1185, 655

# 창 유리 영역(투명 구멍) 마스크
wa = WIN.img[..., 3]
_hole = (wa < 20).astype(np.uint8)
GLASS = np.zeros((WIN.h, WIN.w), np.float32)
for fx in (0.28, 0.72):
    for fy in (0.25, 0.70):
        _ff = np.zeros((WIN.h + 2, WIN.w + 2), np.uint8)
        cv2.floodFill(_hole.copy(), _ff, (int(WIN.w * fx), int(WIN.h * fy)), 2, flags=4 | (255 << 8))
        GLASS = np.maximum(GLASS, (_ff[1:-1, 1:-1] > 0).astype(np.float32))
GLASS = cv2.dilate(GLASS, np.ones((7, 7), np.uint8))               # 창틀 밑으로 살짝 들어가게
GLASS = cv2.GaussianBlur(GLASS, (0, 0), 1.0)[..., None]
WX0, WY0 = int(WIN_X - WIN.w / 2), WIN_TOP

# 창 밖 벽돌(유리 크기에 맞춰 잘라 둠)
_s = 0.62
_bw, _bh = int(WIN.w / _s), int(WIN.h / _s)
BRICK = cv2.resize(BRICK_SRC[0:_bh + 60, 400:400 + _bw + 40], None, fx=_s, fy=_s, interpolation=cv2.INTER_AREA)

# 배경 가공: 방 + 어둡고 따뜻한 분위기
rng = np.random.RandomState(7)
GRAIN = (rng.normal(0, 1, (H, W)).astype(np.float32) * 3.0)[..., None]
yy, xx = np.mgrid[0:H, 0:W]
VIG = np.clip((1 - 0.42 * (((xx - W / 2) / (W / 2)) ** 2 + ((yy - H / 2) / (H / 2)) ** 2) ** 1.2), 0.5, 1.0).astype(np.float32)[..., None]
LAMP_X, LAMP_Y = TABLE_X - TABLE.w * 0.1 + 0, TABLE_Y - TABLE.h + TABLE.h * 0.10
GLOW_FULL = np.exp(-(((xx - LAMP_X) / 230.0) ** 2 + ((yy - LAMP_Y) / 230.0) ** 2)).astype(np.float32)[..., None]
WINLIGHT = np.exp(-(((xx - WIN_X) / 260.0) ** 2 + ((yy - 330) / 300.0) ** 2)).astype(np.float32)[..., None]

# 비
RAIN = rng.rand(70, 4)                                       # x, y0, 속도, 길이


# ------------------------------------------------------------ 커튼(이전 영상과 동일)
def draw_curtains(c, open_frac, t):
    half = W // 2
    vis = 95 + (1 - open_frac) * (half - 95) + 3 * math.sin(t * 1.3)
    v = int(max(40, min(half, vis)))
    Lh, Rh = CURT_IMG[:, :half], CURT_IMG[:, half:]
    if v < half:
        Ls = cv2.resize(Lh, (v, H), interpolation=cv2.INTER_AREA)
        Rs = cv2.resize(Rh, (v, H), interpolation=cv2.INTER_AREA)
        g = 1.0 - 0.25 * open_frac
        Ls = Ls * g; Rs = Rs * g
    else:
        Ls, Rs = Lh, Rh
    c[:, :v] = Ls
    c[:, W - v:] = Rs
    for k in range(18):
        a = 0.35 * (1 - k / 18.0)
        if v + k < W: c[:, v + k] *= (1 - a)
        if W - v - 1 - k >= 0: c[:, W - v - 1 - k] *= (1 - a)
    c[:VAL_H] = cv2.resize(CURT_IMG[:int(H * 0.19)], (W, VAL_H), interpolation=cv2.INTER_AREA)
    c[VAL_H:VAL_H + 10] *= np.linspace(0.6, 1.0, 10, dtype=np.float32)[:, None, None]


# ------------------------------------------------------------ 음성 / 대본
def load_env():
    w = wave.open(str(VOICE)); sr = w.getframerate()
    a = np.frombuffer(w.readframes(w.getnframes()), np.int16).astype(np.float32) / 32768
    hop = int(sr / FPS)
    n = len(a) // hop
    e = np.array([np.sqrt((a[i * hop:(i + 1) * hop] ** 2).mean()) for i in range(n)])
    e = e / (np.percentile(e, 95) + 1e-6)
    return np.clip(np.convolve(e, np.ones(3) / 3, "same"), 0, 1.2)


ENV = load_env()
# (시작 구간 번호, 포즈)  ← 구간 번호는 timing.json 의 segs 순서
GIRL_POSES = [(0, 1), (1, 2), (2, 3), (3, 2), (6, 6), (7, 6), (9, 4), (12, 5), (13, 2), (14, 6)]
GPA_POSES = [(0, 1), (3, 2), (6, 4), (9, 3), (11, 6)]
# 자막 (구간 시작, 구간 끝, 화자, 대사)
SUBS = [
    (0, 1, "G", "할아버지... 저 담쟁이 좀 보세요."),
    (2, 2, "G", "잎이 하나밖에 안 남았어요."),
    (3, 5, "H", "허허, 바람이 찬데 어쩌겠니."),
    (6, 6, "G", "저 잎이 떨어지면..."),
    (7, 8, "G", "나도 떨어지겠지요."),
    (9, 10, "H", "무슨 소리냐! 그런 말 말아라."),
    (11, 12, "G", "아니에요... 저는 너무 지쳤어요."),
    (13, 14, "G", "저 마지막 잎이 지면, 저도 따라갈 거예요."),
]
NAME = {"G": ("존시", (214, 201, 255)), "H": ("할아버지", (176, 227, 191))}      # BGR
FONT = ImageFont.truetype("C:/Windows/Fonts/malgunbd.ttf", 36)
FSM = ImageFont.truetype("C:/Windows/Fonts/malgunbd.ttf", 28)


def sub_layer(spk, text):
    img = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    d = ImageDraw.Draw(img)
    nm, col = NAME[spk]
    rgb = (col[2], col[1], col[0])
    nw = d.textlength(nm, font=FSM)
    tw = d.textlength(text, font=FONT)
    bw, bh = nw + tw + 90, 62
    x0, y0 = (W - bw) / 2, H - bh - 16
    d.rounded_rectangle((x0, y0, x0 + bw, y0 + bh), 18, fill=(20, 12, 10, 175))
    d.text((x0 + 28, y0 + 15), nm, font=FSM, fill=rgb + (255,), stroke_width=2, stroke_fill=(30, 15, 10, 255))
    d.text((x0 + 28 + nw + 22, y0 + 9), text, font=FONT, fill=(255, 250, 235, 255), stroke_width=3, stroke_fill=(30, 15, 10, 255))
    return np.array(img).astype(np.float32)


SUBL = [sub_layer(s[2], s[3]) for s in SUBS]


def pose_at(table, v):
    cur, t0 = table[0][1], SEGS[table[0][0]][0]
    for idx, p in table:
        if v >= SEGS[idx][0] - 0.05:
            cur, t0 = p, SEGS[idx][0]
    return cur, t0


def env_for(spk, v):
    on = any(s[2] == spk and s[0] - 0.05 <= v <= s[1] + 0.1 for s in SEGS)
    if not on:
        return 0.0
    k = int(round(v * FPS))
    return float(ENV[k]) if 0 <= k < len(ENV) else 0.0


# ------------------------------------------------------------ 창문 속 풍경
def window_view(t, wind):
    """창 안쪽(유리) 그림을 WIN 크기로 만든다: 벽돌, 비, 담쟁이, 마지막 잎, 떨어지는 잎"""
    ww, wh = WIN.w, WIN.h
    px = 2.0 * math.sin(t * 0.5)
    M = np.float32([[1, 0, -20 + px], [0, 1, -10]])
    base = cv2.warpAffine(BRICK, M, (ww, wh), borderMode=cv2.BORDER_REPLICATE).copy()
    base *= np.array([0.80, 0.82, 0.90], np.float32)               # 흐린 날 색
    # 비
    ov = np.zeros((wh, ww), np.float32)
    for x, y0, sp, ln in RAIN:
        X = (x * (ww + 120) + t * 40 * (0.6 + sp)) % (ww + 120) - 60
        Y = (y0 * (wh + 120) + t * 420 * (0.7 + sp)) % (wh + 120) - 60
        cv2.line(ov, (int(X), int(Y)), (int(X - 6), int(Y + 14 + 14 * ln)), 1.0, 1, cv2.LINE_AA)
    base = base * (1 - ov[..., None] * 0.28) + 235 * ov[..., None] * 0.28
    # 담쟁이(바람에 살짝 흔들림)
    v_rot = 1.6 * math.sin(t * 1.1) + 1.0 * wind * math.sin(t * 3.1)
    vx, vy = ww * 0.5, wh * 0.98
    cv_ = base
    sub = base
    tmp = np.zeros((H, W, 3), np.float32)           # 작은 임시 캔버스를 쓰지 않고 직접 합성
    del tmp
    comp(cv_, VINE, vx, vy, rot=v_rot, ax=VINE.w * 0.5, ay=VINE.h * 0.98, shadow=(5, 4, 3, 0.25))
    # 떨어지는 잎들
    for k, (t0, dur, x0, sway) in enumerate([(1.0, 6.0, 0.25, 34), (6.5, 6.5, 0.72, 40), (12.0, 6.0, 0.42, 30), (17.0, 6.0, 0.8, 36)]):
        u = (t - t0) / dur
        if 0 <= u <= 1:
            sp = FALL[k % 3]
            X = ww * x0 + sway * math.sin(u * 7 + k)
            Y = -30 + (wh + 60) * u ** 1.15
            comp(cv_, sp, X, Y, rot=40 * math.sin(u * 6 + k) + u * 200, ax=sp.w / 2, ay=sp.h / 2)
    # 마지막 잎: 줄기 끝을 축으로 바람에 떨림
    lx, ly = ww * 0.66, wh * 0.20
    rot = 5 * math.sin(t * 2.3) + 2.5 * math.sin(t * 5.7) + wind * (9 * math.sin(t * 3.7) + 5 * math.sin(t * 9.1))
    cv2.line(cv_, (int(lx + 6), -4), (int(lx), int(ly)), (40, 70, 95), 4, cv2.LINE_AA)         # 잎을 매단 가지
    comp(cv_, LEAF, lx, ly, rot=rot, ax=LEAF.w * 0.80, ay=LEAF.h * 0.02, shadow=(4, 5, 2.5, 0.3))
    return cv_


def comp(canvas, sp, x, y, rot=0.0, ax=0.0, ay=0.0, shadow=None):
    """작은 캔버스(창 안쪽)용 합성 — draw() 는 전체 화면 크기를 가정하므로 따로 만든다."""
    hh, ww = canvas.shape[:2]
    th, tw = sp.h, sp.w
    r = math.radians(rot)
    cs, sn = math.cos(r), math.sin(r)
    A = np.array([[cs, -sn, 0], [sn, cs, 0], [0, 0, 1]], np.float64)
    M = np.array([[1, 0, x], [0, 1, y], [0, 0, 1]], np.float64) @ A @ np.array([[1, 0, -ax], [0, 1, -ay], [0, 0, 1]], np.float64)
    out = cv2.warpAffine(sp.img, M[:2], (ww, hh), flags=cv2.INTER_LINEAR, borderMode=cv2.BORDER_CONSTANT, borderValue=(0, 0, 0, 0))
    a = out[..., 3] / 255.0
    if shadow:
        dx, dy, blur, st = shadow
        s2 = cv2.GaussianBlur(a.astype(np.float32), (0, 0), blur)
        s2 = cv2.warpAffine(s2, np.float32([[1, 0, dx], [0, 1, dy]]), (ww, hh))
        canvas *= (1 - s2 * st)[..., None]
    a = a[..., None]
    canvas[:] = canvas * (1 - a) + out[..., :3]


# ------------------------------------------------------------ 세로 쇼츠용: 카메라 초점·세로 자막
FOCUS_X = {"G": 430, "H": 770}            # 인물이 화면에 서 있는 x (침대 위 소녀 / 서 있는 할아버지)


def _speaker_at(t):
    """지금(또는 방금까지) 말한 사람. 첫 대사 전에는 첫 화자."""
    v, cur = t - OFF, SEGS[0][2]
    for s in SEGS:
        if s[0] - 0.15 <= v:
            cur = s[2]
    return cur


def focus(t):
    return kit.smooth(lambda tt: FOCUS_X[_speaker_at(tt)], t, tau=0.35)


def sub_for(t):
    """세로 자막: (이름, RGB 색, 대사, 투명도) 또는 None"""
    for a, b, spk, text in SUBS:
        a0, b0 = SEGS[a][0] + OFF - 0.1, SEGS[b][1] + OFF + 0.3
        if a0 <= t <= b0:
            nm, bgr = NAME[spk]
            return nm, (bgr[2], bgr[1], bgr[0]), text, min(1, (t - a0) / 0.15) * min(1, (b0 - t) / 0.2)
    return None


# ------------------------------------------------------------ 한 프레임
SH_BACK = (20, -8, 7, 0.34)          # 뒤 벽에 비치는 그림자 (오른쪽 위로 살짝 + 부드럽게)


def frame(t, subs=True):
    """subs=False 는 세로 쇼츠용(자막은 shorts_kit 이 세로용으로 따로 올림)."""
    c = ROOM.copy()
    v = t - OFF
    tm = TM["dur"]
    # 분위기: 어둑하게 + 창 쪽 차가운 빛
    c *= np.array([0.78, 0.80, 0.86], np.float32)
    c += WINLIGHT * np.array([22, 14, 4], np.float32) * 0.9

    # --- 뒤 겹: 가구 그림자 → 창문 → 소품
    flick = 1.0 + 0.06 * math.sin(t * 7.3) + 0.04 * math.sin(t * 12.1 + 1)
    wind = 0.2 + 0.8 * sm((v - 9.0) / 2.0) * (1 - 0.4 * sm((v - 15) / 2.0))          # "저 잎이 떨어지면" 쯤 바람이 세짐
    # 창문 그림자 → 창 속 풍경 → 창틀
    draw(c, WIN, WIN_X, WIN_TOP + WIN.h, ax=WIN.w / 2, ay=WIN.h, shadow=SH_BACK)
    view = window_view(max(t, 0), wind)
    roi = c[WY0:WY0 + WIN.h, WX0:WX0 + WIN.w]
    if roi.shape[:2] == (WIN.h, WIN.w):
        roi[:] = roi * (1 - GLASS) + view * GLASS
    draw(c, WIN, WIN_X, WIN_TOP + WIN.h, ax=WIN.w / 2, ay=WIN.h)
    draw(c, TABLE, TABLE_X, TABLE_Y, shadow=SH_BACK)
    draw(c, EASEL, EASEL_X, EASEL_Y, shadow=SH_BACK)

    # --- 중간 겹: 침대 위 소녀
    gp, gt0 = pose_at(GIRL_POSES, v)
    eg = np.mean([env_for("G", v - 0.03 * k) for k in range(4)])
    gb = eg * 0.02 + math.sin(t * 1.5) * 0.004
    pp = pop(v, gt0, 0.45) if v >= 0.2 else 0.0
    bed_top = BED_Y - BED.h
    bed_left = BED_X - BED_W / 2
    mat_y = bed_top + BED.h * 0.447                         # 매트리스 윗선
    g_left = bed_left + BED_W * 0.16                        # 존시: 머리·어깨가 베개에 기댐
    g_bot = mat_y + 18                                      # 허리 아래는 이불 속
    q_left = bed_left + BED_W * 0.22                        # 이불 왼쪽 끝 (존시 무릎 쪽)
    q_bot = bed_top + BED.h * 0.80
    contact(c, BED_X, BED_Y - 4, BED_W * 0.5, 14, 0.40)
    draw(c, BED, BED_X, BED_Y, ax=BED.w / 2, ay=BED.h, shadow=SH_BACK)                       # 1겹: 침대 틀+베개+매트리스
    draw(c, GIRL[gp], g_left, g_bot, sx=1.0, sy=1 + gb * 0.8 + pp * 0.03, ax=0, ay=GIRL[gp].h,
         rot=math.sin(t * 0.9) * 0.3 + eg * 0.5 * math.sin(t * 8))                          # 2겹: 앉은 소녀 상반신
    draw(c, QUILT, q_left, q_bot, ax=0, ay=QUILT.h, sy=1.0 + math.sin(t * 1.3) * 0.006,
         shadow=(0, 6, 5, 0.25))                                                               # 3겹: 이불이 허리 아래를 덮음
    # --- 앞 겹: 할아버지
    hp, ht0 = pose_at(GPA_POSES, v)
    eh = np.mean([env_for("H", v - 0.03 * k) for k in range(4)])
    hb = eh * 0.035 + math.sin(t * 1.9 + 1) * 0.006
    pq = pop(v, ht0, 0.45) if v >= 0.2 else 0.0
    contact(c, GPA_X, GPA_Y - 3, 100, 12, 0.40)
    draw(c, GPA[hp], GPA_X, GPA_Y, sx=1 - hb * 0.5 - pq * 0.04, sy=1 + hb + pq * 0.07,
         rot=math.sin(t * 1.3 + 2) * 1.0 + eh * 2.0 * math.sin(t * 9), shadow=SH_BACK)

    # --- 램프 불빛 + 먼지
    c += GLOW_FULL * np.array([20, 70, 120], np.float32) * 0.55 * flick
    for k in range(16):
        px = (rng_d[k, 0] * 520 + math.sin(t * 0.3 + k) * 25)
        py = 140 + (rng_d[k, 1] * 440 - t * (6 + 8 * rng_d[k, 2])) % 440
        al = 0.35 * math.exp(-(((px - 140) / 330.0) ** 2))
        cv2.circle(c, (int(px), int(py)), 1 + (k % 2), (190, 225, 250), -1, cv2.LINE_AA) if al > 0.05 else None

    # 질감, 비네팅
    c += GRAIN
    c *= VIG
    # 커튼
    open_frac = sm(t / 1.2) * (1 - sm((t - (T - 1.3)) / 1.1))
    STAGE.draw(c, open_frac, t)
    # 자막
    for (a, b, _, _), lay in zip(SUBS, SUBL):
        if not subs:
            break
        a0, b0 = SEGS[a][0] + OFF - 0.1, SEGS[b][1] + OFF + 0.3
        if a0 <= t <= b0:
            al = lay[..., 3:4] / 255.0 * min(1, (t - a0) / 0.15) * min(1, (b0 - t) / 0.2)
            c[:] = c * (1 - al) + lay[..., :3][..., ::-1] * al
    c *= sm(t / 0.4) * (1 - sm((t - (T - 0.4)) / 0.4))
    return np.clip(c, 0, 255).astype(np.uint8)


rng_d = np.random.RandomState(3).rand(16, 3)


def main():
    o = kit.parse(sys.argv[1:])
    mode = o.mode
    ts = (0.5, 1.8, 4.0, 8.0, 11.0, 14.5, 17.5, 21.0, 24.0, 27.0, 28.6)
    kw = dict(frame_fn=frame, T=T, W=W, H=H, FPS=FPS, voice=VOICE, audio_delay=OFF, focus_fn=focus, sub_fn=sub_for,
              bgm=ROOT / "bgm_mix.wav", default_out=ROOT / "last_leaf.mp4", root=ROOT)
    if mode == "test" and o.aspect == "9:16":                       # 세로 쇼츠 미리보기
        kit.preview(o, times=[float(x) for x in o.rest] or list(ts), **kw)
        return
    if mode == "render" and (o.draft or o.out or o.range or o.aspect != "16:9"):   # draft·구간·세로·출력 경로 지정
        sys.exit(kit.run(o, **kw))
    if mode == "test":
        (ROOT / "preview").mkdir(exist_ok=True)
        for tt in ts:
            cv2.imwrite(str(ROOT / "preview" / f"f{tt:04.1f}.jpg"), frame(tt), [cv2.IMWRITE_JPEG_QUALITY, 88])
        ims = [cv2.resize(cv2.imread(str(ROOT / "preview" / f"f{tt:04.1f}.jpg")), (640, 360)) for tt in ts]
        while len(ims) % 3:
            ims.append(np.zeros_like(ims[0]))
        rows = [np.hstack(ims[i:i + 3]) for i in range(0, len(ims), 3)]
        cv2.imwrite(str(ROOT / "preview" / "grid_new.jpg"), np.vstack(rows))
        print("preview done, total", round(T, 2))
        return
    out = ROOT / "last_leaf.mp4"
    n = int(T * FPS)
    ms = int(OFF * 1000)
    cmd = ["ffmpeg", "-y", "-loglevel", "error", "-f", "rawvideo", "-pix_fmt", "bgr24", "-s", f"{W}x{H}", "-r", str(FPS), "-i", "-",
           ] + kit.audio_args(VOICE, OFF, T, ROOT / "bgm_mix.wav") + [
           "-c:v", "libx264", "-pix_fmt", "yuv420p", "-profile:v", "main", "-level", "4.0", "-crf", "21",
           "-c:a", "aac", "-b:a", "128k", "-ar", "44100", "-ac", "2", "-movflags", "+faststart", "-t", f"{T:.3f}", str(out)]
    p = subprocess.Popen(cmd, stdin=subprocess.PIPE)
    for k in range(n):
        p.stdin.write(frame(k / FPS).tobytes())
        if k % 150 == 0:
            print("frame", k, "/", n, flush=True)
    p.stdin.close()
    p.wait()
    print("saved", out)


if __name__ == "__main__":
    main()





























