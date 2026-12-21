"""인형극 무대 커튼 (생성 그림 사용).

    from stage_curtain import Curtain
    CURT = Curtain(W, H)                 # 기본: 위 물결 휘장만, 양옆 커튼 좁게
    CURT.draw(canvas_float_bgr, open_frac, t)   # open_frac 0=닫힘, 1=다 열림

- 그림: 같은 폴더의 curtain.webp (Flow 로 만든 붉은 무대 커튼, 그리스 남자 작업).
- 위 장식: 원본 그림에서 금색 술이 달린 '물결(스웨그) 휘장'만 잘라 쓰고, 그 뒤 세로 주름 커튼은 지운다.
  크기 val_scale 로 줄이고, 화면 위로 올려 val_depth(px) 만큼만 걸리듯 보인다.
- 양옆: 다 열렸을 때 side_open(px) 만큼만 보인다. 열릴수록 천이 가로로 모이며 어두워진다.
"""
import math, pathlib
import numpy as np
import cv2

HERE = pathlib.Path(__file__).parent
PERIOD = (160, 480)        # 1280 폭 기준 휘장 한 주기(술 ~ 술)


class Curtain:
    def __init__(self, W, H, side_open=24, val_scale=0.55, val_depth=26, img=HERE / "curtain.webp"):
        self.W, self.H, self.side_open = W, H, side_open
        full = cv2.resize(cv2.imread(str(img)), (1280, 720), interpolation=cv2.INTER_AREA).astype(np.float32)
        self.img = cv2.resize(full, (W, H), interpolation=cv2.INTER_AREA)
        # --- 물결 휘장만 잘라내기: 열마다 금색 술의 가장 아래까지
        top = full[:170]
        b, g, r = top[..., 0], top[..., 1], top[..., 2]
        gold = (r > 150) & (g > 110) & (b < 120) & (r - b > 70)
        rows = np.arange(top.shape[0])[:, None]
        low = np.where(gold, rows, -1).max(0).astype(np.float32)
        low = cv2.GaussianBlur(low[None, :], (0, 0), 1.2)[0]
        mask = (rows <= low[None, :] + 1).astype(np.float32)
        mask = cv2.GaussianBlur(mask, (0, 0), 0.8)
        x0, x1 = PERIOD
        tile = np.dstack([top[:, x0:x1], mask[:, x0:x1, None] * 255]).astype(np.float32)
        hh = int(tile.shape[0] * val_scale * W / 1280)
        ww = int(tile.shape[1] * val_scale * W / 1280)
        tile = cv2.resize(tile, (ww, hh), interpolation=cv2.INTER_AREA)
        reps = W // ww + 2
        strip = np.concatenate([tile] * reps, 1)
        off = (strip.shape[1] - W) // 2
        strip = strip[:, off:off + W]
        # 가장 깊은 술 끝이 val_depth 에 오도록 위로 올림
        a = strip[..., 3] > 60
        deepest = int(np.where(a.any(1))[0].max())
        shift = deepest - val_depth
        self.val = strip[shift:deepest + 4]
        # 휘장이 뒤(무대)에 드리우는 그림자
        sa = cv2.GaussianBlur(self.val[..., 3], (0, 0), 4) / 255.0
        self.val_shadow = np.zeros_like(sa)
        self.val_shadow[5:] = sa[:-5]

    def draw(self, c, open_frac, t):
        W, H = self.W, self.H
        half = W // 2
        so = self.side_open
        v = int(max(so * 0.6, min(half, so + (1 - open_frac) * (half - so) + 2 * math.sin(t * 1.3))))
        L, R = self.img[:, :half], self.img[:, half:]
        if v < half:
            g = 1.0 - 0.25 * open_frac
            L = cv2.resize(L, (v, H), interpolation=cv2.INTER_AREA) * g
            R = cv2.resize(R, (v, H), interpolation=cv2.INTER_AREA) * g
        c[:, :v] = L
        c[:, W - v:] = R
        for k in range(14):
            a = 0.35 * (1 - k / 14.0)
            if v + k < W: c[:, v + k] *= (1 - a)
            if W - v - 1 - k >= 0: c[:, W - v - 1 - k] *= (1 - a)
        vh = self.val.shape[0]
        roi = c[:vh]
        roi *= (1 - 0.45 * self.val_shadow[..., None])
        al = self.val[..., 3:4] / 255.0
        roi[:] = roi * (1 - al) + self.val[..., :3] * al
