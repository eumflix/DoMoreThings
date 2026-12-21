"""잘라 낸 투명 PNG 의 가장자리 흰 테두리 제거.

사용 (파일/폴더 단위, 원본은 그대로 두고 <이름>_clean.png 로 저장):
    python defringe.py <png 또는 폴더> [--erode 3] [--white|--no-white] [--gaps]

- --gaps (gaps=True): 팔과 몸 사이처럼 인물 안쪽에 남은 흰 틈과 그 위 회색 그림자를 지운다.
               인물은 항상 켜는 것을 권장. 위쪽 42%(목깃·눈·흰머리)는 건드리지 않는다(gap_top 으로 조절).
- --prop-gaps (gaps="prop"): 소품용. 의자 다리 사이·이젤 틀 안·화분 손잡이 등 바깥과 이어진 흰 틈만 지운다.
               사방이 막힌 흰 부분(창유리, 전등갓, 흰 종이)은 그림으로 보고 남긴다.
               흰 물체(침대·이불·흰 커튼)는 쓰지 말 것.

코드에서 불러 쓰기:
    from defringe import defringe          # im: cv2.imread(path, cv2.IMREAD_UNCHANGED) (BGRA)
    im = defringe(im, erode=3, white=True)  # 그 뒤 알파 곱해 쓰기

- white="smart": 흰 옷 입은 인물용. 흰 테두리 안쪽이 색 있는 부분(머리카락·피부)일 때만 지우고 흰 옷 가장자리는 남긴다.
- white=True : 가장자리 7px 안의 '거의 흰'(채널 최솟값>200) 픽셀을 지운다. 흰 스티커 외곽선 제거용.
               흰 옷(잠옷 등)을 입은 인물·흰 시트에는 쓰지 말 것(옷 가장자리가 같이 깎여 반투명해짐) → white=False.
- erode      : 알파를 안쪽으로 깎는 횟수(3x3 타원). 인물은 3, 소품은 2, 흰 물체(침대·이불)는 1.
- 마지막에 알파를 0.8px 블러해 가장자리를 부드럽게 한다.
"""
import sys, pathlib
import numpy as np
import cv2


def gap_mask(im, top=0.42, bright=236, min_area=300, enclosed=True):
    """팔과 몸 사이처럼 인물 안쪽에 남은 흰 배경(+그 위 회색 그림자) 찾기.
    - 바깥 투명 영역에서 '흰색/옅은 회색'을 따라 번져 들어가 좁은 입구로 이어진 틈을 잡는다.
    - 완전히 막힌 큰 흰 덩어리도 잡는다.
    - 위쪽 top 비율(목깃·눈·흰머리)은 건드리지 않는다. 흰 깃이 더 아래에 있으면 top 을 키운다."""
    h, w = im.shape[:2]
    rgb = im[..., :3].astype(np.int16)
    a = im[..., 3]
    sat = rgb.max(2) - rgb.min(2)
    low = np.zeros((h, w), bool); low[int(h * top):] = True
    allowed = ((((rgb.min(2) > bright) & (sat < 26)) | ((rgb.min(2) > 165) & (sat < 30))) & low).astype(np.uint8)
    seed = (a < 20).astype(np.uint8)
    k = np.ones((3, 3), np.uint8)
    reach = seed.copy()
    while True:
        nxt = cv2.dilate(reach, k) & (allowed | seed)
        if (nxt != reach).sum() == 0:
            break
        reach = nxt
    out = (reach > 0) & (a >= 20)
    n, lab, st, cen = cv2.connectedComponentsWithStats((allowed & (a >= 20)).astype(np.uint8), 8)
    for j in range(1, n if enclosed else 1):
        if cen[j][1] / h >= top + 0.02 and st[j, 4] >= min_area:
            out |= lab == j
    if not enclosed:
        # 소품: 사방이 막힌 틈은 '종이 배경처럼 아주 하얗고 무늬 없는' 덩어리만 지운다 (창유리·캔버스·전등갓은 남음)
        pure = ((rgb.min(2) > 242) & (sat < 14) & (a >= 20)).astype(np.uint8)
        n2, lab2, st2, _ = cv2.connectedComponentsWithStats(pure, 8)
        for j in range(1, n2):
            if st2[j, 4] < 40:
                continue
            m = lab2 == j
            ring = cv2.dilate(m.astype(np.uint8), k, iterations=3).astype(bool) & ~m & (a >= 20)
            # 둘레가 진한 색(나무·천)으로 둘러싸인 순백 = 뒤 배경이 보이는 틈
            if ring.any() and rgb[ring].min(1).mean() < 185 and rgb[m].std() < 5:
                out |= m
    grow = cv2.dilate(out.astype(np.uint8), k, iterations=2).astype(bool)
    return out | (grow & (rgb.min(2) > 200) & (sat < 30))


