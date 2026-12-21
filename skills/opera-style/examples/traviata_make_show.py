"""라 트라비아타 인형극 영상.
python make_show.py test     → preview/ 프레임 + grid.jpg
python make_show.py render   → traviata.mp4 (여러 프로세스로 나눠 그린 뒤 이어 붙임)
python make_show.py render [draft] --range T0 T1 --aspect 9:16 --out FILE [--part 1/8] [--title 문구] [--end-card 문구]
                             → 세로 쇼츠/구간 렌더 (scripts/shorts_kit.py). 시각은 이 영상의 시각(timeline.json 기준)
python make_show.py test --aspect 9:16 [시각…] → 세로 미리보기 preview/grid_v.jpg
환경변수 VIOLETTA: 이 파일에서는 현재 쓰이지 않는다(비올레타 시트는 SHEET 에 고정: ch_violetta_a_key). 얼굴을 바꾸려면 SHEET·AV_SHEET 의 폴더 이름을 바꾼다
"""
import sys, os, math, json, subprocess, pathlib, wave, re, functools
import numpy as np
import cv2
from PIL import Image, ImageDraw, ImageFont

ROOT = pathlib.Path(__file__).parent
sys.path.insert(0, r"C:\Users\USER\.claude\skills\opera-style\scripts")
sys.path.insert(0, str(ROOT))
from stage_curtain import Curtain
import shorts_kit as kit                   # 세로 쇼츠·구간(--range) 렌더 공통 도구
import story

W, H, FPS = 1280, 720, 30
ASSET = ROOT / "assets"
AUD = ROOT / "audio"
VIOLETTA = os.environ.get("VIOLETTA", "a")

TL = json.load(open(AUD / "timeline.json", encoding="utf-8"))
T_TOTAL = TL["dur"] + 1.0
ITEMS = []
for it in TL["items"]:
    if it["type"] == "narr":
        ITEMS.append(dict(kind="n", key=it["key"], t0=it["t0"], t1=it["t1"], text=it["text"], sp0=it["sp0"], sp1=it["sp1"]))
    else:
        ITEMS.append(dict(kind="b", key=it["id"], t0=it["t0"] - 0.3, t1=it["t1"], turns=it["turns"], id=it["id"]))
for i, it in enumerate(ITEMS):
    it["i"] = i
KEYIDX = {(it["kind"], it["key"]): it["i"] for it in ITEMS}
IT_T0 = np.array([it["t0"] for it in ITEMS])


def sm(x):
    x = min(1.0, max(0.0, x))
    return x * x * (3 - 2 * x)


def pop(t, t0, dur=0.4):
    x = (t - t0) / dur
    if x <= 0 or x >= 1:
        return 0.0
    return math.exp(-5 * x) * math.cos(10 * x)


def item_at(t):
    i = int(np.searchsorted(IT_T0, t, side="right")) - 1
    return ITEMS[max(0, min(i, len(ITEMS) - 1))]


# ------------------------------------------------------------------ 배경
BG_NAMES = ["salon", "country", "gambling", "bedroom"]
FOOT_Y = {"salon": 668, "country": 660, "gambling": 672, "bedroom": 664}
BG = {}
for n in BG_NAMES:
    im = cv2.imread(str(ASSET / "raw" / f"bg_{n}_1.webp"))
    if im is None:
        im = np.array(Image.open(ASSET / "raw" / f"bg_{n}_1.webp").convert("RGB"))[..., ::-1].copy()
    BG[n] = im.astype(np.float32)
PIC = {}
for _p in sorted((ASSET / "cards").glob("*.png")):
    PIC[_p.stem] = cv2.resize(cv2.imread(str(_p)), (800, 450), interpolation=cv2.INTER_AREA).astype(np.float32)

BLOCK_BG = {"D1": "salon", "D2": "salon", "D3": "salon", "D4": "salon", "D5": "salon", "D6": "salon",
            "D7": "country", "D8": "country", "D9": "gambling", "D10": "gambling",
            "D11": "bedroom", "L": "bedroom", "D13a": "bedroom", "D13b": "bedroom", "D14": "bedroom"}

# ------------------------------------------------------------------ 스프라이트
SS = 1.5          # 슈퍼샘플


class Spr:
    def __init__(self, path, k):
        im = cv2.imread(str(path), cv2.IMREAD_UNCHANGED).astype(np.float32)
        im[..., :3] *= im[..., 3:4] / 255.0
        h, w = im.shape[:2]
        self.h0 = h
        nw, nh = max(2, int(w * k)), max(2, int(h * k))
        self.img = cv2.resize(im, (nw, nh), interpolation=cv2.INTER_CUBIC if k > 1 else cv2.INTER_AREA)
        self.img = np.clip(self.img, 0, 255)
        self.h, self.w = self.img.shape[:2]
        a = self.img[..., 3]
        lo = a[int(self.h * 0.6):]
        cols = lo.sum(0)
        self.cx = float((cols * np.arange(len(cols))).sum() / max(cols.sum(), 1))


def blit(c, sp, x, y, scale=1.0, rot=0.0, flip=False, alpha=1.0, shadow=None, ax=None, ay=None, sy=1.0, sx=1.0):
    """스프라이트를 화면 (x,y) 에 놓는다 (기준점 ax,ay = 스프라이트 안의 점, 기본: 발밑 무게중심)."""
    th, tw = sp.h, sp.w
    if ax is None:
        ax = sp.cx
    if ay is None:
        ay = th
    f = -1.0 if flip else 1.0
    r = math.radians(rot)
    cs, sn = math.cos(r), math.sin(r)
    A = np.array([[cs * scale * sx * f, -sn * scale * sy, 0], [sn * scale * sx * f, cs * scale * sy, 0], [0, 0, 1]], np.float64)
    M = np.array([[1, 0, x], [0, 1, y], [0, 0, 1]], np.float64) @ A @ np.array([[1, 0, -ax], [0, 1, -ay], [0, 0, 1]], np.float64)
    corners = np.array([[0, 0, 1], [tw, 0, 1], [tw, th, 1], [0, th, 1]], np.float64).T
    pts = (M @ corners)[:2]
    pad = 8 + (abs(shadow[0]) + abs(shadow[1]) + 3 * shadow[2] if shadow else 0)
    x0, y0 = int(pts[0].min() - pad), int(pts[1].min() - pad)
    x1, y1 = int(pts[0].max() + pad), int(pts[1].max() + pad)
    cx0, cy0, cx1, cy1 = max(x0, 0), max(y0, 0), min(x1, W), min(y1, H)
    if cx1 <= cx0 or cy1 <= cy0:
        return
    M2 = np.array([[1, 0, -cx0], [0, 1, -cy0], [0, 0, 1]], np.float64) @ M
    src = sp.img
    out = cv2.warpAffine(src, M2[:2], (cx1 - cx0, cy1 - cy0), flags=cv2.INTER_LINEAR,
                         borderMode=cv2.BORDER_CONSTANT, borderValue=(0, 0, 0, 0))
    roi = c[cy0:cy1, cx0:cx1]
    a = out[..., 3] / 255.0
    if shadow:
        dx, dy, blur, st = shadow
        s2 = cv2.GaussianBlur(a.astype(np.float32), (0, 0), max(0.5, blur))
        s2 = cv2.warpAffine(s2, np.float32([[1, 0, dx], [0, 1, dy]]), (s2.shape[1], s2.shape[0]))
        roi *= (1 - s2 * st * alpha)[..., None]
    a = a[..., None]
    roi[:] = roi * (1 - a * alpha) + out[..., :3] * alpha


def contact(c, x, y, rx, ry, a=0.35):
    x0, y0, x1, y1 = int(x - rx - 30), int(y - ry - 30), int(x + rx + 30), int(y + ry + 30)
    cx0, cy0, cx1, cy1 = max(x0, 0), max(y0, 0), min(x1, W), min(y1, H)
    if cx1 <= cx0 or cy1 <= cy0:
        return
    m = np.zeros((cy1 - cy0, cx1 - cx0), np.float32)
    cv2.ellipse(m, (int(x - cx0), int(y - cy0)), (int(max(2, rx)), int(max(2, ry))), 0, 0, 360, 1.0, -1, cv2.LINE_AA)
    m = cv2.GaussianBlur(m, (0, 0), max(3, ry * 0.5))[..., None] * a
    c[cy0:cy1, cx0:cx1] *= (1 - m)


