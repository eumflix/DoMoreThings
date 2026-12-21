"""오프닝·엔딩(커튼 닫힌 구간)에 띄우는 설명 카드를 만든다.
극중 장면 캡처 + 인물 얼굴(스프라이트 머리 부분) + 설명이 필요한 말을 글자로.  python make_cards.py  → assets/cards/*.png
"""
import json, sys, pathlib
import numpy as np, cv2
from PIL import Image, ImageDraw, ImageFont

sys.argv = ["x"]
ROOT = pathlib.Path(__file__).parent
import make_show as ms

ms.sub_for = lambda t: None
OUT = ROOT / "assets" / "cards"
OUT.mkdir(parents=True, exist_ok=True)
CW, CH = 1600, 900
FB = "C:/Windows/Fonts/malgunbd.ttf"
F = lambda n: ImageFont.truetype(FB, n)
tl = json.load(open(ROOT / "audio" / "timeline.json", encoding="utf-8"))
NT = {it["key"]: it for it in tl["items"] if it["type"] == "narr"}
BT = {it["id"]: it for it in tl["items"] if it["type"] == "block"}


def bgfill(c0=(70, 18, 28), c1=(28, 8, 14)):
    a = np.zeros((CH, CW, 3), np.float32)
    g = np.linspace(0, 1, CH)[:, None, None]
    a[:] = np.array(c0, np.float32) * (1 - g) + np.array(c1, np.float32) * g
    yy, xx = np.mgrid[0:CH, 0:CW]
    v = 1 - 0.35 * (((xx - CW / 2) / (CW / 2)) ** 2 + ((yy - CH / 2) / (CH / 2)) ** 2)
    return Image.fromarray(np.clip(a * v[..., None], 0, 255).astype(np.uint8)[..., ::-1][..., ::-1])


def head(name, pose=1, frac=0.40):
    im = Image.open(ROOT / "assets" / "spr" / name / f"{pose:02d}.png").convert("RGBA")
    w, h = im.size
    return im.crop((0, 0, w, int(h * frac)))


def paste_fit(card, im, box, valign="bottom"):
    x0, y0, x1, y1 = box
    s = min((x1 - x0) / im.width, (y1 - y0) / im.height)
    r = im.resize((max(1, int(im.width * s)), max(1, int(im.height * s))), Image.LANCZOS)
    x = x0 + (x1 - x0 - r.width) // 2
    y = y1 - r.height if valign == "bottom" else y0
    card.paste(r, (x, y), r)


def tag(d, cx, y, text, sub=None, col=(255, 226, 140)):
    f = F(54)
    w = d.textlength(text, font=f) + 60
    d.rounded_rectangle((cx - w / 2, y, cx + w / 2, y + 84), 24, fill=col + (255,))
    d.text((cx, y + 42), text, font=f, fill=(50, 20, 26), anchor="mm")
    if sub:
        d.text((cx, y + 118), sub, font=F(40), fill=(255, 245, 225), anchor="mm", stroke_width=3, stroke_fill=(40, 10, 14))


def title(d, x, y, text, size=74, col=(255, 226, 140), anchor="la"):
    d.text((x, y), text, font=F(size), fill=col, anchor=anchor, stroke_width=4, stroke_fill=(60, 16, 20))


def shot(t, box):
    img = cv2.cvtColor(ms.frame(t), cv2.COLOR_BGR2RGB)
    im = Image.fromarray(img)
    x0, y0, x1, y1 = box
    im = im.resize((x1 - x0, y1 - y0), Image.LANCZOS)
    return im


def frame_photo(card, im, x, y, ang=0.0):
    pad = 18
    pol = Image.new("RGBA", (im.width + 2 * pad, im.height + 2 * pad), (240, 236, 228, 255))
    pol.paste(im, (pad, pad))
    if ang:
        pol = pol.rotate(ang, expand=True, resample=Image.BICUBIC)
    card.paste(pol, (x, y), pol)


def save(card, name):
    card.convert("RGB").save(OUT / f"{name}.png")
    print("saved", name)


def new():
    return bgfill().convert("RGBA")


