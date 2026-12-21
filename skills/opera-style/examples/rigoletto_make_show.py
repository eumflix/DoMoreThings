"""리골레토 — 만토바 공작에게 퍼붓는 저주 (약 23초 인형극).
python make_show.py test   → preview/ 프레임 + grid.jpg
python make_show.py render → rigoletto_curse.mp4
python make_show.py render [draft] --range T0 T1 --aspect 9:16 --out FILE [--part 1/8] [--title 문구] [--end-card 문구]
                           → 세로 쇼츠 (scripts/shorts_kit.py, render_dual.py 가 부르는 '렌더 계약')
python make_show.py test --aspect 9:16 [시각…] → 세로 미리보기 preview/grid_v.jpg
"""
import sys, math, wave, json, subprocess, pathlib
import numpy as np
import cv2
from PIL import Image, ImageDraw, ImageFont

sys.path.insert(0, r"C:\Users\USER\.claude\skills\opera-style\scripts")
from defringe import defringe
from stage_curtain import Curtain
import shorts_kit as kit                   # 세로 쇼츠·구간(--range) 렌더 공통 도구

ROOT = pathlib.Path(__file__).parent
W, H, FPS = 1280, 720, 30
VOICE = ROOT / "voice.wav"
TM = json.load(open(ROOT / "timing.json"))
OFF, TAIL = 1.0, 1.2
FLOOR = 652
RIG_H = 440                     # 1번 포즈 키(px)
WIN = (980, 258)                # 불 켜진 창(공작의 연회) 중심 — 배경 좌우 반전 후


def remap(t):
    """원본 음성 시각(초) → 줄인 음성 시각(초)."""
    for s0, e0, n0 in TM["maps"]:
        if t <= e0:
            return (n0 + max(0.0, t - s0)) / TM["tempo"]
    s0, e0, n0 = TM["maps"][-1]
    return (n0 + e0 - s0) / TM["tempo"]


# ------------------------------------------------------------ 에셋
def load_png(p, erode=2, white=False):
    im = cv2.imread(str(p), cv2.IMREAD_UNCHANGED)
    im = defringe(im, erode, white, gaps=True)
    im[..., :3] *= im[..., 3:4] / 255.0
    return im


POSE = {i: load_png(ROOT / "poses" / f"{i:02d}.png", 3, True) for i in range(1, 7)}
FACT = RIG_H / POSE[1].shape[0]
_CX, _CACHE = {}, {}
for i, im in POSE.items():
    lo = im[int(im.shape[0] * 0.7):, :, 3]
    cols = lo.sum(0)
    _CX[i] = float((cols * np.arange(len(cols))).sum() / max(cols.sum(), 1))


def sprite(i):
    if i not in _CACHE:
        src = POSE[i]
        _CACHE[i] = cv2.resize(src, (int(src.shape[1] * FACT), int(src.shape[0] * FACT)), interpolation=cv2.INTER_AREA)
    return _CACHE[i]


def warp_blit(c, sp, ax, ay, x, y, sx=1.0, sy=1.0, rot=0.0, alpha=1.0, shadow=None):
    th, tw = sp.shape[:2]
    r = math.radians(rot)
    cs, sn = math.cos(r), math.sin(r)
    A = np.array([[cs * sx, -sn * sy, 0], [sn * sx, cs * sy, 0], [0, 0, 1]], np.float64)
    M = np.array([[1, 0, x], [0, 1, y], [0, 0, 1]], np.float64) @ A @ np.array([[1, 0, -ax], [0, 1, -ay], [0, 0, 1]], np.float64)
    pts = (M @ np.array([[0, 0, 1], [tw, 0, 1], [tw, th, 1], [0, th, 1]], np.float64).T)[:2]
    pad = 40
    x0, y0 = int(pts[0].min()) - pad, int(pts[1].min()) - pad
    x1, y1 = int(pts[0].max()) + pad, int(pts[1].max()) + pad
    cx0, cy0, cx1, cy1 = max(x0, 0), max(y0, 0), min(x1, W), min(y1, H)
    if cx1 <= cx0 or cy1 <= cy0:
        return
    M2 = np.array([[1, 0, -cx0], [0, 1, -cy0], [0, 0, 1]], np.float64) @ M
    out = cv2.warpAffine(sp, M2[:2], (cx1 - cx0, cy1 - cy0), flags=cv2.INTER_LINEAR,
                         borderMode=cv2.BORDER_CONSTANT, borderValue=(0, 0, 0, 0))
    roi = c[cy0:cy1, cx0:cx1]
    if shadow:                                   # 뒤에 비치는 부드러운 그림자 (PPT 그룹 그림자 기준)
        dx, dy, bl, st = shadow
        sa = cv2.GaussianBlur(out[..., 3], (0, 0), bl) / 255.0
        sa = np.roll(np.roll(sa, int(dy), 0), int(dx), 1)[..., None] * st * alpha
        roi *= (1 - sa)
    a = out[..., 3:4] / 255.0
    roi[:] = roi * (1 - a * alpha) + out[..., :3] * alpha