SHEET = {("V", "A"): "ch_violetta_a_key",
         ("V", "B"): "ch_violetta_b_key" if (ASSET / "spr" / "ch_violetta_b_key").exists() else "ch_violetta_b",
         ("V", "S"): "ch_violetta_sick", ("A", ""): "ch_alfredo", ("F", ""): "ch_flora_key", ("G", ""): "ch_gaston", ("N", ""): "ch_annina_key", ("R", ""): "ch_germont"}
TARGET_H = {"V": 430, "A": 442, "F": 430, "G": 442, "N": 408, "R": 452}      # 화면(무대) 키(px)
POSES = {}
for (who, outfit), folder in SHEET.items():
    d = ASSET / "spr" / folder
    h1 = cv2.imread(str(d / "01.png"), cv2.IMREAD_UNCHANGED).shape[0]
    k = TARGET_H[who] / h1
    POSES[(who, outfit)] = {i: Spr(d / f"{i:02d}.png", k * SS) for i in range(1, 7)}
POSE_DIR = {("V", "A"): {2: "L", 4: "L"}, ("V", "B"): {4: "L"}, ("V", "S"): {4: "R", 5: "L"}, ("A", ""): {2: "R", 3: "L", 5: "L", 6: "L"},
            ("F", ""): {2: "L", 5: "R"}, ("G", ""): {2: "L", 6: "R"}, ("N", ""): {4: "L"}, ("R", ""): {2: "L"}}
PROP = {}
_pk = {1: 0.34, 2: 0.30, 3: 0.55, 4: 0.30, 5: 0.35, 6: 0.30, 7: 0.28, 8: 0.30}
for i in range(1, 9):
    PROP[i] = Spr(ASSET / "spr" / "props" / f"{i:02d}.png", _pk[i] * SS)

# ------------------------------------------------------------------ 엑스트라(관객·손님) / 분위기
def load_ex(name):
    d = ASSET / "spr" / name
    if not d.exists():
        return {}
    h1 = cv2.imread(str(d / "01.png"), cv2.IMREAD_UNCHANGED).shape[0]
    k = 430.0 / h1
    out = {}
    for i in range(1, 7):
        sp = Spr(d / f"{i:02d}.png", k * SS)
        sp.img[..., :3] *= 0.9
        out[i] = sp
    return out


EX = {"g": load_ex("ex_guests"), "d": load_ex("ex_dance"), "x": load_ex("ex_gamblers")}
# (시트, 번호, x, 발밑y, 크기, 동작, 위상, 좌우반전, 끝까지 남김)
SALON_X = [("d", 1, 150, 622, .62, "dance", 0.0, False, 0), ("d", 3, 470, 616, .60, "dance", 1.7, True, 0),
           ("d", 5, 800, 622, .62, "dance", 3.1, False, 0), ("d", 2, 1130, 618, .62, "dance", 4.4, True, 0),
           ("g", 1, 55, 598, .60, "sway", .5, False, 0), ("g", 2, 300, 596, .56, "sway", 1.2, True, 0),
           ("g", 3, 640, 592, .58, "sway", 2.3, False, 0), ("g", 4, 985, 598, .58, "sway", .9, True, 0),
           ("g", 5, 1235, 600, .60, "sway", 2.0, True, 0), ("g", 6, 0, 606, .58, "walk", 0.0, False, 0)]
GAMB_X = [("x", 4, 70, 612, .62, "sway", .4, False, 0), ("x", 5, 215, 606, .60, "sway", 1.3, False, 0),
          ("x", 1, 1185, 606, .60, "sway", 2.2, True, 0), ("x", 3, 1245, 612, .62, "sway", .8, True, 0),
          ("x", 2, 700, 602, .56, "sway", 1.9, False, 0), ("x", 6, 470, 598, .56, "sway", 3.0, False, 0)]
T_PARTY_END = None


def ex_alpha(t, keep, scene):
    if scene == "salon":
        te = ITEMS[KEYIDX[("b", "D3")]]["t0"] - 0.3
        if keep or t < te:
            return 1.0
        return 1 - sm((t - te) / 1.5)
    return 1.0


def draw_extras(c, t, bg, cam, z):
    if bg == "salon":
        lst, key = SALON_X, "salon"
    elif bg == "gambling":
        lst, key = GAMB_X, "gambling"
    else:
        return
    t130 = ITEMS[KEYIDX[("n", 130)]]["t0"] + 1.0
    for sh, idx, x, fy_, rel, anim, ph, fl, keep in sorted(lst, key=lambda e: e[3]):
        sp = EX[sh].get(idx)
        if sp is None:
            continue
        al = ex_alpha(t, keep, key)
        if al <= 0.01:
            continue
        rot, dx, dy, sy_ = 0.0, 0.0, 0.0, 1.0
        if anim == "dance":
            w_ = t * 2.6 + ph
            rot = 5 * math.sin(w_)
            dy = -abs(math.sin(w_)) * 9
            dx = 22 * math.sin(t * 0.8 + ph)
            sy_ = 1 + 0.02 * math.sin(2 * w_)
        elif anim == "walk":
            dx = ((t * 40) % 1500) - 110
            x = 0
            fl = False
            dy = -abs(math.sin(t * 7)) * 5
            rot = 2 * math.sin(t * 7)
        else:
            rot = 1.6 * math.sin(t * 1.5 + ph)
            dy = -abs(math.sin(t * 2.1 + ph)) * 3
        if key == "gambling" and t >= t130:
            pp = pop(t, t130, 0.6)
            sy_ += 0.06 * pp
            dx += 5 * math.sin(t * 30) * max(0, 1 - (t - t130) / 1.4)
        sx_, sy2 = to_screen(x + dx, fy_ + dy, cam)
        if sx_ < -150 or sx_ > W + 150:
            continue
        contact(c, sx_, sy2 - 2, 42 * z * rel * 1.4, 6 * z, 0.28 * al)
        blit(c, sp, sx_, sy2, scale=z / SS * rel, rot=rot, flip=fl, alpha=al, sy=sy_)


CONF_COL = [(70, 70, 235), (60, 200, 250), (230, 150, 60), (90, 220, 120), (200, 90, 220), (250, 250, 250)]
CRNG = np.random.RandomState(21)
CONF = CRNG.rand(90, 6)
NOTE_IMG = []
for ch_, col_ in [("♪", (120, 200, 250)), ("♫", (250, 250, 250)), ("♪", (90, 150, 240)), ("♬", (140, 230, 255))]:
    im_ = Image.new("RGBA", (64, 64), (0, 0, 0, 0))
    ImageDraw.Draw(im_).text((32, 32), ch_, font=ImageFont.truetype("C:/Windows/Fonts/seguisym.ttf", 52), fill=col_[::-1] + (255,), anchor="mm")
    NOTE_IMG.append(np.array(im_).astype(np.float32))


def party_amount(t, bg):
    if bg != "salon":
        return 0.0
    ta = T_OPEN0 + 1.5
    tb = ITEMS[KEYIDX[("b", "D3")]]["t0"]
    if t < ta or t > tb + 1:
        return 0.0
    return sm((t - ta) / 2.0) * (1 - sm((t - tb) / 1.0))


def draw_party_fx(c, t, bg):
    a = party_amount(t, bg)
    if a <= 0.01:
        return
    n = int(len(CONF) * a)
    for k in range(n):
        sx_, ph, sp_, sz, ci, rr = CONF[k]
        u = (t * (0.07 + 0.08 * sp_) + ph) % 1.0
        px = sx_ * 1280 + math.sin(t * 1.3 + k) * 35
        py = u * 820 - 50
        cv2.ellipse(c, (int(px), int(py)), (int(5 + 3 * sz), int(2 + 2 * sz)), (t * 150 * (rr + .3) + k * 40) % 360, 0, 360,
                    CONF_COL[int(ci * 6) % 6], -1, cv2.LINE_AA)
    for k in range(7):
        u = (t * 0.06 + k * 0.143) % 1.0
        px = 120 + k * 170 + math.sin(t * 0.9 + k * 2) * 40
        py = 560 - u * 420
        al_ = math.sin(u * math.pi) * a * 0.9
        nimg = NOTE_IMG[k % 4]
        x0, y0 = int(px) - 32, int(py) - 32
        if 0 <= x0 < W - 64 and 0 <= y0 < H - 64:
            roi = c[y0:y0 + 64, x0:x0 + 64]
            aa = nimg[..., 3:4] / 255.0 * al_
            roi[:] = roi * (1 - aa) + nimg[..., :3] * aa