# 1) 제목 카드 -------------------------------------------------------------
c = new(); d = ImageDraw.Draw(c)
paste_fit(c, head("ch_violetta_a_key"), (60, 120, 640, 900))
title(d, 700, 150, "라 트라비아타", 120)
d.text((706, 292), "La Traviata", font=F(56), fill=(255, 245, 225), stroke_width=3, stroke_fill=(60, 16, 20))
d.rounded_rectangle((700, 400, 1540, 560), 30, fill=(255, 245, 225, 235))
d.text((740, 418), "‘트라비아타’는 이탈리아어로", font=F(46), fill=(70, 24, 30))
d.text((740, 480), "‘길을 잘못 든 여인’이라는 뜻이에요", font=F(46), fill=(70, 24, 30))
d.text((706, 640), "작곡  주세페 베르디", font=F(56), fill=(255, 226, 140), stroke_width=3, stroke_fill=(60, 16, 20))
d.text((706, 720), "이탈리아의 오페라 작곡가", font=F(42), fill=(255, 245, 225))
save(c, "title")

# 2) 두 주인공 -------------------------------------------------------------
c = new(); d = ImageDraw.Draw(c)
paste_fit(c, head("ch_violetta_a_key"), (100, 80, 700, 620))
paste_fit(c, head("ch_alfredo"), (900, 80, 1500, 620))
tag(d, 400, 650, "비올레타", "파리 사교계의 인기 여인")
tag(d, 1200, 650, "알프레도", "그녀를 사랑하게 된 청년", col=(170, 205, 255))
d.text((800, 330), "♥", font=ImageFont.truetype("C:/Windows/Fonts/seguisym.ttf", 150), fill=(255, 120, 150), anchor="mm")
save(c, "couple")

# 3) 아버지 ----------------------------------------------------------------
c = new(); d = ImageDraw.Draw(c)
paste_fit(c, head("ch_germont", 1, 0.42), (80, 60, 640, 690))
tag(d, 360, 710, "제르몽", "알프레도의 아버지", col=(225, 225, 225))
d.rounded_rectangle((720, 150, 1520, 560), 60, fill=(255, 245, 225, 245))
d.polygon([(730, 400), (640, 470), (760, 470)], fill=(255, 245, 225, 245))
d.text((1120, 280), "“우리 아들과", font=F(86), fill=(70, 24, 30), anchor="mm")
d.text((1120, 400), "헤어져주게.”", font=F(86), fill=(70, 24, 30), anchor="mm")
d.text((1120, 640), "아들의 연인에게 이별을 부탁하러 와요", font=F(46), fill=(255, 245, 225), anchor="mm", stroke_width=3, stroke_fill=(40, 10, 14))
save(c, "father")

# 4) 자전적 ----------------------------------------------------------------
t_d = NT[169]["t0"] + 4.0
c = new(); d = ImageDraw.Draw(c)
frame_photo(c, shot(t_d, (0, 0, 900, 506)), 60, 150, -2.5)
title(d, 1050, 170, "자전적 이야기", 76)
d.rounded_rectangle((1010, 290, 1540, 560), 30, fill=(255, 245, 225, 235))
d.text((1040, 312), "‘자전적’이란?", font=F(46), fill=(150, 40, 50))
d.text((1040, 382), "작가 자신이 겪은", font=F(48), fill=(70, 24, 30))
d.text((1040, 446), "일이 담겨 있다는 뜻", font=F(48), fill=(70, 24, 30))
d.text((780, 800), "베르디의 삶이 녹아 있는 오페라", font=F(56), fill=(255, 226, 140), anchor="mm", stroke_width=3, stroke_fill=(60, 16, 20))
save(c, "auto")

# 5) 처음엔 인기 없음 -------------------------------------------------------
c = new(); d = ImageDraw.Draw(c)
frame_photo(c, shot(BT["D1"]["t0"] + 10, (0, 0, 840, 473)), 690, 230, 2.0)
title(d, 80, 170, "처음 공연", 84)
d.text((86, 290), "(1853년)", font=F(54), fill=(255, 245, 225))
d.rounded_rectangle((70, 400, 640, 660), 30, fill=(255, 245, 225, 235))
d.text((100, 430), "그 시대 사람들의 이야기를", font=F(40), fill=(70, 24, 30))
d.text((100, 490), "무대에 올린 게 낯설어서", font=F(40), fill=(70, 24, 30))
d.text((100, 560), "인기가 없었어요 ↓", font=F(54), fill=(170, 40, 50))
save(c, "flop")

