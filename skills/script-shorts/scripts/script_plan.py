#!/usr/bin/env python3
"""대본(script.json) 점검·폼 출력·대사 목록 내보내기. 표준 라이브러리만 씀.

  python script_plan.py check script.json [--sps 5.0]   구조·시간 배분 점검 (오류가 있으면 종료코드 1)
  python script_plan.py md    script.json               사용자에게 보여 줄 '대본 폼'(마크다운) 출력
  python script_plan.py flat  script.json               모든 대사를 순서대로 JSON 으로 (음성 만들기·shorts_split 이 같은 순서를 씀)

시간은 한글 음절 수로 어림한 값이다(기본 초당 5음절 + 줄 사이 0.45초). 실제 음성을 만든 뒤에는
shorts_split.py 가 timing.json 의 진짜 길이로 다시 계산하니, 여기 숫자는 '배분용 어림'으로만 쓴다.
"""
import argparse
import json
import re
import sys

SPS = 5.0            # 초당 한글 음절 (제미나이 TTS 구어체 기준 어림)
LINE_PAUSE = 0.45    # 줄 사이 숨
OFF, TAIL = 0.9, 1.1 # 영상 앞·뒤 여유 (opera-style 과 같은 값)
SHORT_MIN, SHORT_MAX = 40.0, 59.0
HOOK_MAX = 4.0       # 쇼츠 첫 줄이 이 초를 넘기면 '훅'이 늦다
BEATS = ("hook", "setup", "rise", "turn", "climax", "resolve", "cliff")
PARTS = ("prologue", "play", "epilogue")            # 막이 열리기 전 / 본극 / 막이 닫힌 뒤
PART_KO = {"prologue": "막 열리기 전 (프롤로그)", "play": "본극", "epilogue": "막 닫힌 뒤 (에필로그)"}
# 오페라 틀(frame=opera): 프롤로그·에필로그가 다뤄야 할 것 (scene.topic 에 적는다)
PRO_TOPICS = {"work": "작품 소개", "composer": "작곡가 소개", "background": "시대·배경(알아두면 좋은 것)", "listen": "관전 포인트·들을 거리"}
EPI_TOPICS = {"plot_recap": "내용 마무리", "bio": "작곡가의 일생", "link": "극과 작곡가를 잇는 마무리"}
FRAME_SEC = (20.0, 80.0)                            # 프롤로그·에필로그 각각의 권장 길이(초)


def syllables(text):
    t = re.sub(r"\[쉼\s*[\d.]+\]|<[^>]+>|\([^)]*\)", "", text)
    return len(re.findall(r"[가-힣]", t)) + 0.5 * len(re.findall(r"[A-Za-z0-9]", t))


def line_sec(text, sps=SPS):
    s = syllables(text) / sps + LINE_PAUSE
    s += 0.5 * len(re.findall(r"\.\.\.|…", text))
    for m in re.finditer(r"\[쉼\s*([\d.]+)\]", text):
        s += float(m.group(1))
    return round(s, 2)


def load(path):
    with open(path, encoding="utf-8") as f:
        return json.load(f)


def flat_lines(sc):
    """모든 대사를 순서대로: [{idx, scene, short, who, text, dir, est}]"""
    out = []
    for s in sc["scenes"]:
        for ln in s["lines"]:
            out.append({"idx": len(out), "scene": s["id"], "short": s["short"], "who": ln["who"],
                        "text": ln["text"], "dir": ln.get("dir", ""), "est": line_sec(ln["text"])})
    return out


