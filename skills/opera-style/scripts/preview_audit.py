#!/usr/bin/env python3
"""스크린샷 자체 점검 도우미 (reference/preview_checklist.md 의 항목으로 점검표를 만들고 검증한다).

  python preview_audit.py sheet  preview_dir                       프레임마다 자막 띠(아래 30%)를 확대해 audit_sub_N.jpg 로 모음
  python preview_audit.py init   preview_dir [--vertical] [--opera-frame] [--min-frames 10]
                                                                   audit.md(항목별 ✅/❌/N/A + 근거 표) 생성
  python preview_audit.py verify preview_dir                       점검표가 다 채워졌는지 검사 (통과 0, 아니면 1)

검증 규칙: 모든 항목에 ✅/❌/N/A · 근거 필수 · ✅ 의 근거에는 프레임 시각(또는 파일 이름)이 들어 있어야 하고 · ❌ 가 남으면 실패.
(Claude 가 실제로 봤는지를 코드가 증명할 수는 없다 — 그래서 '어느 프레임에서 무엇을 봤는지'를 적게 해서 대충 넘기기 어렵게 만든다.)
"""
import argparse
import pathlib
import re
import sys

HERE = pathlib.Path(__file__).resolve().parent
CHECKLIST = HERE.parent / "reference" / "preview_checklist.md"
FRAME_EXT = {".jpg", ".jpeg", ".png"}
SKIP_PREFIX = ("grid", "audit")
ITEM_RE = re.compile(r"^- \[([A-Z]+-\d+)\]\s+(.*)$")


def frames(d):
    return sorted(p for p in pathlib.Path(d).iterdir() if p.suffix.lower() in FRAME_EXT and not p.name.lower().startswith(SKIP_PREFIX))


def numbers(text):
    out = set()
    for m in re.finditer(r"\d+(?:\.\d+)?", text):
        try:
            out.add(float(m.group(0)))
        except ValueError:
            pass
    return out


def load_items(vertical, opera_frame):
    items = []
    for line in CHECKLIST.read_text(encoding="utf-8").splitlines():
        m = ITEM_RE.match(line)
        if not m:
            continue
        iid, text = m.group(1), m.group(2)
        if "〔세로〕" in text and not vertical:
            continue
        if "〔오페라틀〕" in text and not opera_frame:
            continue
        items.append((iid, text.replace("〔세로〕", "").replace("〔오페라틀〕", "").strip()))
    return items


def cmd_sheet(d):
    import cv2
    import numpy as np
    fs = frames(d)
    if not fs:
        print("❌ 프레임(jpg/png)이 없습니다")
        return 1
    tiles = []
    for f in fs:
        im = cv2.imread(str(f))
        if im is None:
            continue
        h, w = im.shape[:2]
        band = im[int(h * 0.70):]
        tw = 960
        band = cv2.resize(band, (tw, int(band.shape[0] * tw / band.shape[1])), interpolation=cv2.INTER_CUBIC)
        cv2.rectangle(band, (0, 0), (tw, 26), (0, 0, 0), -1)
        cv2.putText(band, f.stem, (8, 19), cv2.FONT_HERSHEY_SIMPLEX, 0.6, (80, 255, 255), 1, cv2.LINE_AA)
        tiles.append(band)
    per = 6
    n = 0
    for i in range(0, len(tiles), per):
        chunk = tiles[i:i + per]
        hmax = max(t.shape[0] for t in chunk)
        chunk = [cv2.copyMakeBorder(t, 0, hmax - t.shape[0], 0, 0, cv2.BORDER_CONSTANT, value=(20, 20, 20)) for t in chunk]
        n += 1
        out = pathlib.Path(d) / f"audit_sub_{n}.jpg"
        cv2.imwrite(str(out), np.vstack(chunk), [cv2.IMWRITE_JPEG_QUALITY, 88])
        print("→", out)
    print(f"프레임 {len(tiles)}장의 자막 띠 확대본 {n}장. 열어서 아바타·이름표·글자·가림을 확인하세요.")
    return 0


