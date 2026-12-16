"""연습 모드 (STUDIO_MOCK=1): Flow·타입캐스트 대신 가짜 파일을 만듦. 크레딧 0, 크롬 필요 없음."""
import time

from PIL import Image, ImageDraw, ImageFont

from modules import srt
from modules.ffmpeg_util import run

SIZES = {"16:9": (1280, 720), "9:16": (720, 1280), "1:1": (1024, 1024), "4:3": (1024, 768), "3:4": (768, 1024)}
COLORS = ["#6b8fb5", "#b57b6b", "#7bb56b", "#a56bb5", "#b5a86b", "#6bb5ad"]


def _font(size):
    for f in ("C:/Windows/Fonts/malgunbd.ttf", "/usr/share/fonts/opentype/noto/NotoSansCJK-Bold.ttc",
              "/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf"):
        try:
            return ImageFont.truetype(f, size)
        except Exception:
            continue
    return ImageFont.load_default()


def generate_image(params, out_base, approved_per_item, log=print):
    time.sleep(1)
    w, h = SIZES.get(params["aspect"], (1024, 1024))
    outs = []
    for i in range(1, int(params.get("outputs", 1)) + 1):
        img = Image.new("RGB", (w, h), COLORS[i % len(COLORS)])
        d = ImageDraw.Draw(img)
        d.text((40, 40), f"MOCK image {i}  {params['aspect']}", font=_font(48), fill="white")
        d.text((40, 120), params["prompt"][:60], font=_font(28), fill="white")
        out = out_base.parent / f"{out_base.name}_{i}.png"
        img.save(out)
        outs.append(out)
        log(f"  (연습) 가짜 이미지 {out.name}")
    return outs


def generate_video(params, out_base, approved_per_item, log=print):
    time.sleep(2)
    w, h = SIZES.get(params["aspect"], (1280, 720))
    outs = []
    for i in range(1, int(params.get("outputs", 1)) + 1):
        out = out_base.parent / f"{out_base.name}_{i}.mp4"
        run(["-f", "lavfi", "-i", f"color=c={COLORS[i % len(COLORS)]}:s={w}x{h}:r=24:d=8",
             "-f", "lavfi", "-i", f"testsrc2=s={w // 4}x{h // 4}:r=24:d=8",
             "-filter_complex", "[0:v][1:v]overlay=x='40+20*t':y=40,format=yuv420p",
             "-t", "8", "-c:v", "libx264", "-preset", "ultrafast", out])
        outs.append(out)
        log(f"  (연습) 가짜 영상 {out.name}")
    return outs


def typecast_generate(lines, out_mp3, out_srt, approved_credits, log=print, voice=None):
    items, t, parts = [], 0.0, []
    for i, line in enumerate(lines):
        d = round(0.4 + len(line) * 0.17, 2)
        items.append({"start": t, "end": t + d - 0.25, "text": line})
        parts.append(f"sine=f={300 + 40 * (i % 6)}:d={d - 0.25},apad=pad_dur=0.25")
        t += d
    fc = ";".join(f"{p}[a{i}]" for i, p in enumerate(parts))
    fc += ";" + "".join(f"[a{i}]" for i in range(len(parts))) + f"concat=n={len(parts)}:v=0:a=1,volume=0.3[out]"
    run(["-filter_complex", fc, "-map", "[out]", "-c:a", "libmp3lame", "-q:a", "4", out_mp3])
    if out_srt:
        srt.write(out_srt, items)
    log(f"  (연습) 가짜 음성 {out_mp3.name}")
    return out_mp3, out_srt