GL = json.load(open(ASSET / "glance.json")) if (ASSET / "glance.json").exists() else {}
DEF_DIR = {"V": "L", "A": "R", "F": "L", "G": "L", "N": None, "R": None}


def pose_dir(who, outfit, pose):
    d = POSE_DIR.get((who, outfit), {}).get(pose)
    if d:
        return d
    v = GL.get(f"{SHEET[(who, outfit)]}/{pose}")
    if v is not None and abs(v) >= 0.15:
        return "L" if v < 0 else "R"
    return DEF_DIR.get(who)


SICK_MAP = {1: 1, 2: 1, 3: 3, 4: 4, 5: 3, 6: 1, 7: 5}
SHEET[("V", "R")] = "ch_violetta_rev"
POSES[("V", "R")] = {i: Spr(ASSET / "spr" / "ch_violetta_rev" / f"{i:02d}.png", (440 / 750) * SS) for i in range(1, 4)}
PAIR = {i: Spr(ASSET / "spr" / "pair_death" / f"{i:02d}.png", (442 / 692) * SS) for i in range(1, 4)}


# ------------------------------------------------------------------ 무대 계획 / 배우 위치
def plan_at(it):
    best = None
    for key, bg, cast in story.STAGE_PLAN:
        idx = KEYIDX.get(key)
        if idx is not None and idx <= it["i"]:
            best = (bg, cast)
    return best or ("salon", {})


def scene_of(it, t):
    """(bg, cast{name:x})"""
    if it["kind"] == "b":
        b = story.BLOCKS[it["id"]]
        ti = turn_index(it, t)
        cast = b["cast"][0][1]
        for k, c in b["cast"]:
            if k <= ti:
                cast = c
        return BLOCK_BG[it["id"]], cast
    return plan_at(it)


def turn_index(it, t):
    ts = it["turns"]
    k = 0
    for j, tr in enumerate(ts):
        if t >= tr["t0"] - 0.15:
            k = j
    return k


# 장면 사건(배우 입퇴장): 각 항목의 시작 시각마다 (bg, cast)
EVENTS = []          # (t, bg, cast)
for it in ITEMS:
    if it["kind"] == "b":
        b = story.BLOCKS[it["id"]]
        for k, c in b["cast"]:
            tt = it["t0"] if k == 0 else it["turns"][k]["t0"] - 0.2
            EVENTS.append((tt, BLOCK_BG[it["id"]], c))
    else:
        bg, c = plan_at(it)
        EVENTS.append((it["t0"], bg, c))
EVENTS.sort(key=lambda e: e[0])
# 같은 시각 중복 제거(앞 것만 유지하지 않고 뒤 것이 이김)
EV = []
for e in EVENTS:
    if EV and abs(EV[-1][0] - e[0]) < 1e-6:
        EV[-1] = e
    else:
        EV.append(e)
# 불필요한 반복 제거: 바뀐 것만
EVENTS = []
for e in EV:
    if not EVENTS or EVENTS[-1][1] != e[1] or EVENTS[-1][2] != e[2]:
        EVENTS.append(e)
EV_T = np.array([e[0] for e in EVENTS])
BG_CHANGES = [EVENTS[i][0] for i in range(1, len(EVENTS)) if EVENTS[i][1] != EVENTS[i - 1][1]]
MOVE = 0.9


def actor_state(who, t):
    """(x or None, moving(0..1))"""
    i = int(np.searchsorted(EV_T, t, side="right")) - 1
    if i < 0:
        return None, 0.0
    te, bg, cast = EVENTS[i]
    prev = EVENTS[i - 1][2] if i > 0 else {}
    x_new = cast.get(who)
    x_old = prev.get(who)
    u = sm((t - te) / MOVE)
    moving = 1.0 if 0 < (t - te) < MOVE else 0.0
    if x_new is None and x_old is None:
        return None, 0.0
    if x_old is None:
        side = -240.0 if x_new < 640 else W + 240.0
        return side + (x_new - side) * u, moving
    if x_new is None:
        side = -240.0 if x_old < 640 else W + 240.0
        if u >= 1.0:
            return None, 0.0
        return x_old + (side - x_old) * u, moving
    return x_old + (x_new - x_old) * u, moving


def bg_at(t):
    i = int(np.searchsorted(EV_T, t, side="right")) - 1
    return EVENTS[max(i, 0)][1]


# ------------------------------------------------------------------ 포즈 / 자세
NARR_POSE = {10: {"V": 2, "F": 2}, 26: {"V": 3}, 41: {"V": 5}, 43: {"V": 5}, 130: {"A": 6}, 131: {"V": 3},
             137: {"V": 5}, 143: {"R": 3}, 157: {"V": 5}, 158: {"V": 5}, 169: {"V": 5, "A": 5}, 66: {"V": 1}}


def current_turn(it, t):
    ts = it["turns"]
    k = None
    for j, tr in enumerate(ts):
        if t >= tr["t0"] - 0.05:
            k = j
    return k


SAD_DEF = {"A": 5, "R": 3, "N": 5}
BLOCK_DEF = {("D2", "V"): 5, ("D10", "V"): 5}


def dflt(who, t):
    return SAD_DEF.get(who, 1) if bg_at(t) == "bedroom" else 1


def pose_of(who, t):
    """(pose, 바뀐 시각)"""
    it = item_at(t)
    if it["kind"] == "b":
        b = story.BLOCKS[it["id"]]
        k = current_turn(it, t)
        if k is None:
            return BLOCK_DEF.get((it["id"], who), dflt(who, t)), it["t0"]
        spk, _, pose, shot = b["turns"][k]
        tr = it["turns"][k]
        if story_spk(it, k) == who:
            return pose, tr["t0"]
        # 말하지 않는 사람: 직전에 말한 포즈를 잠깐 유지, 바로 이어 중립
        for j in range(k - 1, -1, -1):
            if story_spk(it, j) == who:
                if t - it["turns"][j]["t1"] < 1.2 and story.BLOCKS[it["id"]]["turns"][j][2] not in (1,):
                    return story.BLOCKS[it["id"]]["turns"][j][2], it["turns"][j]["t0"]
                break
        return BLOCK_DEF.get((it["id"], who), dflt(who, t)), tr["t0"]
    ov = NARR_POSE.get(it["key"], {})
    return ov.get(who, dflt(who, t)), it["t0"]


def story_spk(it, k):
    return story.BLOCKS[it["id"]]["turns"][k][0]


def speaker_at(t):
    it = item_at(t)
    if it["kind"] != "b":
        return None
    k = current_turn(it, t)
    if k is None:
        return None
    tr = it["turns"][k]
    if t <= tr["t1"] + 0.1:
        return story_spk(it, k)
    return None


# ------------------------------------------------------------------ 음성 에너지
def load_env():
    w = wave.open(str(AUD / "voice.wav"))
    sr = w.getframerate()
    a = np.frombuffer(w.readframes(w.getnframes()), np.int16).astype(np.float32) / 32768
    hop = int(sr / FPS)
    n = len(a) // hop
    e = np.sqrt((a[:n * hop].reshape(n, hop) ** 2).mean(1))
    e = e / (np.percentile(e, 95) + 1e-6)
    return np.clip(np.convolve(e, np.ones(3) / 3, "same"), 0, 1.2)


ENV = load_env()


def env_at(t):
    k = int(round(t * FPS))
    return float(ENV[k]) if 0 <= k < len(ENV) else 0.0


# ------------------------------------------------------------------ 특수 연출 (회전·소품)
def extra_rot(who, t):
    """(회전 deg, dx, dy)"""
    if who == "V":
        for it in ITEMS:
            if it["kind"] == "b" and it["id"] == "D2":
                t0 = it["turns"][0]["t0"]
                t3 = it["turns"][3]["t0"]
                t4 = it["turns"][4]["t0"]
                if t0 <= t < t4 + 1.0:
                    if t < t3:
                        return 62 * sm((t - t0) / 0.9), 0, 0
                    if t < t4:
                        return 62 - 27 * sm((t - t3) / 2.0), 0, 0
                    return 35 * (1 - sm((t - t4) / 0.8)), 0, 0
            if it["kind"] == "n" and it["key"] == 131:
                if it["t0"] + 0.4 <= t < ITEMS[KEYIDX[("n", 132)]]["t0"]:
                    u_ = sm((t - it["t0"] - 0.4) / 1.1); return -84 * u_, 0, -70 * u_
    return 0.0, 0.0, 0.0


