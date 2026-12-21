#!/usr/bin/env python3
# 주의: 이 파일은 opera-style/scripts 와 puppet-style/scripts 에 같은 내용으로 둔다(스킬이 따로 설치되므로). 고칠 때 두 곳을 같이 고칠 것.
"""오페라·퍼펫 BGM: 장면별 음악 계획 → 점검 → 이어지는 믹스(bgm_mix.wav). 표준 라이브러리 + ffmpeg/ffprobe 만 쓴다.

  python bgm_build.py plan  script.json timing.json [--off 0.9] [--out bgm_plan.json]
        대본의 장면별 `music` 칸과 실제 음성 시각으로 bgm_plan.json 뼈대를 만든다 (같은 음악이 이어지는 장면은 한 큐로 합침).
  python bgm_build.py scenes scene_times.json [--out bgm_plan.json]
        (퍼펫스타일처럼 대본 없이) 장면 시각표 {"total": 초, "scenes": [{"id","start","end","music"}]} 로 같은 계획을 만든다.
  python bgm_build.py check bgm_plan.json [--dir bgm]
        파일이 있는지·권리(license)가 적혔는지·음질을 점검하고, 안 되는 것은 bgm_request.md(사용자에게 요청할 목록)로 쓴다. 문제 있으면 종료코드 1.
  python bgm_build.py mix   bgm_plan.json [--voice voice.wav] --voice-delay 0.9 --total 150 [--out bgm_mix.wav]
        큐마다 잘라 맞추고 → 소리 크기 맞춤 → 페이드인·아웃 → 이웃 큐와 겹쳐 이어 붙임(크로스페이드) → 음성이 나올 때 자동으로 낮춤 → bgm_mix.wav.
        bgm_mix.wav 는 '영상 시각' 기준(0초 = 영상 0초)이라, 쇼츠 구간 렌더(shorts_kit)가 그대로 잘라 쓴다.

bgm_plan.json
  {"xfade": 3.0, "intro_fade": 2.0, "outro_fade": 3.0,
   "cues": [{"id": "c1", "start": 0.0, "end": 41.2, "type": "aria"|"mood", "title": "...", "composer": "...", "mood": "tense",
             "file": "bgm/c1.mp3", "from": 0.0, "license": "PD/CC0/CC-BY/생성/사용자제공", "source": "URL 또는 설명",
             "gain_db": 0, "duck": "light"|"strong"|"none", "scenes": ["S1","S2"],
             "year": 1914, "restore": "auto"|"none"|"light"|"strong"}]}
  type aria  : 유명 아리아의 저작권 없는 음원(없으면 사용자에게 요청). 길이가 모자라면 끝에서 부드럽게 사라진다(반복하지 않음).
  type mood  : 음악을 새로 만들어(music_create) 깐다. 큐가 트랙보다 길면 반복(이음새 경고).
  restore    : 오래된 녹음의 잡음(치직·클릭·럼블) 줄이기. 기본 auto = 녹음 연도(year, 없으면 제목·출처에 적힌 연도)가 1960년 이전인 aria 는 strong,
               그 밖은 none. strong = 럼블 제거(80Hz↓) + 클릭 제거(adeclick) + 스펙트럼 잡음 12dB 감소(afftdn) + 6.5kHz↑ 차단.
               light = 럼블·클릭 제거 + 7kHz↑ 차단. 소리가 먹먹하면 light 로 낮출 것. (시험: 1911·1914년 녹음에서 strong 선택됨)
  start/end  : 영상 시각. 이웃 큐는 xfade/2 만큼 겹쳐 이어진다. 큐 사이에 빈 구간이 있으면 음악이 완전히 사라졌다가 다시 들어온다.
"""
import argparse
import json
import pathlib
import re
import subprocess
import sys

