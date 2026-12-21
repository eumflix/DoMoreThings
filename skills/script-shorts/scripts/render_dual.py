#!/usr/bin/env python3
"""투트랙 렌더링: 쇼츠(세로 9:16) 여러 편 + 종합편 롱폼(가로 16:9). 표준 라이브러리만 씀 (ffmpeg 필요).

  python render_dual.py shorts_plan.json --show make_show.py --out outdir [--draft] [--only 1,3] [--jobs 2]
                        [--shorts-only | --long-only] [--mode native|crop] [--dry-run]

모드
  native (기본)  쇼 코드가 아래 '렌더 계약'을 지키면, 쇼츠를 세로 구도로 직접 다시 그린다 (가장 보기 좋음).
  crop           쇼 코드가 계약을 모를 때: 롱폼을 한 번만 렌더링하고, 쇼츠는 ffmpeg 로 잘라
                 '흐린 확대 배경 위에 가로 영상을 얹은' 9:16 으로 만든다 (자막은 롱폼에 구워진 그대로).

렌더 계약 (쇼 코드 = make_show.py 가 지켜야 하는 명령줄)
  python make_show.py render [draft] --range T0 T1 --aspect 9:16|16:9 --out FILE [--part 1/8] [--title 문구] [--end-card 문구]
  · T0 T1 은 영상 시각(초). 롱폼은 --range 0 <전체>. draft 는 저화질(640x360 / 360x640).
  · 종료코드 0 이고 FILE 이 생겨야 성공.
참고 구현: examples/mini_make_show.py
"""
import argparse
import json
import os
import shutil
import subprocess
import sys
from concurrent.futures import ThreadPoolExecutor


def safe(name):
    return "".join(c if c not in '\\/:*?"<>|' else "_" for c in name).strip() or "video"


def show_cmd(show, py, kind, item, out, draft, aspect):
    cmd = [py, show, "render"] + (["draft"] if draft else [])
    cmd += ["--range", f"{item['t0']}", f"{item['t1']}", "--aspect", aspect, "--out", out]
    if kind == "short":
        cmd += ["--part", item["part"]]
        if item.get("title"):
            cmd += ["--title", item["title"]]
        if item.get("end_card"):
            cmd += ["--end-card", item["end_card"]]
    return cmd


def crop_cmd(long_mp4, item, out, draft):
    w, h = (360, 640) if draft else (1080, 1920)
    fg_w = w
    fc = (f"[0:v]split[a][b];[a]scale={w}:{h}:force_original_aspect_ratio=increase,crop={w}:{h},boxblur=24:6,eq=brightness=-0.12[bg];"
          f"[b]scale={fg_w}:-2[fg];[bg][fg]overlay=(W-w)/2:(H-h)/2,format=yuv420p[v]")
    return ["ffmpeg", "-y", "-loglevel", "error", "-ss", f"{item['t0']}", "-to", f"{item['t1']}", "-i", long_mp4,
            "-filter_complex", fc, "-map", "[v]", "-map", "0:a?", "-c:v", "libx264", "-crf", "24" if draft else "20",
            "-c:a", "aac", "-b:a", "96k" if draft else "128k", "-movflags", "+faststart", out]


def run(cmd, label, dry):
    print(("[dry] " if dry else "[run] ") + label)
    if dry:
        print("      " + " ".join(f'"{c}"' if " " in c else c for c in cmd))
        return label, 0, ""
    p = subprocess.run(cmd, capture_output=True, text=True, encoding="utf-8", errors="replace")
    tail = (p.stderr or p.stdout or "").strip().splitlines()[-3:]
    return label, p.returncode, " | ".join(tail)


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("plan")
    ap.add_argument("--show", required=True, help="쇼 코드(make_show.py) 경로")
    ap.add_argument("--out", default="out")
    ap.add_argument("--draft", action="store_true", help="저화질 초안 (롱폼 640x360 / 쇼츠 360x640)")
    ap.add_argument("--only", default="", help="이 번호의 쇼츠만 (예: 1,3). 롱폼은 그대로")
    ap.add_argument("--jobs", type=int, default=2, help="동시에 렌더링할 개수 (기본 2)")
    g = ap.add_mutually_exclusive_group()
    g.add_argument("--shorts-only", action="store_true")
    g.add_argument("--long-only", action="store_true")
    ap.add_argument("--mode", choices=["native", "crop"], default="native")
    ap.add_argument("--python", default=sys.executable)
    ap.add_argument("--dry-run", action="store_true")
    a = ap.parse_args(argv)
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8")
    with open(a.plan, encoding="utf-8") as f:
        plan = json.load(f)
    if a.mode == "crop" and not shutil.which("ffmpeg"):
        print("❌ ffmpeg 가 없습니다 (crop 모드에 필요)")
        return 2
    only = {int(x) for x in a.only.split(",") if x.strip()}
    base = safe(plan.get("title") or "show")
    os.makedirs(os.path.join(a.out, "shorts"), exist_ok=True)
    os.makedirs(os.path.join(a.out, "long"), exist_ok=True)
    long_out = os.path.join(a.out, "long", f"{base}_long{'_draft' if a.draft else ''}.mp4")
    shorts = [s for s in plan["shorts"] if not only or s["id"] in only]
    results = []

    def short_out(s):
        return os.path.join(a.out, "shorts", f"{base}_short{s['id']:02d}{'_draft' if a.draft else ''}.mp4")

    if a.mode == "crop":
        # 롱폼 먼저(쇼츠의 재료), 그다음 쇼츠는 빠른 ffmpeg 자르기
        if not a.shorts_only or not os.path.exists(long_out):
            results.append(run(show_cmd(a.show, a.python, "long", plan["long"], long_out, a.draft, "16:9"), "롱폼", a.dry_run))
        if not a.long_only:
            for s in shorts:
                results.append(run(crop_cmd(long_out, s, short_out(s), a.draft), f"쇼츠 {s['part']}", a.dry_run))
    else:
        jobs = []
        if not a.shorts_only:
            jobs.append((show_cmd(a.show, a.python, "long", plan["long"], long_out, a.draft, "16:9"), "롱폼"))
        if not a.long_only:
            for s in shorts:
                jobs.append((show_cmd(a.show, a.python, "short", s, short_out(s), a.draft, "9:16"), f"쇼츠 {s['part']}"))
        with ThreadPoolExecutor(max_workers=max(1, a.jobs)) as ex:
            futs = [ex.submit(run, c, l, a.dry_run) for c, l in jobs]
            results = [f.result() for f in futs]

    report = []
    bad = 0
    for label, rc, tail in results:
        ok = rc == 0
        bad += 0 if ok else 1
        report.append({"item": label, "ok": ok, "note": tail})
        if not ok:
            print(f"❌ {label}: {tail}")
    if not a.dry_run:
        with open(os.path.join(a.out, "render_report.json"), "w", encoding="utf-8") as f:
            json.dump({"mode": a.mode, "draft": a.draft, "results": report}, f, ensure_ascii=False, indent=1)
        made = [os.path.join(r, n) for r, _, ns in os.walk(a.out) for n in ns if n.endswith(".mp4")]
        print(f"완료: 성공 {len(results) - bad} / 실패 {bad}  (mp4 {len(made)}개, {a.out})")
    return 1 if bad else 0


if __name__ == "__main__":
    sys.exit(main())