FLOOR_ITEMS = {k: ITEMS[v] for k, v in KEYIDX.items()}


def money_events():
    it = ITEMS[KEYIDX[("n", 130)]]
    ev = []
    for k in range(7):
        ev.append((it["t0"] + 1.0 + 0.14 * k, k))
    return ev


MONEY = money_events()
RNG = np.random.RandomState(11)
MONEY_END = [(RNG.uniform(-110, 110), RNG.uniform(-12, 28), RNG.uniform(-60, 60)) for _ in range(7)]


# ------------------------------------------------------------------ 카메라
def addressee_at(t, xs):
    it = item_at(t)
    if it["kind"] != "b":
        return None, None
    k = current_turn(it, t)
    if k is None:
        k = 0
    tu = story.BLOCKS[it["id"]]["turns"]
    spk, shot = tu[k][0], tu[k][3]
    if isinstance(shot, tuple) and shot[0] == "T" and shot[1] in xs and shot[1] != spk:
        return spk, shot[1]
    for j in range(k - 1, -1, -1):
        if tu[j][0] != spk and tu[j][0] in xs:
            return spk, tu[j][0]
    for j in range(k + 1, len(tu)):
        if tu[j][0] != spk and tu[j][0] in xs:
            return spk, tu[j][0]
    return spk, None


def facing_partner(who, t, xs):
    spk, addr = addressee_at(t, xs)
    if spk is not None:
        tgt = addr if who == spk else (spk if spk in xs else None)
        if tgt in xs and tgt != who:
            return xs[tgt]
    cand = [(abs(xs[o] - xs[who]), o) for o in xs if o != who]
    return xs[min(cand)[1]] if cand else 640.0


def cam_target(it, t_seg0, t_seg1, spec, flavor=0):
    tm = (t_seg0 + t_seg1) / 2
    xs = {}
    for n in "VAFGNR":
        x, _ = actor_state(n, tm)
        if x is not None and -60 < x < W + 60:
            xs[n] = x
    bg = bg_at(tm)
    fy = FOOT_Y[bg]
    if spec == "W" or not xs:
        return 640.0, 360.0, 1.0 + 0.0
    if isinstance(spec, tuple) and spec[0] == "C":
        who = spec[1]
        if who in xs:
            return xs[who], fy - 250, 1.2
    if isinstance(spec, tuple) and spec[0] == "T":
        a, b = spec[1], spec[2]
        if a in xs and b in xs and a != b:
            span = abs(xs[a] - xs[b])
            z = max(1.0, min(1.15, 1280 * 0.7 / (span + 380)))
            return (xs[a] + xs[b]) / 2, fy - 230, z
        if a in xs:
            return xs[a], fy - 250, 1.15
    if isinstance(spec, tuple) and spec[0] == "G":     # 무리 전체
        v = list(xs.values())
        span = max(v) - min(v)
        z = max(1.0, min(1.1, 1280 * 0.75 / (span + 360)))
        return (max(v) + min(v)) / 2, fy - 230, z
    return 640.0, 360.0, 1.0


def build_shots():
    shots = []      # (t0, t1, spec)
    nflavor = 0
    for it in ITEMS:
        if it["kind"] == "b":
            b = story.BLOCKS[it["id"]]
            turns = it["turns"]
            for k, tr in enumerate(turns):
                t0 = tr["t0"] if k > 0 else it["t0"]
                t1 = turns[k + 1]["t0"] if k + 1 < len(turns) else it["t1"] + 0.1
                shot = b["turns"][k][3]
                spk = b["turns"][k][0]
                if shot == "W":
                    spec = "W"
                elif shot[0] == "C":
                    spec = ("C", spk)
                else:
                    spec = ("T", spk, shot[1])
                # 긴 줄(> 8초)은 중간에 샷을 바꾼다
                if t1 - t0 > 8.5:
                    mid = (t0 + t1) / 2
                    shots.append((t0, mid, spec))
                    other = ("T", spk, shot[1]) if (shot != "W" and shot[0] == "T") else ("G",)
                    if spec[0] == "C" if isinstance(spec, tuple) else False:
                        other = ("G",)
                    shots.append((mid, t1, other if spec != "W" else ("C", spk)))
                else:
                    shots.append((t0, t1, spec))
        else:
            dur = it["t1"] - it["t0"]
            n = 1 if dur < 9.0 else 2
            for j in range(n):
                a = it["t0"] + dur * j / n
                b = it["t0"] + dur * (j + 1) / n
                nflavor += 1
                spec = ("G",) if nflavor % 2 != 0 else "W"
                if isinstance(it["key"], int) and 9 <= it["key"] <= 23:
                    spec = ("P", 1 if (nflavor + j) % 2 else -1)
                if it["key"] in (131, 132, 24, 25):
                    spec = "W"
                if it["key"] in (114, 115, 116):
                    spec = ("T", "A", "G")
                shots.append((a, b, spec))
    return shots


SHOTS = build_shots()
SHOT_T0 = np.array([s[0] for s in SHOTS])


def camera(t):
    i = int(np.searchsorted(SHOT_T0, t, side="right")) - 1
    i = max(0, min(i, len(SHOTS) - 1))
    t0, t1, spec = SHOTS[i]
    it = item_at(t)

    def state(idx, tt):
        a, b, sp = SHOTS[idx]
        cx, cy, z = cam_target(it, a, b, sp)
        u = min(1.0, max(0.0, (tt - a) / max(0.5, b - a)))
        if isinstance(sp, tuple) and sp[0] == "P":
            return 640 + sp[1] * (u - 0.5) * 440, 380, 1.1
        return cx + (u - 0.5) * 18, cy, z * (1 + 0.03 * u)
    cur = state(i, t)
    if i > 0:
        prev = state(i - 1, SHOTS[i - 1][1])
        k = sm((t - t0) / 0.65)
        cur = tuple(p + (c - p) * k for p, c in zip(prev, cur))
    cx, cy, z = cur
    z = max(1.0, z)
    cx = min(max(cx, 640 / z), 1280 - 640 / z)
    cy = min(max(cy, 360 / z), 720 - 360 / z)
    return cx, cy, z


# ------------------------------------------------------------------ 자막
def _subfont():
    import os
    for p_ in (ROOT / "fonts" / "NanumBarunpenB.ttf", ROOT / "fonts" / "NanumBarunpenR.ttf",
               "C:/Windows/Fonts/NanumBarunpenB.ttf", "C:/Windows/Fonts/NanumBarunpen.ttf", "C:/Windows/Fonts/NanumBarunPen-Bold.ttf"):
        if os.path.exists(str(p_)):
            return str(p_)
    return "C:/Windows/Fonts/malgunbd.ttf"


SUBFONT = _subfont()
FONT = ImageFont.truetype(SUBFONT, 36)
FSM = ImageFont.truetype(SUBFONT, 27)
FTITLE = ImageFont.truetype("C:/Windows/Fonts/malgunbd.ttf", 84)
FTITLE2 = ImageFont.truetype("C:/Windows/Fonts/malgunbd.ttf", 38)


def wrap(text, maxw, font):
    d = ImageDraw.Draw(Image.new("RGB", (4, 4)))
    lines, cur = [], ""
    for w_ in text.split(" "):
        trial = (cur + " " + w_).strip()
        if d.textlength(trial, font=font) <= maxw:
            cur = trial
        else:
            if cur:
                lines.append(cur)
            cur = w_
    if cur:
        lines.append(cur)
    return lines


def pages(text, maxc=64):
    text = text.strip()
    if len(text) <= maxc:
        return [text]
    # 문장부호 기준으로 나눈다
    parts = re.split(r"(?<=[\.\!\?…])\s+", text)
    out, cur = [], ""
    for p in parts:
        if len(cur) + len(p) + 1 <= maxc or not cur:
            cur = (cur + " " + p).strip()
        else:
            out.append(cur)
            cur = p
    if cur:
        out.append(cur)
    res = []
    for p in out:
        while len(p) > maxc + 10:
            cut = p.rfind(" ", 0, maxc)
            cut = cut if cut > 10 else maxc
            res.append(p[:cut].strip())
            p = p[cut:].strip()
        res.append(p)
    return res