# 6) 수정 → 인기 -----------------------------------------------------------
c = new(); d = ImageDraw.Draw(c)
title(d, 800, 120, "고치고 다듬었더니", 84, anchor="ma")
for i, (lab, col) in enumerate((("처음 공연", (235, 235, 235)), ("수정", (255, 226, 140)), ("큰 인기!", (255, 150, 170)))):
    x0 = 90 + i * 500
    d.rounded_rectangle((x0, 330, x0 + 400, 560), 40, fill=col + (255,))
    d.text((x0 + 200, 445), lab, font=F(66), fill=(70, 24, 30), anchor="mm")
    if i < 2:
        d.polygon([(x0 + 420, 400), (x0 + 480, 445), (x0 + 420, 490)], fill=(255, 226, 140, 255))
d.text((800, 700), "여러 번 수정한 끝에 엄청난 인기를 얻었어요", font=F(52), fill=(255, 245, 225), anchor="mm", stroke_width=3, stroke_fill=(40, 10, 14))
save(c, "revise")

# 7) 대표작 ----------------------------------------------------------------
c = new(); d = ImageDraw.Draw(c)
paste_fit(c, head("ch_violetta_a_key", 6), (60, 100, 700, 800))
title(d, 760, 200, "베르디를 대표하는", 80)
title(d, 760, 310, "오페라가 되었어요", 80)
for k, (x, y, s) in enumerate(((1300, 560, 120), (1100, 640, 80), (1420, 700, 70))):
    d.text((x, y), "★", font=ImageFont.truetype("C:/Windows/Fonts/seguisym.ttf", s), fill=(255, 226, 140), anchor="mm")
d.text((1100, 480), "지금도 전 세계에서 공연돼요", font=F(46), fill=(255, 245, 225), anchor="mm", stroke_width=3, stroke_fill=(40, 10, 14))
save(c, "hit")

# 8) 시대 ------------------------------------------------------------------
c = new(); d = ImageDraw.Draw(c)
frame_photo(c, shot(BT["D3"]["t0"] + 2, (0, 0, 880, 495)), 700, 250, 2.0)
d.rounded_rectangle((70, 150, 640, 360), 30, fill=(90, 70, 120, 255))
d.text((355, 205), "그전 오페라", font=F(44), fill=(255, 226, 140), anchor="mm")
d.text((355, 290), "신화·전설 속 이야기", font=F(48), fill=(255, 255, 255), anchor="mm")
d.polygon([(330, 390), (380, 390), (355, 440)], fill=(255, 226, 140, 255))
d.rounded_rectangle((70, 470, 640, 700), 30, fill=(255, 245, 225, 255))
d.text((355, 525), "라 트라비아타", font=F(44), fill=(150, 40, 50), anchor="mm")
d.text((355, 610), "그 시대 사람들의 생활", font=F(48), fill=(70, 24, 30), anchor="mm")
save(c, "era")

# 9) 출연진 ----------------------------------------------------------------
c = new(); d = ImageDraw.Draw(c)
title(d, 800, 50, "오늘의 주인공들", 76, anchor="ma")
cast = [("ch_violetta_a_key", "비올레타"), ("ch_alfredo", "알프레도"), ("ch_germont", "제르몽"),
        ("ch_flora_key", "플로라"), ("ch_gaston", "가스톤"), ("ch_annina_key", "안니나")]
for i, (nm, lab) in enumerate(cast):
    cx = 270 + (i % 3) * 530
    y0 = 170 if i < 3 else 540
    paste_fit(c, head(nm, 1, 0.34), (cx - 230, y0, cx + 230, y0 + 250))
    f = F(44)
    w = d.textlength(lab, font=f) + 44
    d.rounded_rectangle((cx - w / 2, y0 + 258, cx + w / 2, y0 + 322), 20, fill=(255, 226, 140, 255))
    d.text((cx, y0 + 290), lab, font=f, fill=(50, 20, 26), anchor="mm")
save(c, "cast")
