"""시트(흰 배경에 오브젝트 여러 개) → 배경 지우고 오브젝트별 투명 PNG 로 자르기.
사용: python extract.py <시트이미지> <출력폴더> [최소면적]
"""
import sys, pathlib
import numpy as np
import cv2
from PIL import Image

src, outdir = pathlib.Path(sys.argv[1]), pathlib.Path(sys.argv[2])
min_area = int(sys.argv[3]) if len(sys.argv) > 3 else 6000
outdir.mkdir(parents=True, exist_ok=True)
NOHOLES = len(sys.argv) > 4 and sys.argv[4] == "noholes"

im = np.array(Image.open(src).convert("RGB"))
h, w = im.shape[:2]
# 2배 확대해서 가장자리를 부드럽게
im = cv2.resize(im, (w * 2, h * 2), interpolation=cv2.INTER_CUBIC)
h, w = im.shape[:2]
mn = im.min(axis=2)
mx = im.max(axis=2)
near_white = (mn >= 243) & ((mx - mn) <= 14)          # 거의 흰색(채도 낮음)
lab = cv2.connectedComponentsWithStats(near_white.astype(np.uint8), connectivity=4)
n, labels, stats, _ = lab
bg = np.zeros((h, w), bool)
border = set(labels[0, :]) | set(labels[-1, :]) | set(labels[:, 0]) | set(labels[:, -1])
for i in range(1, n):
    area = stats[i, cv2.CC_STAT_AREA]
    if i in border or (area > 2500 and not NOHOLES):                    # 테두리와 이어진 흰 영역 + 큰 안쪽 구멍(바구니 손잡이 사이 등)
        bg |= labels == i
alpha = (~bg).astype(np.uint8) * 255
# 작은 잡티 제거, 가장자리 정리
alpha = cv2.morphologyEx(alpha, cv2.MORPH_OPEN, np.ones((3, 3), np.uint8))
alpha = cv2.erode(alpha, np.ones((3, 3), np.uint8), iterations=1)   # 흰 테두리(헤일로) 줄이기
alpha = cv2.GaussianBlur(alpha, (0, 0), 1.2)
rgba = np.dstack([im, alpha])

# 오브젝트 분리: 알파를 크게 팽창시켜 가까운 조각(줄기·손 등)을 한 덩어리로
blob = cv2.dilate((alpha > 40).astype(np.uint8), np.ones((31, 31), np.uint8))
n2, lab2, st2, _ = cv2.connectedComponentsWithStats(blob, connectivity=8)
items = []
for i in range(1, n2):
    x, y, bw, bh, area = st2[i]
    if bw * bh < min_area:
        continue
    items.append((y // (h // 4 + 1), x, y, bw, bh, i))
items.sort(key=lambda t: (t[0], t[1]))                # 대략 위→아래, 왼→오 순서
prev = np.full((h // 2 + 40, w // 2, 3), 200, np.uint8)
tiles = []
for k, (_, x, y, bw, bh, i) in enumerate(items, 1):
    sub = rgba[y:y + bh, x:x + bw].copy()
    m = (lab2[y:y + bh, x:x + bw] == i)
    sub[..., 3] = np.where(m, sub[..., 3], 0)          # 다른 덩어리 조각 제거
    ys, xs = np.where(sub[..., 3] > 10)
    if len(ys) == 0:
        continue
    sub = sub[ys.min():ys.max() + 1, xs.min():xs.max() + 1]
    Image.fromarray(sub, "RGBA").save(outdir / f"{k:02d}.png")
    tiles.append((k, sub))
# 미리보기(번호 붙은 분홍 배경 판)
cell = 300
cols = 5
rows = (len(tiles) + cols - 1) // cols
sheet = np.full((rows * cell, cols * cell, 3), (205, 235, 205), np.uint8)
for idx, (k, sub) in enumerate(tiles):
    s = min((cell - 30) / sub.shape[1], (cell - 30) / sub.shape[0])
    t = cv2.resize(sub, (max(1, int(sub.shape[1] * s)), max(1, int(sub.shape[0] * s))), interpolation=cv2.INTER_AREA)
    r, c = divmod(idx, cols)
    ox = c * cell + (cell - t.shape[1]) // 2
    oy = r * cell + (cell - t.shape[0]) // 2 + 10
    a = t[..., 3:4] / 255.0
    sheet[oy:oy + t.shape[0], ox:ox + t.shape[1]] = (t[..., :3] * a + sheet[oy:oy + t.shape[0], ox:ox + t.shape[1]] * (1 - a)).astype(np.uint8)
    cv2.putText(sheet, str(k), (c * cell + 8, r * cell + 28), cv2.FONT_HERSHEY_SIMPLEX, 0.9, (0, 0, 160), 2)
Image.fromarray(sheet).save(outdir / "_preview.jpg", quality=88)
print(len(tiles), "objects ->", outdir)