def defringe(im, erode=2, white=False, gaps=False, gap_top=0.42, white_from=0.0, clear_below=None, rim=0, rim_from=0.0, rim_top=0):
    """gaps: False | True/"char"(인물) | "prop"(소품: 위아래 전부, 바깥과 이어진 틈만; 막힌 흰 부분은 그림으로 보고 남김)."""
    if gaps:
        im = im.copy()
        if gaps == "prop":
            g = gap_mask(im, top=0.0, enclosed=False)
        else:
            g = gap_mask(im, gap_top)
        im[..., 3][g] = 0
    if clear_below is not None:
        # 다리가 있는 아래쪽(협탁·의자·이젤 다리 사이)에 남은 옅은 무채색(흰색·회색)은 전부 배경으로 보고 지운다.
        im = im.copy()
        r16 = im[..., :3].astype(np.int16)
        light = (r16.min(2) > 150) & ((r16.max(2) - r16.min(2)) < 45)
        light[:int(im.shape[0] * clear_below)] = False
        light = cv2.dilate(light.astype(np.uint8), np.ones((3, 3), np.uint8), iterations=1).astype(bool)
        light[:int(im.shape[0] * clear_below)] = False
        im[..., 3][light] = 0
    if rim:
        # 흰 물체(침대 베개·매트리스) 때문에 white 모드를 못 쓸 때: 바깥에서 rim px 안쪽의 밝은 무채색만 지운다.
        im = im.copy()
        a0 = (im[..., 3] > 128).astype(np.uint8)
        d0 = cv2.distanceTransform(a0, cv2.DIST_L2, 3)
        r16 = im[..., :3].astype(np.int16)
        lim = np.full(d0.shape, float(rim)); lim[:int(im.shape[0] * rim_from)] = rim_top   # 윗부분은 rim_top(작게)
        lt = (r16.min(2) > 165) & ((r16.max(2) - r16.min(2)) < 45) & (d0 <= lim)
        im[..., 3][lt] = 0
    a = im[..., 3] > 128
    ab = a.astype(np.uint8)
    if white:
        d = cv2.distanceTransform(ab, cv2.DIST_L2, 3)
        rgb16 = im[..., :3].astype(np.int16)
        sat = rgb16.max(2) - rgb16.min(2)
        near_white = rgb16.min(2) > 200
        # 흰 배경 위에 그려진 '종이 그림자'(옅은 무채색 회색) 띠도 배경으로 본다 — 가장자리 10px 안에서만
        shadow_halo = (sat < 22) & (rgb16.min(2) > 160) & (d <= 10)
        # 종이 가장자리의 옅은 크림·회색 띠(조금 따뜻한 흰색)도 바깥 12px 안이면 지운다 (피부는 채도가 높아 남음)
        cream_rim = (sat < 45) & (rgb16.min(2) > 165) & (d <= 12)
        near_white |= shadow_halo | cream_rim
        near_white[:int(im.shape[0] * white_from)] = False   # 위쪽 흰 부분(침대 매트리스·베개 등) 보호
        if white == "smart":
            # 흰 옷 입은 인물용: 흰 가장자리 바로 안쪽이 '색 있는 부분'(머리카락·피부)일 때만 지움.
            # 흰 잠옷 가장자리는 안쪽도 흰색이라 남는다.
            colored = ((im[..., :3].min(2) <= 200) & a).astype(np.float32)
            inside = a.astype(np.float32)
            win = (21, 21)
            frac = cv2.blur(colored, win) / np.maximum(cv2.blur(inside, win), 1e-3)
            near_white &= frac > 0.45
        ab = (ab & ~(((d <= 7) | shadow_halo | cream_rim) & near_white)).astype(np.uint8)
    if erode > 0:
        ab = cv2.erode(ab, cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (3, 3)), iterations=erode)
    al = cv2.GaussianBlur(ab.astype(np.float32), (0, 0), 0.8) * 255.0
    out = im.astype(np.float32).copy()
    out[..., 3] = al
    return out


def main():
    args = sys.argv[1:]
    if not args:
        print(__doc__); return
    erode = 3
    white = True
    if "--erode" in args:
        i = args.index("--erode"); erode = int(args[i + 1]); del args[i:i + 2]
    if "--no-white" in args: white = False; args.remove("--no-white")
    if "--white" in args: white = True; args.remove("--white")
    gaps = False
    if "--gaps" in args: gaps = True; args.remove("--gaps")
    if "--prop-gaps" in args: gaps = "prop"; args.remove("--prop-gaps")
    p = pathlib.Path(args[0])
    files = sorted(p.glob("[0-9]*.png")) if p.is_dir() else [p]
    for f in files:
        im = cv2.imread(str(f), cv2.IMREAD_UNCHANGED)
        if im is None or im.ndim != 3 or im.shape[2] != 4:
            print("건너뜀(투명 PNG 아님):", f); continue
        out = defringe(im, erode, white, gaps)
        dst = f.with_name(f.stem + "_clean.png")
        cv2.imwrite(str(dst), np.clip(out, 0, 255).astype(np.uint8))
        print("저장", dst)


if __name__ == "__main__":
    main()