def analyze(sc, sps=SPS):
    err, warn = [], []
    chars = {c["id"] for c in sc.get("characters", [])}
    shorts = {s["id"]: s for s in sc.get("shorts", [])}
    if not shorts:
        err.append("shorts 가 비어 있습니다 (쇼츠 구성표 필요)")
    if not sc.get("scenes"):
        err.append("scenes 가 비어 있습니다")
        return err, warn, {}, {}
    prev = 0
    prev_part = 0
    per_short, per_scene = {}, {}
    part_sec = {"prologue": 0.0, "play": 0.0, "epilogue": 0.0}
    topics = {"prologue": set(), "epilogue": set()}
    for s in sc["scenes"]:
        sid = s["id"]
        if s["short"] not in shorts:
            err.append(f"장면 {sid}: short={s['short']} 가 shorts 에 없습니다")
        part = s.get("part", "play")
        if part not in PARTS:
            err.append(f"장면 {sid}: part '{part}' 는 {'/'.join(PARTS)} 중 하나여야 합니다")
            part = "play"
        if PARTS.index(part) < prev_part:
            err.append(f"장면 {sid}: {PART_KO[part]} 장면이 순서에 맞지 않습니다 (프롤로그 → 본극 → 에필로그)")
        prev_part = max(prev_part, PARTS.index(part))
        if part in topics:
            for tp in ([s["topic"]] if isinstance(s.get("topic"), str) else s.get("topic", [])):
                if tp not in {**PRO_TOPICS, **EPI_TOPICS}:
                    warn.append(f"장면 {sid}: topic '{tp}' 는 {'/'.join({**PRO_TOPICS, **EPI_TOPICS})} 중 하나여야 합니다")
                topics[part].add(tp)
        if s["short"] < prev:
            err.append(f"장면 {sid}: 쇼츠 번호가 거꾸로 갑니다 (장면은 쇼츠 순서대로 이어져야 함)")
        prev = max(prev, s["short"])
        if not s.get("lines"):
            err.append(f"장면 {sid}: 대사가 없습니다")
        if s.get("beat") and s["beat"] not in BEATS:
            warn.append(f"장면 {sid}: beat '{s['beat']}' 는 {'/'.join(BEATS)} 중 하나여야 합니다")
        mu = s.get("music")
        if mu is not None:
            if not isinstance(mu, dict) or mu.get("type") not in ("aria", "mood", "none"):
                err.append(f"장면 {sid}: music 은 {{\"type\": \"aria\"|\"mood\"|\"none\", ...}} 형태여야 합니다")
            elif mu["type"] == "aria" and not (mu.get("title") and mu.get("composer")):
                err.append(f"장면 {sid}: music.type=aria 는 composer 와 title 이 필요합니다")
            elif mu["type"] == "mood" and not mu.get("mood"):
                err.append(f"장면 {sid}: music.type=mood 는 mood(분위기 한 줄)가 필요합니다")
        who = set()
        tot = 0.0
        for ln in s["lines"]:
            if ln["who"] not in chars:
                err.append(f"장면 {sid}: 등장인물표에 없는 화자 '{ln['who']}'")
            if not ln["text"].strip():
                err.append(f"장면 {sid}: 빈 대사")
            who.add(ln["who"])
            tot += line_sec(ln["text"], sps)
            if len(re.sub(r"\s|\[쉼[^\]]*\]|<[^>]+>|\([^)]*\)", "", ln["text"])) <= 2:
                warn.append(f"장면 {sid}: 한두 글자 대사 '{ln['text']}' — 앞뒤 대사에 붙이세요 (짧은 단독 줄은 외국어처럼 들림)")
        if len(who) > 3:
            warn.append(f"장면 {sid}: 한 장면에 화자가 {len(who)}명 — 음성이 뒤섞이기 쉽습니다 (장면당 3명 이하 권장)")
        per_scene[sid] = round(tot, 1)
        part_sec[part] += tot
        per_short[s["short"]] = per_short.get(s["short"], 0.0) + tot
    lo, hi = sc.get("target", {}).get("short_sec", [SHORT_MIN, SHORT_MAX])
    for i, sh in shorts.items():
        sc_i = [s for s in sc["scenes"] if s["short"] == i]
        if not sc_i:
            err.append(f"쇼츠 {i}: 장면이 하나도 없습니다")
            continue
        est = per_short[i] + OFF + TAIL
        per_short[i] = round(est, 1)
        if est > hi:
            err.append(f"쇼츠 {i}: 약 {est:.0f}초 — {hi:.0f}초를 넘습니다. 대사를 줄이거나 장면을 다음 쇼츠로 넘기세요")
        elif est < lo:
            warn.append(f"쇼츠 {i}: 약 {est:.0f}초 — {lo:.0f}초보다 짧습니다. 합치거나 내용을 보태세요")
        first = sc_i[0]["lines"][0]
        if line_sec(first["text"], sps) > HOOK_MAX:
            warn.append(f"쇼츠 {i}: 첫 줄이 약 {line_sec(first['text'], sps):.1f}초 — 훅은 {HOOK_MAX:.0f}초 안에 끝나야 합니다")
        if sc_i[0].get("beat") != "hook":
            warn.append(f"쇼츠 {i}: 첫 장면 beat 가 hook 이 아닙니다 (첫 3초에 질문·충격·핵심 장면)")
        last_beat = sc_i[-1].get("beat")
        if last_beat not in ("cliff", "resolve"):
            warn.append(f"쇼츠 {i}: 마지막 장면 beat 가 cliff/resolve 가 아닙니다 (쇼츠는 끝맺음이나 다음 편 궁금증으로 닫기)")
        if i != max(shorts) and not sh.get("end_card"):
            warn.append(f"쇼츠 {i}: end_card(다음 편 예고 문구)가 없습니다 — 마지막 편이 아니면 적으세요")
        if not sh.get("title"):
            warn.append(f"쇼츠 {i}: title 이 없습니다")
    if sc.get("frame") == "opera":
        for part, need, labels in (("prologue", ("work", ("background", "listen")), PRO_TOPICS),
                                   ("epilogue", ("link", ("plot_recap", "bio")), EPI_TOPICS)):
            if part_sec[part] == 0:
                err.append(f"오페라 틀: {PART_KO[part]} 장면이 없습니다 (part: {part})")
                continue
            must, any_of = need
            if must not in topics[part]:
                err.append(f"오페라 틀: {PART_KO[part]} 에 '{labels[must]}'({must}) 가 빠졌습니다")
            if not topics[part] & set(any_of):
                warn.append(f"오페라 틀: {PART_KO[part]} 에 {' 또는 '.join(labels[x] for x in any_of)} 도 넣으세요")
            if not FRAME_SEC[0] <= part_sec[part] <= FRAME_SEC[1]:
                warn.append(f"{PART_KO[part]} 약 {part_sec[part]:.0f}초 — 권장 {FRAME_SEC[0]:.0f}~{FRAME_SEC[1]:.0f}초")
    total = round(sum(v for v in per_short.values()), 1)
    tgt = sc.get("target", {}).get("long_sec")
    if tgt and abs(total - tgt) > 0.15 * tgt:
        warn.append(f"롱폼 약 {total:.0f}초 — 목표 {tgt}초와 15% 넘게 다릅니다")
    return err, warn, per_short, per_scene