SR = 44100
LUFS = {"aria": -22.0, "mood": -27.0}         # 큐 기준 소리 크기(음성은 보통 -18 안팎): 배경은 음성보다 한참 작게, 아리아는 조금 크게
DUCK = {"strong": (0.02, 10.0), "light": (0.04, 3.5)}   # 음성이 나올 때 낮춤: (문턱, 비율)
MIN_KBPS, MIN_SR = 96, 32000
OLD_BEFORE = 1960                              # 이 해보다 이전 녹음이면 restore auto 가 strong
RESTORE = {
    "light": "highpass=f=80,adeclick=t=2:w=55:o=75,lowpass=f=7000",
    "strong": "highpass=f=80,adeclick=t=2:w=55:o=75,afftdn=nr=12:nf=-45:tn=1,lowpass=f=6500",
}


def restore_mode(c):
    """큐의 잡음 정리 단계: none|light|strong. auto 는 1960년 이전 aria 만 strong."""
    m = (c.get("restore") or "auto").lower()
    if m in ("none", "light", "strong"):
        return m
    if c.get("type") != "aria":
        return "none"
    y = c.get("year")
    if not y:
        found = re.findall(r"(?<!\d)(1[89]\d\d|20[0-2]\d)(?!\d)", " ".join(str(c.get(k) or "") for k in ("title", "license", "source")))
        y = int(found[0]) if found else None
    return "strong" if y and int(y) < OLD_BEFORE else "none"
OK_LIC = ("PD", "CC0", "CC-BY", "CC BY", "생성", "사용자", "public domain", "퍼블릭", "공개")


def sh(cmd):
    return subprocess.run(cmd, capture_output=True, text=True, encoding="utf-8", errors="replace")


def probe(path):
    r = sh(["ffprobe", "-v", "error", "-select_streams", "a:0", "-show_entries", "stream=sample_rate,bit_rate,channels:format=duration,bit_rate",
            "-of", "json", str(path)])
    try:
        j = json.loads(r.stdout)
        st = j["streams"][0]
        br = int(st.get("bit_rate") or j["format"].get("bit_rate") or 0) // 1000
        return {"sr": int(st["sample_rate"]), "kbps": br, "dur": float(j["format"]["duration"]), "ch": int(st.get("channels", 2))}
    except Exception:
        return None


# ------------------------------------------------------------------ plan
def cmd_plan(a):
    sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[2] / "script-shorts" / "scripts"))
    sc = json.load(open(a.script, encoding="utf-8"))
    tm = json.load(open(a.timing, encoding="utf-8"))
    segs = tm["segs"]
    lines = [(s["id"], s.get("music")) for s in sc["scenes"] for _ in s["lines"]]
    if len(lines) != len(segs):
        raise SystemExit(f"❌ 대사 {len(lines)}줄인데 timing.json 구간은 {len(segs)}개입니다")
    dur = float(tm["dur"])
    total = dur + a.off + a.tail
    spans, k = [], 0
    for s in sc["scenes"]:
        n = len(s["lines"])
        first, last = float(segs[k][0]), float(segs[k + n - 1][1])
        v0 = first - 0.5 if k == 0 else (float(segs[k - 1][1]) + first) / 2
        v1 = last + 0.9 if k + n >= len(segs) else (last + float(segs[k + n][0])) / 2
        spans.append((s["id"], max(0.0, v0) + a.off, min(dur, v1) + a.off, s.get("music")))
        k += n
    spans[0] = (spans[0][0], 0.0, spans[0][2], spans[0][3])
    spans[-1] = (spans[-1][0], spans[-1][1], total, spans[-1][3])
    return write_plan(spans, total, a.out)


