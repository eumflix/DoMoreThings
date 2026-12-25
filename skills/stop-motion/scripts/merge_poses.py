"""여러 시트로 나눠 그린 포즈를 한 폴더로 합친다: 크기·발 위치·가운데를 맞추고 같은 크기의 투명판에 얹는다.
이렇게 해야 팔을 든 포즈에서 몸이 작아지거나, 포즈가 바뀔 때 인물이 좌우로 튀지 않는다.

python merge_poses.py <출력폴더> <폴더[:번호,번호…][@배율]> [<폴더…> …]
예: python merge_poses.py assets/walk assets/walk_a assets/walk_b:1,2,3 assets/walk_c@1.04
  시트별 배율은 포즈 키의 중앙값으로 자동 계산한다. 팔을 든 포즈가 많은 시트처럼 자동값이 틀리면 @배율 로 직접 준다(자동값 대신 씀).
"""
import sys
from pathlib import Path
import numpy as np
from PIL import Image


def load(spec):
    scale = None
    if "@" in spec:
        spec, s = spec.rsplit("@", 1)
        scale = float(s)
    ids = None
    head, sep, tail = spec.rpartition(":")
    if sep and tail.replace(",", "").isdigit():
        spec, ids = head, [int(v) for v in tail.split(",")]
    d = Path(spec)
    fs = [d / f"{i:02d}.png" for i in ids] if ids else sorted(d.glob("[0-9][0-9].png"))
    ims = [Image.open(f).convert("RGBA") for f in fs]
    return [im.crop(im.getchannel("A").point(lambda v: 255 if v > 40 else 0).getbbox()) for im in ims], scale


def main(out, specs):
    groups = [load(s) for s in specs]
    ref = np.median([im.height for im in groups[0][0]])
    ims = []
    for spec, (g, sc) in zip(specs, groups):
        k = sc or ref / np.median([im.height for im in g])
        print(f"{spec}: {len(g)}장, 배율 {k:.3f}")
        ims += [im.resize((max(1, round(im.width * k)), max(1, round(im.height * k))), Image.LANCZOS) for im in g]
    cx = []
    for im in ims:                                  # 몸 무게중심을 가운데로
        a = np.asarray(im.getchannel("A")).astype(float).sum(0)
        cx.append((a * np.arange(len(a))).sum() / a.sum())
    half = int(max(max(c, im.width - c) for c, im in zip(cx, ims))) + 4
    top = max(im.height for im in ims)
    out = Path(out)
    out.mkdir(parents=True, exist_ok=True)
    pv = Image.new("RGB", (len(ims) * 260, 300), (70, 20, 90))
    for i, (c, im) in enumerate(zip(cx, ims), 1):
        p = Image.new("RGBA", (2 * half, top), (0, 0, 0, 0))
        p.paste(im, (round(half - c), top - im.height))
        p.save(out / f"{i:02d}.png")
        q = p.copy()
        q.thumbnail((250, 290))
        pv.paste(q, ((i - 1) * 260 + (260 - q.width) // 2, 295 - q.height), q)
    pv.save(out / "_preview.jpg")
    print(len(ims), "장 ->", out, f"(판 {2 * half}x{top}, place 의 h 는 가장 키 큰 포즈 기준)")


if __name__ == "__main__":
    main(sys.argv[1], sys.argv[2:])