def cmd_init(d, vertical, opera_frame, min_frames):
    fs = frames(d)
    items = load_items(vertical, opera_frame)
    out = pathlib.Path(d) / "audit.md"
    lines = [f"# 스크린샷 자체 점검 — {pathlib.Path(d).resolve().name}",
             "",
             f"프레임 {len(fs)}장 (최소 {min_frames}장): " + ", ".join(f.stem for f in fs),
             "",
             "결과 칸에는 ✅ / ❌ / N/A 중 하나, 근거 칸에는 **프레임(시각 또는 파일 이름)과 본 내용 한 줄**을 적는다. N/A 는 이유를 적는다.",
             "",
             "| ID | 항목 | 결과 | 근거 |", "|---|---|---|---|"]
    for iid, text in items:
        lines.append(f"| {iid} | {text.replace('|', '/')} |  |  |")
    lines += ["", f"<!-- min_frames={min_frames} vertical={int(vertical)} opera_frame={int(opera_frame)} -->"]
    out.write_text("\n".join(lines) + "\n", encoding="utf-8")
    print(f"점검표 {len(items)}항목 → {out}")
    if len(fs) < min_frames:
        print(f"⚠️  프레임이 {len(fs)}장 — {min_frames}장 이상 찍어야 verify 를 통과합니다")
    return 0


def cmd_verify(d):
    p = pathlib.Path(d) / "audit.md"
    if not p.exists():
        print("❌ audit.md 가 없습니다 (먼저 init)")
        return 1
    text = p.read_text(encoding="utf-8")
    m = re.search(r"min_frames=(\d+)", text)
    min_frames = int(m.group(1)) if m else 10
    fs = frames(d)
    keys = set()
    for f in fs:
        keys |= numbers(f.stem)
    stems = {f.stem.lower() for f in fs}
    errs, bad, n_ok, n_na = [], [], 0, 0
    if len(fs) < min_frames:
        errs.append(f"프레임이 {len(fs)}장 — {min_frames}장 이상이어야 합니다")
    rows = [r for r in text.splitlines() if r.startswith("| ") and re.match(r"\|\s*[A-Z]+-\d+\s*\|", r)]
    if not rows:
        errs.append("점검표 행이 없습니다")
    for r in rows:
        cells = [c.strip() for c in r.strip().strip("|").split("|")]
        if len(cells) < 4:
            errs.append(f"{cells[0]}: 칸 구분(|)이 깨졌습니다")
            continue
        iid, res, ev = cells[0], cells[2], cells[3]
        if res not in ("✅", "❌", "N/A"):
            errs.append(f"{iid}: 결과가 비었거나 잘못됨 ('{res}') — ✅/❌/N/A")
            continue
        if len(ev) < 6:
            errs.append(f"{iid}: 근거가 없습니다 (프레임과 본 것을 적으세요)")
            continue
        if res == "✅":
            has_frame = bool(numbers(ev) & keys) or any(s in ev.lower() for s in stems)
            if not has_frame:
                errs.append(f"{iid}: ✅ 의 근거에 프레임(시각·파일 이름)이 없습니다")
            else:
                n_ok += 1
        elif res == "❌":
            bad.append((iid, ev))
        else:
            n_na += 1
    for iid, ev in bad:
        errs.append(f"{iid}: ❌ 가 남았습니다 — 고치고 다시 찍어 다시 점검하세요 ({ev[:60]})")
    if errs:
        print(f"점검 실패 ({len(errs)}건)")
        for e in errs:
            print("  ✗", e)
        return 1
    print(f"✅ 점검 통과: {n_ok}항목 확인, {n_na}항목 해당 없음 (프레임 {len(fs)}장). 보고에 '자체 점검 {len(rows)}항목'을 적으세요.")
    return 0


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("cmd", choices=["sheet", "init", "verify"])
    ap.add_argument("dir")
    ap.add_argument("--vertical", action="store_true", help="세로 쇼츠 항목 포함")
    ap.add_argument("--opera-frame", action="store_true", help="프롤로그·에필로그 항목 포함")
    ap.add_argument("--min-frames", type=int, default=10)
    a = ap.parse_args(argv)
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8")
    if a.cmd == "sheet":
        return cmd_sheet(a.dir)
    if a.cmd == "init":
        return cmd_init(a.dir, a.vertical, a.opera_frame, a.min_frames)
    return cmd_verify(a.dir)


if __name__ == "__main__":
    sys.exit(main())
