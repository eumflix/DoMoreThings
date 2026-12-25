"""단색(자홍/형광연두) 배경에서 그린 그림을 투명 PNG 로 자른다 (크로마키).

사용:
  python chroma_cut.py <그림> <출력폴더> magenta|green [최소면적]
  → <출력폴더>/01.png, 02.png ... (왼쪽 위부터 읽는 순서) + _preview.jpg(진한 보라 배경 위)

방식
 1. 배경색과의 거리로 알파를 만든다 (가까우면 투명, 멀면 불투명, 사이는 부드럽게).
    다리 사이·팔 사이처럼 '안쪽 빈 공간'도 같은 색이라 저절로 투명이 된다.
 2. 가장자리의 배경색 번짐(spill)을 지운다: 자홍은 빨강·파랑이 초록보다 튀는 만큼, 연두는 초록이 튀는 만큼 줄인다.
 3. 연결된 덩어리마다 잘라 저장한다.
"""
import sys
from pathlib import Path

import cv2
import numpy as np

KEYS = {"magenta": (255, 0, 255), "green": (0, 255, 0)}


def key_alpha(bgr, key, lo=60.0, hi=140.0):
    """배경색과의 색 거리(채도 중심)로 알파. lo 이하 = 배경, hi 이상 = 물체."""
    kb, kg, kr = (float(v) for v in KEYS[key][::-1])           # RGB -> BGR
    f = bgr.astype(np.float32)
    d = np.sqrt((f[..., 0] - kb) ** 2 + (f[..., 1] - kg) ** 2 + (f[..., 2] - kr) ** 2)
    return np.clip((d - lo) / (hi - lo), 0, 1)


def despill(bgr, alpha, key):
    """배경색이 가장자리에 섞여 물든 것을 빼낸다."""
    f = bgr.astype(np.float32)
    b, g, r = f[..., 0], f[..., 1], f[..., 2]
    if key == "magenta":
        # 자홍 = 빨강·파랑이 높고 초록이 낮다 → 초록보다 높은 만큼 빨강·파랑을 깎는다.
        lim = g + 0.0
        spill_b = np.maximum(b - np.maximum(lim, r * 0.55 + g * 0.45), 0)
        spill_r = np.maximum(r - np.maximum(lim, b * 0.55 + g * 0.45), 0)
        edge = alpha < 0.999
        m = cv2.dilate(edge.astype(np.uint8), np.ones((5, 5), np.uint8)).astype(bool) & (alpha > 0.01)
        b = np.where(m, b - spill_b * 0.9, b)
        r = np.where(m, r - spill_r * 0.9, r)
    else:
        lim = np.maximum(r, b)
        spill = np.maximum(g - lim, 0)
        edge = alpha < 0.999
        m = cv2.dilate(edge.astype(np.uint8), np.ones((5, 5), np.uint8)).astype(bool) & (alpha > 0.01)
        g = np.where(m, g - spill * 0.9, g)
    return np.clip(np.dstack([b, g, r]), 0, 255).astype(np.uint8)


def cut(path, outdir, key="magenta", min_area=8000):
    im = cv2.imread(str(path), cv2.IMREAD_COLOR)
    alpha = key_alpha(im, key)
    # 한 점짜리 잡티 제거 + 안쪽 구멍(작은 배경 조각)은 그대로 투명으로 둔다
    hard = (alpha > 0.5).astype(np.uint8)
    hard = cv2.morphologyEx(hard, cv2.MORPH_OPEN, np.ones((3, 3), np.uint8))
    n, lab, st, cen = cv2.connectedComponentsWithStats(hard, 8)
    keep = [j for j in range(1, n) if st[j, 4] >= min_area]
    # 읽는 순서: 위→아래 줄, 줄 안에서 왼→오
    # (예전 방식은 세로 중심을 시트 높이의 1/3 로 나눠 줄을 정해서, 한 줄 시트에서 중심이 경계 근처면 순서가 뒤섞였음 → 실제 간격으로 줄을 나눈다)
    if keep:
        med = float(np.median([st[j, 3] for j in keep]))
        rows = []
        for j in sorted(keep, key=lambda j: cen[j][1]):
            if rows and abs(cen[j][1] - cen[rows[-1][0]][1]) < 0.5 * med:
                rows[-1].append(j)
            else:
                rows.append([j])
        keep = [j for r in rows for j in sorted(r, key=lambda j: cen[j][0])]
    # 가장자리 한 줄은 배경색이 반쯤 섞인 픽셀이라 안쪽으로 1px 깎고 살짝 부드럽게 한다
    alpha = cv2.erode(alpha, np.ones((3, 3), np.uint8), iterations=1)
    alpha = np.clip((cv2.GaussianBlur(alpha, (0, 0), 0.7) - 0.15) / 0.85, 0, 1)
    clean = despill(im, alpha, key)
    out = Path(outdir)
    out.mkdir(parents=True, exist_ok=True)
    tiles = []
    for k, j in enumerate(keep, 1):
        x, y, w, h = st[j, :4]
        pad = 6
        x0, y0 = max(x - pad, 0), max(y - pad, 0)
        x1, y1 = min(x + w + pad, im.shape[1]), min(y + h + pad, im.shape[0])
        comp = (cv2.dilate((lab == j).astype(np.uint8), np.ones((9, 9), np.uint8)) > 0)
        a = np.where(comp, alpha, 0.0)[y0:y1, x0:x1]
        rgba = np.dstack([clean[y0:y1, x0:x1], (a * 255).astype(np.uint8)])
        cv2.imwrite(str(out / f"{k:02d}.png"), rgba)
        al = rgba[..., 3:4] / 255.0
        bg = np.array([90, 20, 70], np.float32)
        tiles.append(cv2.resize((rgba[..., :3] * al + bg * (1 - al)).astype(np.uint8),
                                (int(rgba.shape[1] * 300 / rgba.shape[0]), 300)))
    if tiles:
        cv2.imwrite(str(out / "_preview.jpg"), np.hstack(tiles))
    print(len(keep), "objects ->", out)


if __name__ == "__main__":
    a = sys.argv
    cut(a[1], a[2], a[3] if len(a) > 3 else "magenta", int(a[4]) if len(a) > 4 else 8000)