def write_plan(spans, total, out):
    """spans: [(장면 id, 시작, 끝, music dict|None)] (영상 시각) → bgm_plan.json"""
    cues = []
    for sid, t0, t1, m in spans:
        if not m or m.get("type") == "none":
            continue
        key = (m.get("type"), m.get("title") or m.get("mood"))
        if cues and cues[-1]["_key"] == key and abs(cues[-1]["end"] - t0) < 0.01:
            cues[-1]["end"] = round(t1, 2)
            cues[-1]["scenes"].append(sid)
            continue
        c = {"id": f"c{len(cues) + 1}", "start": round(t0, 2), "end": round(t1, 2), "type": m.get("type", "mood"),
             "title": m.get("title", ""), "composer": m.get("composer", ""), "mood": m.get("mood", ""),
             "file": "", "from": float(m.get("from", 0)), "license": "", "source": "", "gain_db": 0.0,
             "duck": m.get("duck", "light" if m.get("type") == "aria" else "strong"), "scenes": [sid], "_key": key}
        cues.append(c)
    for c in cues:
        c.pop("_key")
    plan = {"xfade": 3.0, "intro_fade": 2.0, "outro_fade": 3.0, "total": round(total, 2), "cues": cues}
    json.dump(plan, open(out, "w", encoding="utf-8"), ensure_ascii=False, indent=1)
    print(f"큐 {len(cues)}개 → {out}  (총 {total:.1f}초)")
    for c in cues:
        who = f"{c['composer']} {c['title']}".strip() if c["type"] == "aria" else c["mood"]
        print(f"  {c['id']} [{c['start']:.1f}~{c['end']:.1f}] {c['type']:4s} {who}  ← {','.join(c['scenes'])}")
    print("다음: aria 는 저작권 없는 음원을 찾아 file/license/source 를 채우고, mood 는 music_create 로 만들어 file 을 채운 뒤 check.")
    return 0


def cmd_scenes(a):
    """대본·음성 없이 장면 시각표만 있을 때(퍼펫스타일): scene_times.json = {"total": 초, "scenes": [{"id","start","end","music"}]}"""
    d = json.load(open(a.times, encoding="utf-8"))
    spans = [(s["id"], float(s["start"]), float(s["end"]), s.get("music")) for s in d["scenes"]]
    return write_plan(spans, float(d["total"]), a.out)


# ------------------------------------------------------------------ check
def check_plan(plan, base):
    problems, notes = [], []
    cues = plan["cues"]
    prev_end = None
    for c in cues:
        tag = f"{c['id']} ({c.get('title') or c.get('mood')})"
        span = c["end"] - c["start"]
        if span <= 0:
            problems.append((c, f"{tag}: 길이가 0 이하"))
            continue
        if prev_end is not None and c["start"] < prev_end - 0.01:
            problems.append((c, f"{tag}: 앞 큐와 시간이 겹침 (겹침은 xfade 가 알아서 만든다 — 시각은 겹치지 않게 적을 것)"))
        prev_end = c["end"]
        f = c.get("file") or ""
        path = (base / f) if f else None
        if not f or not path.exists():
            problems.append((c, f"{tag}: 음원 파일이 없음 ({f or '비어 있음'})"))
            continue
        lic = (c.get("license") or "").strip()
        if not lic:
            problems.append((c, f"{tag}: 권리(license) 칸이 비어 있음 — 출처와 함께 적어야 씁니다"))
        elif not any(k.lower() in lic.lower() for k in OK_LIC):
            problems.append((c, f"{tag}: license '{lic}' 는 자유 이용으로 확인되지 않음"))
        if c["type"] == "aria" and not (c.get("source") or "").strip():
            problems.append((c, f"{tag}: 아리아는 source(출처 주소)가 필요함"))
        pr = probe(path)
        if not pr:
            problems.append((c, f"{tag}: 음원을 읽을 수 없음"))
            continue
        lossy = path.suffix.lower() in (".mp3", ".m4a", ".aac", ".ogg", ".opus")
        if pr["sr"] < MIN_SR or (lossy and pr["kbps"] and pr["kbps"] < MIN_KBPS):
            problems.append((c, f"{tag}: 음질 낮음 ({pr['sr']}Hz, {pr['kbps']}kbps) — 기준 {MIN_SR}Hz/{MIN_KBPS}kbps 이상"))
        avail = pr["dur"] - float(c.get("from", 0))
        if restore_mode(c) != "none":
            notes.append(f"{tag}: 오래된 녹음 → 잡음 정리 '{restore_mode(c)}' 자동 적용 (끄려면 restore: none, 먹먹하면 light)")
        if c["type"] == "aria" and avail < span - 0.5:
            notes.append(f"{tag}: 음원 {avail:.0f}초 < 장면 {span:.0f}초 → 음원이 끝나면 부드럽게 사라짐")
        if c["type"] == "mood" and avail < span - 0.5:
            notes.append(f"{tag}: 음원 {avail:.0f}초 < 장면 {span:.0f}초 → 반복됨(이음새). 더 긴 곡을 만들거나 이 곡을 다른 장면에도 쓰며 정리하세요")
    return problems, notes


