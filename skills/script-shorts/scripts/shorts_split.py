#!/usr/bin/env python3
"""실제 음성 길이(timing.json)로 쇼츠별 자르는 시각을 정해 shorts_plan.json 을 만든다. 표준 라이브러리만 씀.

  python shorts_split.py script.json timing.json [--out shorts_plan.json] [--max 59] [--min 20]

timing.json: opera-style 의 *_prep_voice.py 가 만드는 {"dur": 전체 길이, "segs": [[시작, 끝, 화자], ...]}
  — segs 는 대본의 모든 대사를 *순서대로* 하나씩 가리켜야 한다 (script_plan.py flat 과 같은 순서·개수).
시각은 전부 '영상 시각'(= 음성 시각 + OFF 0.9초). 쇼를 만드는 코드의 --range 에 그대로 넣는다.
쇼츠 사이 무음 구간은 한가운데에서 갈라서, 이웃 쇼츠에 앞뒤 대사 소리가 섞이지 않게 한다.
"""
import argparse
import json
import sys

OFF, TAIL = 0.9, 1.1     # 영상 앞·뒤 여유 (롱폼은 음성 앞 0.9초, 뒤 1.1초)
PRE, POST = 0.5, 0.9     # 쇼츠 첫 대사 앞·마지막 대사 뒤에 남길 여유(음성 시각 기준)


def split(sc, tm, max_sec=59.0, min_sec=20.0, off=OFF, tail=TAIL):
    segs = tm["segs"]
    lines = []
    for s in sc["scenes"]:
        for ln in s["lines"]:
            lines.append((s["id"], s["short"]))
    if len(lines) != len(segs):
        raise SystemExit(f"❌ 대사 {len(lines)}줄인데 timing.json 구간은 {len(segs)}개입니다. "
                         "음성 다듬기에서 줄이 합쳐졌거나 쪼개졌는지 확인하세요 (줄 순서·개수가 같아야 함).")
    dur = float(tm["dur"])
    by_short = {}
    for k, (scene, short) in enumerate(lines):
        by_short.setdefault(short, []).append(k)
    order = sorted(by_short)
    shorts, warns = [], []
    for n, i in enumerate(order):
        idx = by_short[i]
        a, b = idx[0], idx[-1]
        first_start, last_end = float(segs[a][0]), float(segs[b][1])
        prev_end = float(segs[a - 1][1]) if a > 0 else None
        next_start = float(segs[b + 1][0]) if b + 1 < len(segs) else None
        v0 = first_start - PRE
        v1 = last_end + POST
        if prev_end is not None:
            v0 = max(v0, (prev_end + first_start) / 2)
        if next_start is not None:
            v1 = min(v1, (last_end + next_start) / 2)
        v0 = max(0.0, v0)
        v1 = min(dur, v1)
        t0, t1 = v0 + off, v1 + off           # 영상 시각
        d = t1 - t0
        meta = next((s for s in sc["shorts"] if s["id"] == i), {})
        item = {"id": i, "title": meta.get("title", ""), "end_card": meta.get("end_card", ""),
                "part": f"{n + 1}/{len(order)}", "t0": round(t0, 2), "t1": round(t1, 2), "dur": round(d, 2),
                "scenes": sorted({lines[k][0] for k in idx}, key=[x[0] for x in lines].index),
                "lines": [a, b]}
        if d > max_sec:
            warns.append(f"쇼츠 {i}: {d:.1f}초 — {max_sec:.0f}초 초과. 대사를 줄이거나 장면을 다음 쇼츠로 넘기고 다시 만드세요")
        elif d < min_sec:
            warns.append(f"쇼츠 {i}: {d:.1f}초 — {min_sec:.0f}초 미만")
        shorts.append(item)
    return {"title": sc.get("title", ""), "off": off, "tail": tail,
            "long": {"t0": 0.0, "t1": round(dur + off + tail, 2), "dur": round(dur + off + tail, 2)},
            "shorts": shorts, "warnings": warns}


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("script")
    ap.add_argument("timing")
    ap.add_argument("--out", default="shorts_plan.json")
    ap.add_argument("--max", type=float, default=59.0)
    ap.add_argument("--min", type=float, default=20.0)
    ap.add_argument("--off", type=float, default=OFF, help="영상 앞 여유(초). 음성이 영상 0초부터 시작하는 쇼(traviata)는 0")
    ap.add_argument("--tail", type=float, default=TAIL, help="영상 뒤 여유(초)")
    a = ap.parse_args(argv)
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8")
    with open(a.script, encoding="utf-8") as f:
        sc = json.load(f)
    with open(a.timing, encoding="utf-8") as f:
        tm = json.load(f)
    plan = split(sc, tm, a.max, a.min, a.off, a.tail)
    with open(a.out, "w", encoding="utf-8") as f:
        json.dump(plan, f, ensure_ascii=False, indent=1)
    print(f"롱폼 {plan['long']['dur']:.1f}초 + 쇼츠 {len(plan['shorts'])}편 → {a.out}")
    for s in plan["shorts"]:
        print(f"  쇼츠 {s['part']} [{s['t0']:.1f}~{s['t1']:.1f}] {s['dur']:.1f}초  {s['title']}  ({','.join(s['scenes'])})")
    for w in plan["warnings"]:
        print("⚠️ ", w)
    return 1 if plan["warnings"] else 0


if __name__ == "__main__":
    sys.exit(main())
