"""스톱모션 엔진 (그림체 무관). 움직임·앵글·전환·렌더만 담당한다.

규칙: 모든 시간은 '초'로 적는다. 프레임 수로 적지 않는다 → FPS 를 바꿔도 걷기·춤 속도가 그대로다.
사용: 프로젝트의 shots.py 에서 `from stopmotion import *` → setup(...) → @shot(초) 함수들 → run()
"""
import math, os, random, subprocess, sys
from functools import lru_cache
from pathlib import Path

import numpy as np
from PIL import Image, ImageDraw, ImageFilter

W, H = 1280, 720          # 배치 좌표의 기준. 바꾸지 않는다
C = dict(root=Path("."), bg="backgrounds", assets="assets", music=None, total=None,
         fps=8,           # 1초에 그림이 바뀌는 횟수. 기본 8, 필요한 컷만 @shot(초, fps=10)
         boil=4,          # 1초에 인형이 미세하게 흔들리는 횟수 (손으로 만진 느낌)
         fade_color=(0, 0, 0), fade_in=0.8, fade_out=2.6, vignette=0.0, grain=0.0)
SHOTS = []                # (길이, 함수, 들어올 때 겹치는 초, 이 컷의 fps 또는 None)
CUR = [8]                 # 지금 그리는 컷의 fps


def setup(**k):
    C.update(k)
    C["root"] = Path(C["root"])


def shot(dur, dissolve=0.0, fps=None):
    """장면 등록. 함수는 fn(s, p, t): s=장면 안 초, p=0~1 진행, t=전체 초.
    길이는 0.5초 단위로 (8·10프레임 박자가 모두 딱 떨어진다). fps=10 은 필요한 컷에만"""
    def deco(fn):
        SHOTS.append((dur, fn, dissolve, fps))
        return fn
    return deco


# ---------------------------------------------------------------- 기본 도구
def new():
    return Image.new("RGBA", (W, H), (0, 0, 0, 0))


def ease(x):
    x = min(max(x, 0.0), 1.0)
    return x * x * (3 - 2 * x)


def ramp(s, start, dur):
    """start 초부터 dur 초 동안 0→1 (부드럽게)"""
    return ease((s - start) / dur)


def tick(t, hold=None):
    """hold 초를 이 컷 fps 의 배수로 맞춰 몇 번째 칸인지 센다 (None = 매 그림마다)"""
    f = CUR[0]
    return round(t * f) // max(1, round((hold or 0) * f))


def step(t, seq, hold=None):
    """포즈 교체: hold 초마다 다음 포즈. 8·10프레임 어느 컷이든 박자가 고르게 자동으로 맞춘다"""
    return seq[tick(t, hold) % len(seq)]


def action(s, seq):
    """한 번만 하는 동작(고개 들기, 앉기, 돌아보기). seq=[(포즈, 붙드는 초), …], 끝나면 마지막 포즈에 머문다.
    느리게 시작해 빠르게 지나고 느리게 멈추도록 처음·끝을 길게: [(1,.5),(2,.17),(3,.08),(4,.17),(5,.25)]"""
    for n, d in seq:
        if s < d - 1e-6:
            return n
        s -= d
    return seq[-1][0]


def beat(t, hold, i=0):
    """hold 초마다 0/1 이 번갈아 나온다 (통통 뛰기)"""
    return (tick(t, hold) + i) % 2


def jit(t, salt, a):
    """손으로 만진 듯한 미세 흔들림. 매 프레임이 아니라 1초에 boil 번만 바뀐다"""
    return random.Random(int(t * C["boil"] + 1e-6) * 7919 + salt * 104729).uniform(-a, a)


@lru_cache(None)
def asset(sheet, n):
    return Image.open(C["root"] / C["assets"] / sheet / f"{n:02d}.png").convert("RGBA")


@lru_cache(None)
def _bgfile(name):
    d = C["root"] / C["bg"]
    for f in (f"{name}{e}" for e in (".png", ".webp", ".jpg", "_1.webp", "_1.png")):
        if (d / f).exists():
            return Image.open(d / f).convert("RGB")
    raise FileNotFoundError(d / name)