def write_request(plan, problems, out):
    bad = {}
    for c, msg in problems:
        bad.setdefault(c["id"], (c, []))[1].append(msg)
    L = ["# BGM 음원 요청", "", "아래 곡은 자동으로 확정하지 못했습니다(저작권 없는 좋은 음원을 못 찾았거나, 음질·권리 확인이 안 됨).",
         "파일을 `bgm/` 폴더에 넣고 알려 주세요. 파일 이름은 아래 `파일` 칸대로, 또는 아무 이름이어도 됩니다.", ""]
    for cid, (c, msgs) in bad.items():
        who = f"{c.get('composer', '')} 「{c.get('title', '')}」".strip() if c["type"] == "aria" else f"분위기: {c.get('mood', '')}"
        L += [f"## {cid}  {who}", f"- 쓰이는 곳: 영상 {c['start']:.0f}~{c['end']:.0f}초 (장면 {', '.join(c.get('scenes', []))})",
              f"- 파일: `{c.get('file') or 'bgm/' + cid + '.mp3'}`"]
        L += [f"- 문제: {m}" for m in msgs]
        if c["type"] == "aria":
            L.append("- 찾을 곳(저작권 없는 연주): Wikimedia Commons, Musopen, Internet Archive 의 CC0/공개(PD)/CC-BY 음원. 곡은 공개돼 있어도 **연주(녹음)** 에 따로 권리가 있으니 연주 쪽 라이선스를 확인.")
        L.append("")
    pathlib.Path(out).write_text("\n".join(L), encoding="utf-8")


def cmd_check(a):
    plan = json.load(open(a.plan, encoding="utf-8"))
    base = pathlib.Path(a.dir) if a.dir else pathlib.Path(a.plan).resolve().parent
    problems, notes = check_plan(plan, base)
    for n in notes:
        print("ℹ️ ", n)
    if problems:
        for _, m in problems:
            print("❌", m)
        out = pathlib.Path(a.plan).resolve().parent / "bgm_request.md"
        write_request(plan, problems, out)
        print(f"→ 사용자에게 요청할 목록: {out}")
        return 1
    print(f"✅ 큐 {len(plan['cues'])}개 문제 없음")
    return 0


# ------------------------------------------------------------------ mix
def build_filter(plan, total, voice_delay):
    xf = float(plan.get("xfade", 3.0))
    n = len(plan["cues"])
    ducked = [i for i, c in enumerate(plan["cues"]) if c.get("duck", "strong") != "none"]
    fc = []
    if ducked:
        fmt = (f"[0:a]adelay={int(round(voice_delay * 1000))}|{int(round(voice_delay * 1000))},apad=whole_dur={total:.3f},"
               f"aformat=sample_rates={SR}:channel_layouts=stereo,")
        fc.append(fmt + (f"asplit={len(ducked)}" + "".join(f"[v{i}]" for i in ducked) if len(ducked) > 1 else f"anull[v{ducked[0]}]"))
    outs = []
    for i, c in enumerate(plan["cues"]):
        st = max(0.0, c["start"] - (xf / 2 if i > 0 else 0))
        en = min(total, c["end"] + (xf / 2 if i < n - 1 else 0))
        span = en - st
        fi = min(float(plan.get("intro_fade", 2.0)) if i == 0 and c["start"] < 0.5 else xf, span / 2)
        fo = min(float(plan.get("outro_fade", 3.0)) if i == n - 1 and en > total - 0.5 else xf, span / 2)
        # 단일 큐 끝/처음이 영상 끝/처음이 아니어도 앞뒤가 비어 있으면 같은 길이로 사라지고 나타난다
        lufs = LUFS.get(c["type"], LUFS["mood"])
        thr, ratio = DUCK.get(c.get("duck", "strong"), DUCK["strong"])
        f0 = float(c.get("from", 0))
        rm = restore_mode(c)
        rs = RESTORE[rm] + "," if rm in RESTORE else ""
        chain = (f"[{i + 1}:a]atrim=start={f0:.3f}:duration={span:.3f},asetpts=PTS-STARTPTS,{rs}"
                 f"aformat=sample_rates={SR}:channel_layouts=stereo,loudnorm=I={lufs}:TP=-2:LRA=11,aformat=sample_rates={SR}:channel_layouts=stereo,"
                 f"volume={float(c.get('gain_db', 0)):.1f}dB,afade=t=in:st=0:d={fi:.3f}:curve=qsin,afade=t=out:st={max(0.0, span - fo):.3f}:d={fo:.3f}:curve=qsin,"
                 f"adelay={int(round(st * 1000))}|{int(round(st * 1000))},apad=whole_dur={total:.3f}")
        if c.get("duck", "strong") == "none":
            fc.append(chain + f"[m{i}]")
        else:
            fc.append(chain + f"[r{i}]")
            fc.append(f"[r{i}][v{i}]sidechaincompress=threshold={thr}:ratio={ratio}:attack=120:release=900:makeup=1[m{i}]")
        outs.append(f"[m{i}]")
    fc.append("".join(outs) + f"amix=inputs={n}:normalize=0:duration=longest,alimiter=limit=0.9,atrim=0:{total:.3f}[out]")
    return ";".join(fc)