def contact(c, x, y, rx, ry, a=0.35):
    x0, y0, x1, y1 = int(x - rx - 30), int(y - ry - 30), int(x + rx + 30), int(y + ry + 30)
    m = np.zeros((y1 - y0, x1 - x0), np.float32)
    cv2.ellipse(m, (int(x - x0), int(y - y0)), (int(rx), int(ry)), 0, 0, 360, 1.0, -1, cv2.LINE_AA)
    m = cv2.GaussianBlur(m, (0, 0), max(3, ry * 0.6))[..., None] * a
    c[y0:y1, x0:x1] *= (1 - m)


def sm(x):
    x = min(1.0, max(0.0, x))
    return x * x * (3 - 2 * x)


def pop(t, t0, dur=0.45):
    x = (t - t0) / dur
    if x <= 0 or x >= 1:
        return 0.0
    return math.exp(-5 * x) * math.cos(10 * x)


# ------------------------------------------------------------ 배경 (생성 그림 + 움직이는 요소)
BG = cv2.resize(cv2.flip(cv2.imread(str(ROOT / "flow_image_153907_1.webp")), 1), (W, H), interpolation=cv2.INTER_CUBIC).astype(np.float32)
yy, xx = np.mgrid[0:H, 0:W].astype(np.float32)
_hsv = cv2.cvtColor(BG.astype(np.uint8), cv2.COLOR_BGR2HSV)
SKY = ((yy < 230) & (_hsv[..., 2] < 90)).astype(np.float32)
SKY = cv2.GaussianBlur(cv2.erode(SKY, np.ones((9, 9), np.uint8)), (0, 0), 6)[..., None]
WGLOW = np.exp(-(((xx - WIN[0]) / 120.0) ** 2 + ((yy - WIN[1]) / 150.0) ** 2))[..., None]
SPOT = np.exp(-(((xx - 560) / 360.0) ** 2 + ((yy - 470) / 300.0) ** 2))[..., None]
VIG = np.clip(1 - 0.42 * (((xx - W / 2) / (W / 2)) ** 2 + ((yy - H / 2) / (H / 2)) ** 2) ** 1.2, 0.5, 1)[..., None]
GRAIN = (np.random.RandomState(3).normal(0, 1, (H, W)).astype(np.float32) * 3)[..., None]

# 떠가는 구름(어두운 종이 조각 느낌) — 넓은 띠 하나를 미리 그려 두고 가로로 흘림
CW = W * 2
CLOUD = np.zeros((260, CW), np.float32)
rs = np.random.RandomState(11)
for k in range(9):
    cx, cy = rs.randint(0, CW), rs.randint(50, 200)
    for j in range(4):
        cv2.ellipse(CLOUD, (int(cx + j * 55 - 80), int(cy + rs.randint(-12, 12))), (int(rs.randint(60, 110)), int(rs.randint(18, 32))), 0, 0, 360, 1.0, -1, cv2.LINE_AA)
CLOUD = cv2.GaussianBlur(CLOUD, (0, 0), 7)
CLOUD = np.concatenate([CLOUD, CLOUD], 1)
CLOUD_COL = np.array([70, 52, 50], np.float32)          # BGR 어두운 보랏빛 회색


def draw_bg(c, t, v):
    c[:] = BG
    # 구름 흐름
    off = int((t * 14) % CW)
    band = CLOUD[:, off:off + W][..., None] * 0.55
    c[:260] = c[:260] * (1 - band * SKY[:260]) + CLOUD_COL * band * SKY[:260]
    # 창 불빛 일렁임 (연회의 웃음소리)
    fl = 0.75 + 0.18 * math.sin(t * 7.3) + 0.1 * math.sin(t * 13.1 + 1) + 0.06 * math.sin(t * 23.7)
    c += WGLOW * np.array([40, 120, 210], np.float32) * 0.35 * fl
    # 무대 조명: 인물 쪽 밝게, 가장자리 어둡게
    c *= (0.72 + 0.42 * SPOT)


# ------------------------------------------------------------ 커튼 (그리스 남자 작업에서 만든 그림)
CURT = cv2.resize(cv2.imread(str(ROOT.parent / "greek_man" / "flow_image_121150_1.webp")), (W, H), interpolation=cv2.INTER_AREA).astype(np.float32)
STAGE = Curtain(W, H)
VAL_H = 46                      # 위 장식은 아래 술 부분만 살짝 걸리듯