AV_SHEET = {"V": "ch_violetta_a_key", "A": "ch_alfredo", "F": "ch_flora_key", "G": "ch_gaston", "N": "ch_annina_key", "R": "ch_germont"}
# 인물별 자막바 모양·색: (바깥 틀 색, 둥글기, 모서리 깎기 여부)
BAR_STYLE = {"V": ((232, 112, 156), 33, False), "A": ((64, 112, 205), 12, False), "F": ((226, 160, 38), 26, False),
             "G": ((146, 86, 206), 6, True), "N": ((84, 166, 88), 20, False), "R": ((104, 104, 116), 5, False),
             None: ((96, 62, 58), 14, False)}
BAR_H = 62          # 바 높이(글자 위아래만 채움)
AV_H = 92           # 아바타 높이(바 위로 튀어나옴)
AV_W = 88
NAME_W = 150      # 이름표 칸 폭(모든 인물 같게 → 아바타 위치 고정)
MIN_BW = 940      # 자막바 최소 가로


@functools.lru_cache(maxsize=8)
def avatar(spk):
    """머리~어깨 컷아웃(흰 테두리+그림자) — 자막바를 넘어 입체감"""
    from PIL import ImageFilter
    im = Image.open(ASSET / "spr" / AV_SHEET[spk] / "01.png").convert("RGBA")
    bb = im.getchannel("A").point(lambda v: 255 if v > 40 else 0).getbbox()
    x0, y0, x1, y1 = bb
    hh = (y1 - y0) * 0.27
    top = im.crop((x0, y0, x1, int(y0 + hh)))
    ab = np.array(top.getchannel("A")) > 40
    cx = int(np.nonzero(ab.any(0))[0].mean()) if ab.any() else top.size[0] // 2
    bw = int(hh * AV_W / AV_H)
    top = top.crop((cx - bw // 2, 0, cx + bw // 2, int(hh)))
    k = 3
    top = top.resize((AV_W * k, AV_H * k), Image.LANCZOS)
    al = top.getchannel("A")
    out = al.filter(ImageFilter.MaxFilter(13)).filter(ImageFilter.GaussianBlur(1.2))
    white = Image.new("RGBA", top.size, (255, 255, 255, 255)); white.putalpha(out)
    sh = Image.new("RGBA", top.size, (0, 0, 0, 255)); sh.putalpha(out.filter(ImageFilter.GaussianBlur(9)).point(lambda v: int(v * 0.5)))
    can = Image.new("RGBA", (top.size[0] + 40, top.size[1] + 40), (0, 0, 0, 0))
    can.alpha_composite(sh, (24, 30)); can.alpha_composite(white, (20, 20)); can.alpha_composite(top, (20, 20))
    return can.resize((can.size[0] // k, can.size[1] // k), Image.LANCZOS)


def _bar_shape(d, box, r, chamfer, fill, outline=None, width=0):
    x0, y0, x1, y1 = box
    if chamfer:
        c = 12
        pts = [(x0 + c, y0), (x1 - c, y0), (x1, y0 + c), (x1, y1 - c), (x1 - c, y1), (x0 + c, y1), (x0, y1 - c), (x0, y0 + c)]
        d.polygon(pts, fill=fill, outline=outline, width=width)
    else:
        d.rounded_rectangle(box, r, fill=fill, outline=outline, width=width)


def line_pages(spk, text):
    """한 쪽 = 한 줄 (두 줄 이상이면 줄 단위로 끊어 전환)"""
    d0 = ImageDraw.Draw(Image.new("RGB", (4, 4)))
    nw = NAME_W if spk else 0
    maxw = W - 2 * 90 - nw - 56
    return _line_pages(text.strip(), int(maxw))


@functools.lru_cache(maxsize=512)
def _line_pages(text, maxw):
    return wrap(text, maxw, FONT) or [text]


@functools.lru_cache(maxsize=64)
def sub_band(spk, text):
    """하단 자막 바(한 줄): (y0, rgba float32 (h, W, 4))"""
    col, rad, chamfer = BAR_STYLE[spk]
    d0 = ImageDraw.Draw(Image.new("RGB", (4, 4)))
    nm = story.NAMES[spk] if spk else None
    nw = NAME_W if nm else 0
    tw = int(d0.textlength(text, font=FONT))
    avw = 0
    over = (AV_H + 13 - 18) if spk else 0             # 바 위로 튀어나오는 높이(아바타 아래 18px 만 바와 겹침)
    bw = max(MIN_BW, nw + tw + 70)
    x0 = (W - bw) // 2
    img = Image.new("RGBA", (W, BAR_H + over + 8), (0, 0, 0, 0))
    d = ImageDraw.Draw(img)
    y0 = over
    # 그림자
    sh = Image.new("RGBA", img.size, (0, 0, 0, 0))
    ImageDraw.Draw(sh).rounded_rectangle((x0 + 3, y0 + 6, x0 + bw + 3, y0 + BAR_H + 6), rad, fill=(0, 0, 0, 90))
    from PIL import ImageFilter
    img.alpha_composite(sh.filter(ImageFilter.GaussianBlur(5)))
    d = ImageDraw.Draw(img)
    _bar_shape(d, (x0, y0, x0 + bw, y0 + BAR_H), rad, chamfer, col + (255,))
    if spk == "R":
        _bar_shape(d, (x0 + 5, y0 + 5, x0 + bw - 5, y0 + BAR_H - 5), 3, False, None, (230, 230, 235, 255), 2)
    ix0 = x0 + avw + nw
    _bar_shape(d, (ix0, y0 + 7, x0 + bw - 8, y0 + BAR_H - 7), max(4, rad - 8), chamfer, (255, 252, 246, 255))
    if nm:
        d.text((x0 + nw / 2, y0 + BAR_H / 2 + 8), nm, font=FSM, fill=(255, 255, 255, 255), anchor="mm",
               stroke_width=3, stroke_fill=tuple(int(c * 0.55) for c in col) + (255,))
    ty = y0 + BAR_H / 2 + 1
    d.text(((ix0 + x0 + bw - 8) / 2, ty), text, font=FONT, fill=(28, 20, 22, 255), anchor="mm")
    if spk:
        av = avatar(spk)
        img.alpha_composite(av, (int(x0 + nw / 2 - av.size[0] / 2), y0 + 18 - av.size[1]))
    return H - img.size[1] - 14, np.array(img).astype(np.float32)


SUB_OVR = {1: [("안녕하세요 여러분.", 1.55, 3.8), ("음오아예, 오페라 읽어주는 선생님입니다.", 6.3, 10.8)],
           2: [("오늘 읽어드릴 오페라는 베르디의 라 트라비아타에요.", 11.1, 14.6)]}


def sub_for(t):
    it = item_at(t)
    if t < 15.0:
        for lst_ in SUB_OVR.values():
            for txt, a, b in lst_:
                if a <= t <= b:
                    return (None, txt, min(1, (t - a) / 0.12) * min(1, (b - t) / 0.15))
        if t < 14.8:
            return None
    if it["kind"] == "n":
        if not it["text"]:
            return None
        a, b = it["sp0"] - 0.1, it["sp1"] + 0.3
        if not (a <= t <= b):
            return None
        ps = line_pages(None, it["text"])
        if len(ps) == 1:
            return (None, ps[0], min(1, (t - a) / 0.12) * min(1, (b - t) / 0.15))
        tot = sum(len(p) for p in ps)
        acc = 0.0
        for p in ps:
            pa = a + (b - a) * acc / tot
            acc += len(p)
            pb = a + (b - a) * acc / tot
            if pa <= t <= pb:
                return (None, p, min(1, (t - pa) / 0.12) * min(1, (pb - t) / 0.15))
        return None
    k = current_turn(it, t)
    if k is None:
        return None
    tr = it["turns"][k]
    a, b = tr["t0"] - 0.05, tr["t1"] + 0.25
    if not (a <= t <= b):
        return None
    spk = story_spk(it, k)
    text = story.BLOCKS[it["id"]]["turns"][k][1]
    ps = line_pages(spk, text)
    tot = sum(len(p) for p in ps)
    acc = 0.0
    for p in ps:
        pa = a + (b - a) * acc / tot
        acc += len(p)
        pb = a + (b - a) * acc / tot
        if pa <= t <= pb:
            return (spk, p, min(1, (t - pa) / 0.1) * min(1, (pb - t) / 0.12))
    return None


# ------------------------------------------------------------------ 커튼 / 카드
STAGE = Curtain(W, H)
T_OPEN0 = ITEMS[KEYIDX[("n", 8)]]["t0"] + (ITEMS[KEYIDX[("n", 8)]]["t1"] - ITEMS[KEYIDX[("n", 8)]]["t0"]) * 0.55
T_CLOSE0 = ITEMS[KEYIDX[("n", 169)]]["t1"] - 2.6
CARDS = {2: "title", 3: "couple", 4: "couple", 5: "couple", 6: "father",
         170: "auto", 171: "flop", 172: "revise", 173: "hit", 174: "era", 175: "era", 176: "era",
         177: "cast", 178: "cast", 179: "cast", 180: "cast", 181: "cast", 182: "cast", 183: "cast"}
CARD_RANGES = []        # (t0, t1, pic)
for k, p in CARDS.items():
    it = ITEMS[KEYIDX[("n", k)]]
    if CARD_RANGES and CARD_RANGES[-1][2] == p and abs(CARD_RANGES[-1][1] - it["t0"]) < 0.8:
        CARD_RANGES[-1] = (CARD_RANGES[-1][0], it["t1"], p)
    else:
        CARD_RANGES.append((it["t0"] + 0.2, it["t1"], p))
CARD_RANGES[-1] = (CARD_RANGES[-1][0], T_TOTAL, CARD_RANGES[-1][2])


def open_frac(t):
    return sm((t - T_OPEN0) / 3.0) * (1 - sm((t - T_CLOSE0) / 2.4))


def draw_card(c, pic, t, t0, t1, idx):
    u = (t - t0)
    sc = 1.0 + 0.06 * pop(t, t0, 0.6) * 2
    ent = sm(u / 0.55)
    ext = 1 - sm((t - (t1 - 0.35)) / 0.35)
    k = ent * ext
    if k <= 0.01:
        return
    img = PIC[pic]
    bw, bh = 800, 450
    card = np.full((bh + 40, bw + 40, 3), 238, np.float32)
    card[20:20 + bh, 20:20 + bw] = img
    ang = (-2.2 if idx % 2 == 0 else 2.0)
    cy = 395 + (1 - ent) * 420
    S = 0.86 * (0.85 + 0.15 * k) * sc
    r = math.radians(ang)
    M = np.array([[math.cos(r) * S, -math.sin(r) * S, 640 - (bw + 40) / 2 * math.cos(r) * S + (bh + 40) / 2 * math.sin(r) * S],
                  [math.sin(r) * S, math.cos(r) * S, cy - (bw + 40) / 2 * math.sin(r) * S - (bh + 40) / 2 * math.cos(r) * S]], np.float32)
    m = np.ones((bh + 40, bw + 40), np.float32)
    wc = cv2.warpAffine(card, M, (W, H), flags=cv2.INTER_LINEAR, borderMode=cv2.BORDER_CONSTANT, borderValue=(0, 0, 0))
    wm = cv2.warpAffine(m, M, (W, H), flags=cv2.INTER_LINEAR, borderMode=cv2.BORDER_CONSTANT, borderValue=0)
    sh = cv2.warpAffine(wm, np.float32([[1, 0, 10], [0, 1, 14]]), (W, H))
    sh = cv2.GaussianBlur(sh, (0, 0), 9)
    c *= (1 - sh[..., None] * 0.55 * k)
    a = wm[..., None] * k
    c[:] = c * (1 - a) + wc * a


def draw_title(c, t):
    T0 = ITEMS[KEYIDX[("n", 1)]]
    t1 = ITEMS[KEYIDX[("n", 2)]]["t0"]
    a = sm((t - T0["t0"]) / 0.8) * (1 - sm((t - (t1 + 0.4)) / 0.6))
    if a <= 0.01:
        return
    img = Image.new("RGBA", (W, 330), (0, 0, 0, 0))
    d = ImageDraw.Draw(img)
    d.text((W / 2, 110), "오페라  라 트라비아타", font=FTITLE, fill=(255, 226, 140, 255), anchor="mm", stroke_width=5, stroke_fill=(70, 20, 20, 255))
    d.text((W / 2, 185), "베르디  ·  오페라 읽어주는 선생님", font=FTITLE2, fill=(255, 245, 225, 255), anchor="mm", stroke_width=3, stroke_fill=(70, 20, 20, 255))
    arr = np.array(img).astype(np.float32)
    al = arr[..., 3:4] / 255.0 * a
    y0 = 20
    roi = c[y0:y0 + 330]
    roi[:] = roi * (1 - al) + arr[..., :3][..., ::-1] * al


# ------------------------------------------------------------------ 한 프레임
rng = np.random.RandomState(5)
GRAIN = (rng.normal(0, 1, (H, W)).astype(np.float32) * 2.5)[..., None]
yy, xx = np.mgrid[0:H, 0:W]
VIG = np.clip((1 - 0.42 * (((xx - W / 2) / (W / 2)) ** 2 + ((yy - H / 2) / (H / 2)) ** 2) ** 1.2), 0.55, 1.0).astype(np.float32)[..., None]
DUST = rng.rand(40, 4)
PETAL = rng.rand(26, 4)
TINT = {"salon": (1.0, 0.97, 0.95), "country": (1.0, 1.0, 1.0), "gambling": (0.9, 0.93, 0.98), "bedroom": (0.92, 0.9, 0.88)}


def draw_bg(c, name, cx, cy, z):
    s = z * 1280 / 1600.0
    tx = 640 - cx * z
    ty = 360 - cy * z
    M = np.float32([[s, 0, tx], [0, s, ty]])
    out = cv2.warpAffine(BG[name], M, (W, H), flags=cv2.INTER_LINEAR, borderMode=cv2.BORDER_REPLICATE)
    c[:] = out


def to_screen(x, y, cam):
    cx, cy, z = cam
    return (x - cx) * z + 640, (y - cy) * z + 360


def focus(t):
    """세로 쇼츠 카메라: 말하는 사람이 화면에 서 있는 x (말하는 사람이 없으면 화면 가운데). 카메라(camera)가 이미 부드러워서 그대로 씀."""
    spk = speaker_at(t)
    x = actor_state(spk, t)[0] if spk else None
    if x is None:
        return 640
    return min(max(to_screen(x, 0, camera(t))[0], 0), W)


def sub_for_kit(t):
    """세로 자막: (이름, RGB 색, 대사, 투명도, 아바타) 또는 None  (가로 자막 sub_for 와 같은 대사·시각·아바타)"""
    sb = sub_for(t)
    if not sb:
        return None
    spk, text, al = sb
    return (story.NAMES[spk] if spk else ""), (BAR_STYLE[spk][0] if spk else (255, 226, 150)), text, al, (avatar(spk) if spk else None)


def frame(t, subs=True):
    """subs=False 는 세로 쇼츠용(자막은 shorts_kit 이 세로용으로 따로 올림)."""
    c = np.zeros((H, W, 3), np.float32)
    cam = camera(t)
    _m0 = MONEY[0][0]
    if _m0 <= t < _m0 + 0.8:       # 돈을 던질 때 화면이 쿵 흔들림
        _u = 1 - (t - _m0) / 0.8
        cam = (cam[0] + 16 * math.sin(t * 58) * _u, cam[1] + 10 * math.cos(t * 49) * _u, cam[2])
    cx, cy, z = cam
    bg = bg_at(t)
    draw_bg(c, bg, cx, cy, z)
    tint = np.array(TINT[bg], np.float32)
    c *= tint
    fy = FOOT_Y[bg]
    spk = speaker_at(t)
    draw_extras(c, t, bg, cam, z)

    # 배우 상태
    acts = []
    xs = {}
    for n in "VAFGNR":
        x, mv = actor_state(n, t)
        if x is not None:
            xs[n] = x
            acts.append((n, x, mv))
    # 돈(떨어진 것)은 배우 아래에
    # 그리기: 말하는 사람이 앞
    fainting = abs(extra_rot("V", t)[0]) > 1.0
    acts.sort(key=lambda a: (a[0] == spk, a[0] == "V" and fainting, a[1]))
    d14 = ITEMS[KEYIDX[("b", "D14")]]
    t_rev = d14["turns"][2]["t0"]
    t_lie = d14["t1"] + 0.2
    lying = False
    t_d14_1 = d14["turns"][1]["t0"]
    t169 = ITEMS[KEYIDX[("n", 169)]]["t0"]
    pair_idx = None
    if bg == "bedroom":
        if t_d14_1 - 0.2 <= t < t_rev - 0.2:
            pair_idx = 1
        elif t >= t_lie:
            pair_idx = 2 if t < t169 + 3.5 else 3
    for n, x, mv in acts:
        if pair_idx and n in ("V", "A"):
            continue
        outfit = ""
        if n == "V":
            outfit = story.V_OUTFIT[bg]
        pose, tch = pose_of(n, t)
        if n == "V" and outfit == "S":
            if lying:
                outfit, pose = "S", 6
            elif pose == 6 and t_rev - 0.3 <= t < t_lie:
                outfit, pose = "R", (1 if t < t_rev + 1.6 else (2 if t < t_rev + 0.6 * (t_lie - t_rev) else 3))
            else:
                pose = SICK_MAP.get(pose, 1)
        sp = POSES[(n, outfit)][pose]
        want_x = facing_partner(n, t, xs)
        pd = pose_dir(n, outfit, pose)
        flip = False
        if pd:
            want = "R" if want_x > x else "L"
            flip = pd != want
        if n == "V" and outfit == "S" and pose == 6:
            flip = True
        rot_e, dx_e, dy_e = extra_rot(n, t)
        if flip:
            rot_e = rot_e
        e = np.mean([env_at(t - 0.03 * k) for k in range(4)]) if n == spk else 0.0
        bob = abs(math.sin(t * 9 + (ord(n) % 7))) * 12 * mv
        idle = math.sin(t * 1.4 + ((ord(n) % 10))) * 0.5
        hop = -e * 7
        pp = pop(t, tch, 0.4) if tch > 0.5 else 0.0
        sy = 1 + e * 0.035 + pp * 0.045 + 0.004 * math.sin(t * 1.9)
        sx = 1 - e * 0.015 - pp * 0.02
        sxp, syp = to_screen(x + dx_e, fy + dy_e - bob + hop * 0, cam)
        syp += 0.0
        scale = z / SS
        contact(c, sxp, syp - 2, 90 * z * 0.6, 10 * z, 0.38)
        if n == "V" and outfit == "S" and pose == 6:
            blit(c, sp, sxp - 10 * z, syp - 50 * z, scale=scale, flip=True, ax=sp.w / 2, shadow=(6 * z, -3 * z, 4 * z, 0.30))
            continue
        blit(c, sp, sxp, syp, scale=scale, rot=rot_e + idle + (math.sin(t * 8) * e * 0.8) + (math.sin(t * 9) * 3 * mv),
             flip=flip, sy=sy, sx=sx, shadow=(6 * z, -3 * z, 4 * z, 0.30))

    if pair_idx:
        e_ = np.mean([env_at(t - 0.03 * k) for k in range(4)]) if spk == "V" else 0.0
        sxp_, syp_ = to_screen(660, fy, cam)
        contact(c, sxp_, syp_ - 2, 110 * z * 0.6, 10 * z, 0.38)
        blit(c, PAIR[pair_idx], sxp_, syp_, scale=z / SS, sy=1 + e_ * 0.03, shadow=(6 * z, -3 * z, 4 * z, 0.30))

    t_c0 = ITEMS[KEYIDX[("n", 114)]]["t0"]
    t_c1 = t_c0 + 6.5
    if bg == "gambling" and t_c0 <= t < t_c1:
        ax_c, _ = actor_state("A", t)
        if ax_c is not None:
            per = 1.2
            for k in range(3):
                tt = (t - t_c0 + k * per / 3) % per
                u = tt / per
                rnd_ = int((t - t_c0 + k * per / 3) / per)
                sx0, sy0 = ax_c - 40, fy - 215
                tx, ty = 1085 + 45 * math.sin(k * 2.1 + rnd_ * 1.7), 598 + 10 * k
                px = sx0 + (tx - sx0) * u
                py = sy0 + (ty - sy0) * u - math.sin(u * math.pi) * 70
                sxp, syp = to_screen(px, py, cam)
                blit(c, PROP[6], sxp, syp, scale=z / SS * 0.4, rot=u * 540 * (1 if k % 2 else -1), ax=PROP[6].w / 2, ay=PROP[6].h / 2,
                     alpha=min(1.0, (1 - u) * 6, u * 8), shadow=(3, 3, 2, 0.25))
            ncoin = min(9, 1 + int((t - t_c0) / 1.0))
            for j in range(ncoin):
                cx_, cy_ = to_screen(1150 + (j % 3) * 16, 596 - (j // 3) * 11, cam)
                blit(c, PROP[7], cx_, cy_, scale=z / SS * 0.42, ax=PROP[7].w / 2, ay=PROP[7].h, shadow=(2, 2, 2, 0.25))

    # 돈 던지기
    for (ts, k) in MONEY:
        if ts <= t < ts + 9.0:
            m_al = float(min(1.0, (ts + 9.0 - t) / 1.5))
            ax_, _ = actor_state("A", ts)
            vx_, _ = actor_state("V", ts)
            if ax_ is None:
                ax_ = 620.0
            if vx_ is None:
                vx_ = 940.0
            u = min(1.0, (t - ts) / 0.9)
            ex, ey, er = MONEY_END[k]
            dirn = 1 if vx_ > ax_ else -1
            x0, y0 = ax_ + 60 * dirn, fy - 250
            x1, y1 = vx_ + ex, fy + ey - 6
            px = x0 + (x1 - x0) * u
            py = y0 + (y1 - y0) * u - math.sin(u * math.pi) * 180
            rot = er + u * 540 * (1 if k % 2 else -1) * (1 - u * 0.9)
            sxp, syp = to_screen(px, py, cam)
            blit(c, PROP[4], sxp, syp, scale=z / SS * 0.8, rot=rot, ax=PROP[4].w / 2, ay=PROP[4].h / 2, alpha=m_al, shadow=(4, 4, 3, 0.3))

    # 목걸이
    itn = ITEMS[KEYIDX[("b", "D13b")]]
    if itn["turns"][5]["t0"] - 0.2 <= t:
        t5 = itn["turns"][5]["t0"] + 0.8
        tend = itn["t1"] + 0.3
        vx_, _ = actor_state("V", t)
        ax_, _ = actor_state("A", t)
        itd = ITEMS[KEYIDX[("b", "D14")]]
        if t <= itd["t1"] + 1.0 and vx_ is not None and ax_ is not None:
            u = sm((t - t5) / max(0.8, tend - t5 + 1.0))
            px = (vx_ + 70) + (ax_ - 40 - (vx_ + 70)) * u
            py = fy - 190 - 20 * math.sin(u * math.pi)
            sxp, syp = to_screen(px, py, cam)
            blit(c, PROP[5], sxp, syp, scale=z / SS * 0.9, rot=8 * math.sin(t * 2), ax=PROP[5].w / 2, ay=PROP[5].h * 0.2, shadow=(3, 3, 2, 0.3))

    # 먼지/꽃잎
    if bg in ("salon", "gambling"):
        for k in range(30):
            px = (DUST[k, 0] * 1280 + math.sin(t * 0.3 + k) * 30) % 1280
            py = (DUST[k, 1] * 720 - t * (6 + 10 * DUST[k, 2])) % 720
            cv2.circle(c, (int(px), int(py)), 1 + (k % 2), (190, 225, 250), -1, cv2.LINE_AA)
    itx = item_at(t)
    if (itx["kind"] == "b" and itx["id"] == "D14" and t > itx["turns"][2]["t0"] + 1.0) or (itx["kind"] == "n" and itx["key"] == 169):
        tt0 = ITEMS[KEYIDX[("b", "D14")]]["turns"][2]["t0"]
        for k in range(26):
            u = ((t - tt0) * 0.12 + PETAL[k, 0]) % 1.0
            px = PETAL[k, 1] * 1280 + math.sin(u * 9 + k) * 50
            py = u * 760 - 40
            cv2.ellipse(c, (int(px), int(py)), (6, 3 + k % 3), (u * 400 + k * 30) % 360, 0, 360, (60, 40, 210), -1, cv2.LINE_AA)

    draw_party_fx(c, t, bg)

    # 임종 장면: 비올레타에게만 조명이 모이고 둘레는 어두워짐
    t_sp0 = d14["turns"][1]["t0"]
    t_sp1 = ITEMS[KEYIDX[("n", 169)]]["t1"]
    if bg == "bedroom" and t_sp0 <= t <= t_sp1:
        k_ = sm((t - t_sp0) / 1.5) * (1 - sm((t - (t_sp1 - 1.5)) / 1.5))
        vx_s = 660.0 if pair_idx else (actor_state("V", t)[0] or 540.0)
        sx_, sy_ = to_screen(vx_s, fy - 170, cam)
        d2_ = ((xx - sx_) / (420 * z)) ** 2 + ((yy - sy_) / (330 * z)) ** 2
        m_ = np.clip(1.2 - d2_ * 0.85, 0.34, 1.0)
        c *= (1 - k_ * (1 - m_))[..., None]

    # 편지 확대 컷
    itl = ITEMS[KEYIDX[("b", "L")]]
    if itl["t0"] <= t <= itl["t1"]:
        k = sm((t - itl["t0"]) / 0.6) * (1 - sm((t - (itl["t1"] - 0.5)) / 0.5))
        blit(c, PROP[3], 1010, 260 + (1 - k) * 80, scale=1.5 / SS * 0.9 * (0.8 + 0.2 * k), rot=-6 + 2 * math.sin(t * 1.3), alpha=k,
             ax=PROP[3].w / 2, ay=PROP[3].h / 2, shadow=(10, 12, 8, 0.45))

    # 분위기: 샹들리에 반짝임, 불빛
    flick = 1.0 + (0.025 * math.sin(t * 7.1) + 0.015 * math.sin(t * 12.3 + 1)) * (1.0 if open_frac(t) > 0.5 else 0.0)
    if bg == "bedroom":
        c *= 0.97
    c *= flick
    c += GRAIN
    c *= VIG

    # 커튼
    of = open_frac(t)
    if of < 0.999 or z < 1.35:
        tmp = c.copy()
        STAGE.draw(tmp, of, t)
        al = 1.0 if of < 0.98 else float(np.clip((1.35 - z) / 0.25, 0, 1))
        c[:] = c * (1 - al) + tmp * al

    # 카드(오프닝·엔딩)
    draw_title(c, t)
    for idx, (a, b, pic) in enumerate(CARD_RANGES):
        if a - 0.1 <= t <= b + 0.1 and (of < 0.5 or t > T_CLOSE0):
            draw_card(c, pic, t, a, b, idx)

    # 자막
    sb = sub_for(t) if subs else None
    if sb:
        spk_, text, al_ = sb
        y0, band = sub_band(spk_, text)
        bh = band.shape[0]
        a_ = band[..., 3:4] / 255.0 * al_
        roi = c[y0:y0 + bh]
        roi[:] = roi * (1 - a_) + band[..., :3][..., ::-1] * a_

    # 장면 전환(어두워졌다 밝아짐)
    f = 1.0
    for tb in BG_CHANGES:
        d = abs(t - tb)
        if d < 0.5:
            f = min(f, 0.0 + sm(d / 0.5))
    # 시작/끝 페이드
    f = min(f, sm(t / 0.6), 1 - sm((t - (T_TOTAL - 0.9)) / 0.9))
    c *= f
    return np.clip(c, 0, 255).astype(np.uint8)


# ------------------------------------------------------------------ 실행
def render_chunk(args):
    idx, f0, f1, out = args
    cmd = ["ffmpeg", "-y", "-loglevel", "error", "-f", "rawvideo", "-pix_fmt", "bgr24", "-s", f"{W}x{H}", "-r", str(FPS), "-i", "-",
           ] + (["-vf", "scale=640:360", "-c:v", "libx264", "-preset", "fast", "-pix_fmt", "yuv420p", "-b:v", "190k", "-maxrate", "300k", "-bufsize", "600k", "-an", str(out)]
                if os.environ.get("DRAFT") else
                ["-c:v", "libx264", "-preset", "fast", "-pix_fmt", "yuv420p", "-profile:v", "main", "-level", "4.0", "-crf", "20", "-an", str(out)])
    p = subprocess.Popen(cmd, stdin=subprocess.PIPE)
    for k in range(f0, f1):
        p.stdin.write(frame(k / FPS).tobytes())
        if (k - f0) % 300 == 0:
            print(f"chunk {idx}: {k - f0}/{f1 - f0}", flush=True)
    p.stdin.close()
    p.wait()
    return out


def main():
    o = kit.parse(sys.argv[1:])
    kw = dict(frame_fn=frame, T=T_TOTAL, W=W, H=H, FPS=FPS, voice=AUD / "voice.wav", audio_delay=0.0, focus_fn=focus,
              sub_fn=sub_for_kit, bgm=AUD / "bgm_mix.wav", default_out=ROOT / "traviata_short.mp4", root=ROOT)
    if o.mode == "test" and o.aspect == "9:16":                      # 세로 쇼츠 미리보기
        kit.preview(o, times=[float(x) for x in o.rest] or [5.0, 20.0, 31.0, 44.0, 60.0, 90.0, 120.0, 150.0], **kw)
        return
    if o.mode == "render" and kit.wants(o, T_TOTAL):                 # 세로 또는 일부 구간 (전체 가로는 아래 병렬 경로)
        sys.exit(kit.run(o, **kw))
    mode = o.mode
    if o.draft:
        os.environ["DRAFT"] = "1"
    if mode == "test":
        (ROOT / "preview").mkdir(exist_ok=True)
        ts = [float(x) for x in sys.argv[2:]] or [0.5, 5.0, 20.0, 31.0, 40.0, 44.0, 60.0, 75.0, 90.0, 120.0, 150.0, 200.0]
        for tt in ts:
            cv2.imwrite(str(ROOT / "preview" / f"f{tt:06.1f}.jpg"), frame(tt), [cv2.IMWRITE_JPEG_QUALITY, 88])
        ims = [cv2.resize(cv2.imread(str(ROOT / "preview" / f"f{tt:06.1f}.jpg")), (640, 360)) for tt in ts]
        while len(ims) % 3:
            ims.append(np.zeros_like(ims[0]))
        rows = [np.hstack(ims[i:i + 3]) for i in range(0, len(ims), 3)]
        cv2.imwrite(str(ROOT / "preview" / "grid.jpg"), np.vstack(rows))
        print("preview done; total", round(T_TOTAL, 1))
        return
    import multiprocessing as mp
    n = int(T_TOTAL * FPS)
    nproc = int(os.environ.get("NPROC", "14"))
    step = math.ceil(n / (nproc * 2))
    tmp = ROOT / "parts"
    tmp.mkdir(exist_ok=True)
    jobs = []
    for i, f0 in enumerate(range(0, n, step)):
        jobs.append((i, f0, min(n, f0 + step), tmp / f"p{i:03d}.mp4"))
    with mp.Pool(nproc) as pool:
        outs = pool.map(render_chunk, jobs, chunksize=1)
    lst = tmp / "list.txt"
    lst.write_text("\n".join(f"file '{o.as_posix()}'" for o in outs), encoding="utf-8")
    draft = bool(os.environ.get("DRAFT"))
    out = pathlib.Path(o.out) if o.out else ROOT / ("traviata_draft.mp4" if draft else "traviata.mp4")
    subprocess.run(["ffmpeg", "-y", "-loglevel", "error", "-f", "concat", "-safe", "0", "-i", str(lst), ] + kit.audio_args(AUD / "voice.wav", 0.0, T_TOTAL, AUD / "bgm_mix.wav") + [
                    "-c:v", "copy", "-c:a", "aac", "-b:a", "40k" if draft else "160k", "-ar", "32000" if draft else "44100", "-ac", "1" if draft else "2",
                    "-movflags", "+faststart", "-t", f"{T_TOTAL:.3f}", str(out)], check=True)
    print("saved", out)


if __name__ == "__main__":
    main()
