def bg(name, t, zoom=1.0, focus=(W / 2, H / 2), blur=0, tint=None, shake=1.5):
    """배경. zoom>1 + focus 를 시간에 따라 옮기면 팬/틸트. 클로즈업이면 zoom 1.6~2 + blur 6~11"""
    im = _bgfile(name)
    iw, ih = im.size
    k = 1.03 * zoom
    cw, ch = min(iw, ih * W / H) / k, min(ih, iw * H / W) / k
    cx = min(max(focus[0] / W * iw + jit(t, 1, shake) * iw / W, cw / 2), iw - cw / 2)
    cy = min(max(focus[1] / H * ih + jit(t, 2, shake) * ih / H, ch / 2), ih - ch / 2)
    c = im.resize((W, H), Image.LANCZOS, box=(cx - cw / 2, cy - ch / 2, cx + cw / 2, cy + ch / 2))
    if blur:
        c = c.filter(ImageFilter.GaussianBlur(blur))
    c = c.convert("RGBA")
    return tinted(c, tint) if tint else c


def tinted(im, m):
    """장면의 빛 색을 입힌다. (1,1,1)=그대로, 밤 (0.75,0.8,0.95), 등불 (1,0.92,0.85)"""
    r, g, b, a = im.split()
    return Image.merge("RGBA", (*(ch.point([min(255, int(v * q)) for v in range(256)]) for ch, q in zip((r, g, b), m)), a))


def sil(im, col, alpha=1.0):
    """실루엣(그림자)로 바꾼다"""
    o = Image.new("RGBA", im.size, tuple(col) + (0,))
    o.putalpha(im.getchannel("A").point(lambda v: int(v * alpha)))
    return o