def cmd_mix(a):
    plan = json.load(open(a.plan, encoding="utf-8"))
    base = pathlib.Path(a.dir) if a.dir else pathlib.Path(a.plan).resolve().parent
    problems, _ = check_plan(plan, base)
    if problems and not a.force:
        for _, m in problems:
            print("❌", m)
        print("check 를 통과해야 믹스합니다 (--force 로 건너뛸 수 있지만 권하지 않음)")
        return 1
    total = a.total or plan.get("total")
    if not total:
        raise SystemExit("--total(영상 전체 길이 초)가 필요합니다")
    if not plan["cues"]:
        print("큐가 없어 믹스할 음악이 없습니다")
        return 0
    if a.voice:
        vin = ["-i", str(a.voice)]
    else:                                           # 음성 없는 영상(퍼펫 음악만): 무음을 기준으로 두고 낮춤은 끈다
        vin = ["-f", "lavfi", "-i", f"anullsrc=r={SR}:cl=stereo"]
        for c in plan["cues"]:
            c["duck"] = "none"
    cmd = ["ffmpeg", "-y", "-loglevel", "error"] + vin
    for c in plan["cues"]:
        cmd += ["-stream_loop", "-1" if c["type"] == "mood" else "0", "-i", str(base / c["file"])]
    cmd += ["-filter_complex", build_filter(plan, float(total), float(a.voice_delay)), "-map", "[out]", "-ar", str(SR), "-ac", "2", "-t", f"{float(total):.3f}", str(a.out)]
    r = sh(cmd)
    if r.returncode:
        print(r.stderr[-1500:])
        return 1
    print(f"저장 {a.out}  ({float(total):.1f}초, 큐 {len(plan['cues'])}개, 겹침 {plan.get('xfade', 3.0)}초)")
    return 0


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sp = ap.add_subparsers(dest="cmd", required=True)
    p = sp.add_parser("plan"); p.add_argument("script"); p.add_argument("timing"); p.add_argument("--out", default="bgm_plan.json")
    p.add_argument("--off", type=float, default=0.9); p.add_argument("--tail", type=float, default=1.1)
    p = sp.add_parser("check"); p.add_argument("plan"); p.add_argument("--dir")
    p = sp.add_parser("scenes"); p.add_argument("times"); p.add_argument("--out", default="bgm_plan.json")
    p = sp.add_parser("mix"); p.add_argument("plan"); p.add_argument("--voice"); p.add_argument("--voice-delay", type=float, default=0.9)
    p.add_argument("--total", type=float); p.add_argument("--out", default="bgm_mix.wav"); p.add_argument("--dir"); p.add_argument("--force", action="store_true")
    a = ap.parse_args(argv)
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8")
    return {"plan": cmd_plan, "scenes": cmd_scenes, "check": cmd_check, "mix": cmd_mix}[a.cmd](a)


if __name__ == "__main__":
    sys.exit(main())