def draw_curtains(c, open_frac, t):
    half = W // 2
    v = int(max(30, min(half, 48 + (1 - open_frac) * (half - 48) + 3 * math.sin(t * 1.3))))
    L, R = CURT[:, :half], CURT[:, half:]
    if v < half:
        g = 1.0 - 0.25 * open_frac
        L = cv2.resize(L, (v, H), interpolation=cv2.INTER_AREA) * g
        R = cv2.resize(R, (v, H), interpolation=cv2.INTER_AREA) * g
    c[:, :v] = L
    c[:, W - v:] = R
    for k in range(18):
        a = 0.35 * (1 - k / 18.0)
        if v + k < W: c[:, v + k] *= (1 - a)
        if W - v - 1 - k >= 0: c[:, W - v - 1 - k] *= (1 - a)
    val = CURT[:int(H * 0.19)]
    c[:VAL_H] = val[-VAL_H:]
    c[VAL_H:VAL_H + 10] *= np.linspace(0.6, 1.0, 10, dtype=np.float32)[:, None, None]


# ------------------------------------------------------------ 음성·대본
def load_env():
    w = wave.open(str(VOICE))
    sr, ch = w.getframerate(), w.getnchannels()
    a = np.frombuffer(w.readframes(w.getnframes()), np.int16).astype(np.float32)
    if ch > 1:
        a = a.reshape(-1, ch).mean(1)
    hop = int(sr / FPS)
    e = np.array([np.sqrt((a[i * hop:(i + 1) * hop] ** 2).mean()) for i in range(len(a) // hop)])
    e = e / (np.percentile(e, 95) + 1e-6)
    return len(a) / sr, np.clip(np.convolve(e, np.ones(3) / 3, "same"), 0, 1.2)


VDUR, ENV = load_env()
T = VDUR + OFF + TAIL

# (원본 시작, 원본 끝, 자막) → remap 으로 줄인 음성 시각
LINES = [(r0, r1, s) for r0, r1, s in [
    (0.05, 6.25, "만토바 공작... 웃어라. 실컷 웃어라."),
    (8.15, 13.85, "내 딸의 눈물을 짓밟은 그 웃음... 똑똑히 기억하마."),
    (15.1, 19.65, "이 늙은 곱사등이 광대가, 맹세한다."),
    (20.95, 24.0, "복수다... 무서운 복수다!"),
    (25.75, 29.4, "하늘의 벼락이 네 머리 위에 떨어질 것이다."),
    (30.6, 32.9, "저주받아라, 만토바!"),
]]
LINES = [(remap(a), remap(b), s) for a, b, s in LINES]
# 포즈: 1 쓸쓸히 서기, 2 주먹, 3 오른쪽(창=공작) 가리키기, 4 지팡이 치켜들기, 5 두 팔 하늘로, 6 가슴 움켜쥠
POSES = [(remap(t), p) for t, p in [
    (0.0, 1), (3.2, 3), (8.0, 6), (11.6, 2), (15.0, 1), (15.9, 2), (20.9, 2), (22.8, 4), (25.6, 5), (30.5, 3)]]
LIGHTNING = [remap(26.6), remap(27.4)]                       # '벼락' 부근 번쩍
CURSE = remap(30.6)                                          # 마지막 저주부터 붉은 기운

FONT = ImageFont.truetype("C:/Windows/Fonts/malgunbd.ttf", 36)


def sub_layer(text):
    img = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    d = ImageDraw.Draw(img)
    tw = d.textlength(text, font=FONT)
    bw, bh = tw + 60, 62
    x0, y0 = (W - bw) / 2, H - bh - 16
    d.rounded_rectangle((x0, y0, x0 + bw, y0 + bh), 18, fill=(15, 8, 12, 165))
    d.text(((W - tw) / 2, y0 + 8), text, font=FONT, fill=(255, 245, 225, 255), stroke_width=3, stroke_fill=(30, 10, 10, 255))
    return np.array(img).astype(np.float32)


SUBL = [sub_layer(s) for _, _, s in LINES]


def pose_at(v):
    cur, t0 = POSES[0][1], POSES[0][0]
    for ts, p in POSES:
        if v >= ts:
            cur, t0 = p, ts
    return cur, t0


def env_at(v):
    k = int(round(v * FPS))
    return float(ENV[k]) if 0 <= k < len(ENV) else 0.0


# ------------------------------------------------------------ 세로 쇼츠용 (독백: 인물 한 명이라 카메라는 그 자리에 고정)
def focus(t):
    return 560


def sub_for(t):
    """세로 자막: (이름, RGB 색, 대사, 투명도) 또는 None"""
    for a, b, text in LINES:
        a0, b0 = a + OFF - 0.1, b + OFF + 0.3
        if a0 <= t <= b0:
            return "리골레토", (255, 210, 150), text, min(1, (t - a0) / 0.15) * min(1, (b0 - t) / 0.15)
    return None


# ------------------------------------------------------------ 한 프레임
def frame(t, subs=True):
    c = np.empty((H, W, 3), np.float32)
    v = t - OFF
    draw_bg(c, t, v)
    # 번개: 하늘·벽이 하얗게 번쩍
    flash = sum(math.exp(-((v - l) / 0.06) ** 2) * 0.9 + math.exp(-((v - l - 0.18) / 0.05) ** 2) * 0.5 for l in LIGHTNING)
    if flash > 0.01:
        c[:] = c * (1 + 0.9 * flash) + np.array([60, 40, 30], np.float32) * flash
    p, t0 = pose_at(v)
    e = np.mean([env_at(v - 0.03 * k) for k in range(4)])
    anger = 1.0 if p in (2, 3, 4, 5) else 0.35
    bounce = e * 0.035 + math.sin(t * 2.0) * 0.006
    shake = anger * e * 2.4 * math.sin(t * 31.0)                       # 분노로 몸이 떨림
    sway = math.sin(t * 1.2) * 1.0 + shake
    pp = pop(v, t0) if v >= 0.3 else 0.0
    sy = 1.0 + bounce + pp * 0.07
    sx = 1.0 - bounce * 0.5 - pp * 0.04
    x = 560 + 6 * math.sin(t * 0.7)
    contact(c, x, FLOOR - 4, 120, 13, 0.45)
    sp = sprite(p)
    warp_blit(c, sp, _CX[p] * FACT, sp.shape[0], x, FLOOR, sx=sx, sy=sy, rot=sway,
              shadow=(10, 6, 7, 0.38))
    # 마지막 저주: 붉은 기운이 가장자리에서 맥동
    if v > CURSE - 0.2:
        k = sm((v - CURSE + 0.2) / 0.5) * (0.6 + 0.4 * math.sin(v * 9))
        c[:] = c * (1 - 0.25 * k * (1 - VIG)) + np.array([10, 10, 160], np.float32) * (0.25 * k * (1 - VIG))
    c += GRAIN
    c *= VIG
    open_frac = sm(t / 1.3) * (1 - sm((t - (T - 1.3)) / 1.2))
    STAGE.draw(c, open_frac, t)
    for (a, b, _), lay in zip(LINES, SUBL):
        if not subs:
            break
        a0, b0 = a + OFF - 0.1, b + OFF + 0.3
        if a0 <= t <= b0:
            al = lay[..., 3:4] / 255.0 * min(1, (t - a0) / 0.15) * min(1, (b0 - t) / 0.15)
            c[:] = c * (1 - al) + lay[..., :3][..., ::-1] * al
    c *= sm(t / 0.4) * (1 - sm((t - (T - 0.4)) / 0.4))
    return np.clip(c, 0, 255).astype(np.uint8)


def main():
    o = kit.parse(sys.argv[1:])
    mode = o.mode
    ts = [OFF + (a + b) / 2 for a, b, _ in LINES] + [OFF + LIGHTNING[0], OFF + POSES[1][0] + 0.3, OFF + POSES[3][0] + 0.3]
    kw = dict(frame_fn=frame, T=T, W=W, H=H, FPS=FPS, voice=VOICE, audio_delay=OFF, focus_fn=focus, sub_fn=sub_for,
              bgm=ROOT / "bgm_mix.wav", default_out=ROOT / "rigoletto_curse.mp4", root=ROOT)
    if mode == "test" and o.aspect == "9:16":                       # 세로 쇼츠 미리보기
        kit.preview(o, times=[float(x) for x in o.rest] or sorted(ts), **kw)
        return
    if mode == "render" and (o.draft or o.out or o.range or o.aspect != "16:9"):   # draft·구간·세로·출력 경로 지정
        sys.exit(kit.run(o, **kw))
    if mode == "test":
        d = ROOT / "preview"; d.mkdir(exist_ok=True)
        ims = []
        for tt in sorted(ts):
            im = frame(tt)
            cv2.imwrite(str(d / f"t{tt:05.2f}.jpg"), im, [cv2.IMWRITE_JPEG_QUALITY, 90])
            ims.append(cv2.resize(im, (640, 360)))
        while len(ims) % 3: ims.append(np.zeros_like(ims[0]))
        cv2.imwrite(str(ROOT / "grid.jpg"), np.vstack([np.hstack(ims[i:i + 3]) for i in range(0, len(ims), 3)]), [cv2.IMWRITE_JPEG_QUALITY, 85])
        print("preview done, total", round(T, 2), [round(a, 2) for a, _, _ in LINES])
        return
    out = ROOT / "rigoletto_curse.mp4"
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
    p.stdin.close(); p.wait()
    print("saved", out)


if __name__ == "__main__":
    main()