def place(c, im, x, y, h, rot=0.0, flip=False, alpha=1.0, shadow=True, sx=1.0, sy=1.0):
    """x=가운데, y=발바닥, h=키(px). 회전축은 발. shadow=접지 그림자(발에 붙는다)"""
    w0, h0 = max(1, int(im.width * h / im.height * sx)), max(1, int(h * sy))
    im = im.resize((w0, h0), Image.LANCZOS)
    if flip:
        im = im.transpose(Image.FLIP_LEFT_RIGHT)
    if shadow:
        sh = new()
        bx = im.getchannel("A").getbbox() or (0, 0, w0, h0)      # 여백이 있는 판도 몸 너비로
        xc = x - w0 / 2 + (bx[0] + bx[2]) / 2
        rw, rh = (bx[2] - bx[0]) * 0.42, max(5, h * 0.04)
        yc = y - rh * 0.55
        ImageDraw.Draw(sh).ellipse([xc - rw, yc - rh, xc + rw, yc + rh], fill=(35, 25, 32, int(125 * alpha)))
        c.alpha_composite(sh.filter(ImageFilter.GaussianBlur(6)))
    if rot:                                    # 발을 중심으로 돌리고 발 위치를 지킨다
        r = int(math.hypot(w0 / 2, h0)) + 2
        pad = Image.new("RGBA", (2 * r, 2 * r), (0, 0, 0, 0))
        pad.paste(im, (r - w0 // 2, r - h0))
        im = pad.rotate(rot, resample=Image.BICUBIC)
        ox, oy = int(x - r), int(y - r)
    else:
        ox, oy = int(x - w0 / 2), int(y - h0)
    if alpha < 1:
        im.putalpha(im.getchannel("A").point(lambda v: int(v * alpha)))
    L = new()
    L.paste(im, (ox, oy))
    c.alpha_composite(L)


def puppet(c, sheet, n, x, y, h, t, light=None, jitter=1.0, salt=0, rot=0.0, **k):
    """주인공·등장인물: 미세 흔들림 + 장면 빛"""
    im = asset(sheet, n)
    if light:
        im = tinted(im, light)
    place(c, im, x + jit(t, 10 + salt, 1.5 * jitter), y + jit(t, 11 + salt, jitter), h,
          rot=rot + jit(t, 12 + salt, 0.8 * jitter), **k)


def cam(c, zoom, cx=W / 2, cy=H / 2):
    """완성된 화면을 잘라 움직이는 카메라 (배경과 인물이 같이 움직인다)"""
    cw, ch = W / zoom, H / zoom
    x, y = min(max(cx - cw / 2, 0), W - cw), min(max(cy - ch / 2, 0), H - ch)
    return c.resize((W, H), Image.LANCZOS, box=(x, y, x + cw, y + ch))


def glow(c, x, y, r, color=(255, 190, 90), a=130):
    g = new()
    d = ImageDraw.Draw(g)
    for i in range(6):
        q = r * (1 - i / 6)
        d.ellipse([x - q, y - q, x + q, y + q], fill=color + (int(a / 6),))
    c.alpha_composite(g.filter(ImageFilter.GaussianBlur(r / 4)))


# ---------------------------------------------------------------- 자연·공기 (주인공 없이도 화면이 산다)
def drift(c, s, sheet, ids, n=12, seed=1, vx=200, vy=15, size=(16, 32), y=(-60, H + 60), blur=0, light=None, alpha=1.0):
    """바람에 실려 가는 잎·꽃잎·색종이. 옆바람 vx 200~560, 떨어지는 색종이 vx 20 vy 70. 카메라 앞 큰 조각은 size 90+, blur 7"""
    r, L, ids = random.Random(seed), new(), list(ids)
    y0, span = y[0], y[1] - y[0]
    for i in range(n):
        k = r.uniform(0.7, 1.35)
        px = (r.uniform(0, W + 200) + vx * k * s) % (W + 200) - 100
        py = (r.uniform(0, span) + vy * k * s) % span + y0 + 22 * math.sin(s * 2.2 * k + i)
        place(L, asset(sheet, r.choice(ids)), px, py, r.uniform(*size), shadow=False, alpha=alpha,
              rot=(i * 47 + s * 130 * k * (1 if i % 2 else -1)) // 15 * 15)
    if blur:
        L = L.filter(ImageFilter.GaussianBlur(blur))
    c.alpha_composite(tinted(L, light) if light else L)


def flyers(c, s, t, sheet, wings, items, hold=None, light=None):
    """새·나비 떼. wings=날개 포즈 순서(예 [1,2,3,2]). items=(x0,y0,vx,vy,키). 오른쪽을 보는 그림 기준"""
    top = max(asset(sheet, n).height for n in wings)
    for i, (x0, y0, vx, vy, h) in enumerate(items):
        im = asset(sheet, wings[(tick(t, hold) + i) % len(wings)])
        if light:
            im = tinted(im, light)
        place(c, im, x0 + vx * s, y0 + vy * s + 8 * math.sin(s * 3 + i), h * im.height / top, flip=vx < 0, shadow=False)


def cloth(c, im, x, y, h, t, amp=30, speed=12, phase=0.0, light=None):
    """깃발·천 펄럭임: 깃대(왼쪽)에서 멀수록 크게 물결친다. x=왼쪽, y=아래"""
    im = im.resize((int(im.width * h / im.height), int(h)), Image.LANCZOS)
    a, pad = np.asarray(im), int(amp * 1.6)
    out = np.zeros((a.shape[0] + 2 * pad, a.shape[1], 4), np.uint8)
    w = a.shape[1]
    for cx in range(w):
        d = int(amp * max(0, cx / w - 0.12) * 1.3 * math.sin(t * speed + phase - cx / w * 5))
        out[pad + d:pad + d + a.shape[0], cx] = a[:, cx]
    L = new()
    L.paste(Image.fromarray(out), (int(x), int(y - h - pad)))
    c.alpha_composite(tinted(L, light) if light else L)


def rain(c, t, n=90, a=90, color=(205, 222, 240)):
    L, r = new(), random.Random(tick(t))
    d = ImageDraw.Draw(L)
    for _ in range(n):
        x, y, l = r.uniform(-20, W), r.uniform(-40, H), r.uniform(18, 46)
        d.line([x, y, x - l * 0.22, y + l], fill=color + (int(a * r.uniform(0.4, 1)),), width=2)
    c.alpha_composite(L)


def snow(c, s, n=70, seed=5, color=(250, 248, 246)):
    L, r = new(), random.Random(seed)
    d = ImageDraw.Draw(L)
    for i in range(n):
        v = r.uniform(35, 80)
        x = (r.uniform(0, W) + 20 * math.sin(s * 0.9 + i) - 12 * s) % W
        y = (r.uniform(0, H + 40) + v * s) % (H + 40) - 20
        q = r.uniform(2, 6) * (1.5 if i % 9 == 0 else 1)
        d.ellipse([x - q, y - q, x + q, y + q], fill=color + (225,))
    c.alpha_composite(L.filter(ImageFilter.GaussianBlur(0.8)))


def ripples(c, s, box, dur, n=16, seed=6, size=74, color=(225, 235, 245)):
    """물웅덩이 파문. box=(x0,y0,x1,y1) 물 영역"""
    L, r = new(), random.Random(seed)
    d = ImageDraw.Draw(L)
    for _ in range(n):
        q, x, y = s - r.uniform(-0.6, dur), r.uniform(box[0], box[2]), r.uniform(box[1], box[3])
        if 0 < q < 1:
            for m in (1, 0.6):
                R = size * q * m
                d.ellipse([x - R, y - R * 0.42, x + R, y + R * 0.42], outline=color + (int(190 * (1 - q)),), width=3)
    c.alpha_composite(L)


def dancers(c, t, items, alpha=1.0, light=None, shape=None, hold=0.25):
    """무리 춤. items=(시트,번호,x,y,키). shape=(r,g,b) 면 실루엣. 서로 엇박으로 뛰고 기운다"""
    g = tick(t, hold)
    for i, (sh, n, x, y, h) in enumerate(items):
        im = asset(sh, n)
        im = sil(im, shape) if shape else tinted(im, light) if light else im
        place(c, im, x + 11 * math.sin(g * 0.9 + i * 2), y - (12 if (g + i) % 2 else 0), h, rot=7 * math.sin(g * 0.9 + i),
              flip=(g // 2 + i) % 2 == 0, alpha=alpha if np.isscalar(alpha) else alpha[i], shadow=False)


def lights_out(c, q, seed=4, cell=40, bright=165, warm=60, dark=(0.30, 0.30, 0.48)):
    """따뜻하고 밝은 불빛(창문)이 q 0→1 동안 하나씩 꺼진다. 벽·지붕의 무늬는 남는다"""
    a = np.asarray(c.convert("RGB")).astype(np.float32)
    m = np.clip((a[..., 0] - bright) / 40, 0, 1) * np.clip((a[..., 0] - a[..., 2] - warm) / 40, 0, 1)
    m = np.asarray(Image.fromarray((m * 255).astype(np.uint8)).filter(ImageFilter.MaxFilter(5)).filter(ImageFilter.GaussianBlur(3)))
    gh, gw = H // cell + 1, W // cell + 1
    order = np.random.default_rng(seed).permutation(gh * gw).reshape(gh, gw) / (gh * gw)
    off = np.clip((q * 1.08 - order) / 0.04, 0, 1).astype(np.float32)
    off = np.asarray(Image.fromarray((np.kron(off, np.ones((cell, cell), np.float32))[:H, :W] * 255).astype(np.uint8)).filter(ImageFilter.GaussianBlur(4)))
    k = (m / 255.0 * off / 255.0)[..., None]
    a = a * (1 - k + k * np.array(dark, np.float32)) * (1 - 0.15 * q)
    return Image.fromarray(np.clip(a, 0, 255).astype(np.uint8)).convert("RGBA")


# ---------------------------------------------------------------- 전환
def light_pool(a, b, q, x=W / 2, y=430):
    """a 장소가 (x,y) 에서 번지는 빛 속에서 b 장소로 바뀐다. 인물은 이 뒤에 한 번만 그린다"""
    if q <= 0:
        return a
    yy, xx = np.mgrid[0:H:4, 0:W:4]
    m = np.clip((1250 * q - np.hypot((xx - x) / 1.25, yy - y)) / 420, 0, 1)
    m = (m * m * (3 - 2 * m) * 255).astype(np.uint8)
    return Image.composite(b, a, Image.fromarray(m).resize((W, H), Image.BICUBIC))


def shadow_to_puppet(c, t, sheet, n, start, end, tint, move, show=1.0, i=0, col=(50, 34, 50), light=(1, 1, 1),
                     alpha=(0.72, 0.62), hold=0.25):
    """벽의 그림자가 색을 입고(tint 0→1) 벽에서 걸어 나온다(move 0→1). start/end=(x,y,키)"""
    if show <= 0:
        return
    g, im = tick(t, hold), asset(sheet, n)
    x, y, h = (p + (q - p) * move for p, q in zip(start, end))
    L = new()
    place(L, Image.blend(sil(im, col), tinted(im, light), tint), x + 12 * math.sin(g * 0.9 + i * 2),
          y - (12 if (g + i) % 2 else 0), h, rot=7 * math.sin(g * 0.9 + i), flip=(g // 2 + i) % 2 == 0,
          alpha=show * (alpha[0] + (alpha[1] - alpha[0]) * tint), shadow=False)
    b = 4 * (1 - move)
    c.alpha_composite(L.filter(ImageFilter.GaussianBlur(b)) if b > 0.2 else L)


# ---------------------------------------------------------------- 타임라인·렌더
def starts():
    o = [0.0]
    for d, *_ in SHOTS:
        o.append(o[-1] + d)
    return o


def total():
    return C["total"] or starts()[-1]


def _one(k, t, T):
    CUR[0] = SHOTS[k][3] or C["fps"]
    s = max(0.0, t - T[k])
    d = min(T[k + 1], total()) - T[k]
    im = SHOTS[k][1](s, min(1.0, s / d), t).convert("RGB")
    if C["vignette"] or C["grain"]:
        a = np.asarray(im).astype(np.float32)
        if C["vignette"]:
            yy, xx = np.mgrid[0:H, 0:W]
            r = np.hypot((xx - W / 2) / (W / 2), (yy - H / 2) / (H / 2))
            a *= (1 - C["vignette"] * np.clip(r - 0.55, 0, 1) ** 1.5)[..., None]
        if C["grain"]:
            a += np.random.default_rng(int(t * C["fps"])).normal(0, C["grain"], (H, W, 1))
        im = Image.fromarray(np.clip(a, 0, 255).astype(np.uint8))
    return im


def frame(t):
    T = starts()
    k = max(i for i in range(len(SHOTS)) if T[i] <= t + 1e-6)
    im, x = _one(k, t, T), SHOTS[k][2]
    if x and k and t - T[k] < x:
        im = Image.blend(_one(k - 1, t, T), im, (t - T[k]) / x)
    flat = Image.new("RGB", (W, H), C["fade_color"])
    if C["fade_in"] and t < C["fade_in"]:
        im = Image.blend(flat, im, t / C["fade_in"])
    if C["fade_out"] and t > total() - C["fade_out"] - 0.3:
        im = Image.blend(im, flat, min(1, (t - total() + C["fade_out"] + 0.3) / C["fade_out"]))
    return im


def _job(a):
    t, size = a
    im = frame(t)
    return (im if size == (W, H) else im.resize(size, Image.LANCZOS)).tobytes()


def plan(a, b):
    """(파일 fps, [(그림 시각, 반복 수), …]). 8만 쓰면 24, 10만 쓰면 30, 섞으면 40 → 모든 그림이 고르게 반복된다"""
    T = starts()
    used = {f or C["fps"] for _, _, _, f in SHOTS}
    o = next((v for v in (24, 30, 40, 60, 120) if all(v % f == 0 for f in used)), 60)
    out = []
    for n in range(round(a * o), round(b * o)):
        t = n / o
        k = max(i for i in range(len(SHOTS)) if T[i] <= t + 1e-6)
        f = SHOTS[k][3] or C["fps"]
        q = round(T[k] + int((t - T[k]) * f + 1e-6) / f, 6)
        if out and out[-1][0] == q:
            out[-1][1] += 1
        else:
            out.append([q, 1])
    return o, out


def _pool():
    import multiprocessing as mp
    return mp.Pool(max(1, (os.cpu_count() or 2) - 1))


def render(out, a=0.0, b=None, size=(640, 360), crf=27, abr="96k"):
    b = b or total()
    fps, frames = plan(a, b)
    cmd = ["ffmpeg", "-y", "-loglevel", "error", "-f", "rawvideo", "-pix_fmt", "rgb24", "-s", "%dx%d" % size,
           "-framerate", str(fps), "-i", "-"]
    if C["music"]:
        cmd += ["-ss", str(a), "-t", str(b - a), "-i", str(C["root"] / C["music"]), "-c:a", "aac", "-b:a", abr]
    cmd += ["-vf", "format=yuv420p", "-c:v", "libx264", "-crf", str(crf), "-profile:v", "main",
            "-movflags", "+faststart", "-t", str(b - a), str(out)]
    pr = subprocess.Popen(cmd, stdin=subprocess.PIPE)
    with _pool() as pool:
        for x, (_, n) in zip(pool.imap(_job, [(t, size) for t, _ in frames], chunksize=4), frames):
            for _ in range(n):
                pr.stdin.write(x)
    pr.stdin.close()
    if pr.wait():
        sys.exit("ffmpeg 실패")
    print("완료", out)


def phone(src, out, mb=28):
    """폰용: 720p, 목표 용량(MB) 이하로 2번 나눠 압축. 앱으로 폰에 보내는 한도가 30MB 라 기본 28"""
    kb = int(min(2500, mb * 8192 * 0.96 / total() - 128))
    log = str(Path(out).with_suffix(""))
    base = ["ffmpeg", "-y", "-loglevel", "error", "-i", str(src), "-c:v", "libx264", "-preset", "slow", "-b:v", f"{kb}k",
            "-maxrate", f"{kb * 2}k", "-bufsize", f"{kb * 4}k", "-profile:v", "main", "-level", "3.1", "-pix_fmt", "yuv420p",
            "-passlogfile", log]
    subprocess.run(base + ["-pass", "1", "-an", "-f", "null", os.devnull], check=True)
    subprocess.run(base + ["-pass", "2", "-c:a", "aac", "-b:a", "128k", "-movflags", "+faststart", str(out)], check=True)
    for f in Path(out).parent.glob(Path(log).name + "-*.log*"):
        f.unlink()
    print("완료", out, round(Path(out).stat().st_size / 1048576, 1), "MB")


def _thumb(t):
    return frame(t).resize((480, 270), Image.LANCZOS)


def sheet(times, labels, out, cols=4):
    with _pool() as p:
        ims = p.map(_thumb, times)
    g = Image.new("RGB", (480 * cols, 270 * math.ceil(len(ims) / cols)))
    d = ImageDraw.Draw(g)
    for i, (im, l) in enumerate(zip(ims, labels)):
        xy = (i % cols * 480, i // cols * 270)
        g.paste(im, xy)
        d.text((xy[0] + 6, xy[1] + 4), l, fill="white", stroke_width=2, stroke_fill="black")
    g.save(out, quality=88)
    print("완료", out)


def run():
    """python shots.py test | seq 3 7 | part 40 60 | draft | final"""
    a, T = sys.argv[1:] or ["test"], starts()
    o = C["root"] / "out"
    o.mkdir(exist_ok=True)
    clock = lambda t: f"{int(t // 60)}:{t % 60:04.1f}"
    end = lambda k: min(T[k + 1], total())
    if a[0] == "test":
        ks = range(len(SHOTS))
        sheet([T[k] + (end(k) - T[k]) * 0.6 for k in ks], [f"{k + 1}  {clock(T[k])}  {SHOTS[k][1].__name__}" for k in ks], o / "grid.jpg")
    elif a[0] == "seq":
        ts = [T[int(k) - 1] + (end(int(k) - 1) - T[int(k) - 1]) * q for k in a[1:] for q in (0.1, 0.4, 0.7, 0.96)]
        sheet(ts, [clock(t) for t in ts], o / "seq.jpg")
    elif a[0] == "part":
        render(o / "part.mp4", float(a[1]), float(a[2]))
    elif a[0] == "draft":
        render(o / "draft.mp4")
    elif a[0] == "final":
        render(o / "final.mp4", size=(W, H), crf=16, abr="256k")
        phone(o / "final.mp4", o / "final_phone.mp4")