def cmd_check(sc, sps):
    err, warn, per_short, per_scene = analyze(sc, sps)
    print(f"# {sc.get('title', '(제목 없음)')} — 시간 배분 점검 (어림, 초당 {sps:g}음절)")
    if per_short:
        print("\n| 쇼츠 | 제목 | 장면 | 예상 초 |\n|---|---|---|---|")
        for i in sorted(per_short):
            ids = ",".join(s["id"] for s in sc["scenes"] if s["short"] == i)
            ttl = next((s.get("title", "") for s in sc["shorts"] if s["id"] == i), "")
            print(f"| {i} | {ttl} | {ids} | {per_short[i]:.0f} |")
        print(f"\n롱폼 합계 약 {sum(per_short.values()):.0f}초 (쇼츠 {len(per_short)}편)")
    for w in warn:
        print("⚠️ ", w)
    for e in err:
        print("❌", e)
    if not err and not warn:
        print("✅ 문제 없음")
    return 1 if err else 0


def cmd_md(sc):
    sps = SPS
    err, warn, per_short, per_scene = analyze(sc, sps)
    ch = {c["id"]: c for c in sc.get("characters", [])}
    o = [f"# {sc.get('title', '')}", ""]
    if sc.get("logline"):
        o += [f"> {sc['logline']}", ""]
    o.append(f"- 그림체: {sc.get('style', '미정')} · 롱폼 약 {sum(per_short.values()):.0f}초 · 쇼츠 {len(sc.get('shorts', []))}편")
    o += ["", "## 등장인물", "", "| 기호 | 이름 | 역할·성격 | 목소리 | 체형·눈썹 |", "|---|---|---|---|---|"]
    for c in sc.get("characters", []):
        o.append(f"| {c['id']} | {c['name']} | {c.get('role', '')} | {c.get('voice', '')} | {c.get('body', '')} {c.get('brows', '')} |")
    for sh in sc.get("shorts", []):
        i = sh["id"]
        o += ["", f"## 쇼츠 {i}. {sh.get('title', '')}  (약 {per_short.get(i, 0):.0f}초)", ""]
        if sh.get("hook"):
            o.append(f"- 훅: {sh['hook']}")
        if sh.get("end_card"):
            o.append(f"- 끝 카드: {sh['end_card']}")
        for s in [s for s in sc["scenes"] if s["short"] == i]:
            part = s.get("part", "play")
            tag = f" · [{PART_KO[part]}]" if part != "play" else ""
            o += ["", f"### {s['id']} · {s.get('place', '')} · {s.get('beat', '')} · 약 {per_scene.get(s['id'], 0):.0f}초{tag}",
                  f"감정선: {s.get('emotion', '')}"]
            if s.get("topic"):
                tp = [s["topic"]] if isinstance(s["topic"], str) else s["topic"]
                o.append("다루는 것: " + ", ".join({**PRO_TOPICS, **EPI_TOPICS}.get(x, x) for x in tp))
            if s.get("card"):
                o.append(f"화면 카드: {s['card']}")
            mu = s.get("music")
            if isinstance(mu, dict) and mu.get("type") in ("aria", "mood"):
                o.append("음악: " + (f"아리아 — {mu.get('composer', '')} 「{mu.get('title', '')}」" if mu["type"] == "aria" else f"분위기 — {mu.get('mood', '')}"))
            o.append("")
            for ln in s["lines"]:
                d = f" {ln['dir']}" if ln.get("dir") else ""
                o.append(f"- **{ch.get(ln['who'], {}).get('name', ln['who'])}**{d}: {ln['text']}")
    if warn or err:
        o += ["", "## 점검 결과"] + [f"- ⚠️ {w}" for w in warn] + [f"- ❌ {e}" for e in err]
    print("\n".join(o))
    return 0


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("cmd", choices=["check", "md", "flat"])
    ap.add_argument("script")
    ap.add_argument("--sps", type=float, default=SPS)
    a = ap.parse_args(argv)
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8")
    sc = load(a.script)
    if a.cmd == "check":
        return cmd_check(sc, a.sps)
    if a.cmd == "md":
        return cmd_md(sc)
    print(json.dumps(flat_lines(sc), ensure_ascii=False, indent=1))
    return 0


if __name__ == "__main__":
    sys.exit(main())
