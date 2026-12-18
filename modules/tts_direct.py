"""제미나이 TTS 연기 디렉팅: 여러 사람이 주고받는 대본을 줄 단위로 나눠 만들고, 사이 호흡(무음)을 조절해 이어 붙인다.
노트북LM 같은 자연스러움 = ① 구어체 대본 ② 화자별 연기 지시 ③ 말 사이 호흡. 이 모듈은 ②③ 을 맡는다 (①은 Claude 가 대본을 쓸 때).

대본 형식 (한 줄 = 한 번 말하기):
    민지: (놀라서) 어, 진짜요? 그게 가능해요?
    준호: 음... 그러니까, 처음엔 저도 안 믿었거든요.
    민지: 아하~
  · 앞의 '(…)' 는 그 줄에만 붙는 연기 지시 (영어 태그 <laugh> 같은 건 대사 안에 그대로 둠)
  · 이름 없는 줄은 앞 사람 말의 이어짐
  · 줄 끝 호흡: '...' 길게, '?' 보통, '.' 보통, '~' 나 '—' 는 바로 이어받음(짧게), 맨 끝에 [쉼 0.8] 처럼 쓰면 초 단위 직접 지정
"""
import json
import re
import wave

PAUSE_DEFAULT = 0.4
_LINE = re.compile(r"^\s*([^:：()\[\]\n]{1,20})\s*[:：]\s*(.*)$")
_DIR = re.compile(r"^\s*[(（]([^)）]{1,60})[)）]\s*")
_PAUSE_TAG = re.compile(r"\s*\[(?:쉼|pause)\s*([0-9.]+)\s*\]\s*$", re.I)


def parse_speakers(speakers):
    """speakers: JSON 글자 또는 dict. {"민지": {"voice": "Kore", "style": "호기심 많고 리액션이 풍부하게"}, ...}"""
    if isinstance(speakers, str):
        speakers = json.loads(speakers) if speakers.strip() else {}
    out = {}
    for name, v in speakers.items():
        if isinstance(v, str):
            v = {"voice": v}
        out[name.strip()] = {"voice": v.get("voice") or "Charon", "style": (v.get("style") or "").strip()}
    if not out:
        raise ValueError("speakers 가 비었습니다. 예: {\"민지\": {\"voice\": \"Kore\", \"style\": \"호기심 많고 리액션 풍부\"}, \"준호\": {\"voice\": \"Charon\", \"style\": \"차분하게 설명\"}}")
    return out


def pause_after(text):
    """말이 끝난 뒤 무음 길이(초)."""
    m = _PAUSE_TAG.search(text)
    if m:
        return float(m.group(1)), text[:m.start()].rstrip()
    t = text.rstrip()
    if t.endswith(("...", "…")):
        return 0.8, t
    if t.endswith(("~", "—", "-")):
        return 0.1, t
    if t.endswith(("?", "？")):
        return 0.45, t
    return PAUSE_DEFAULT, t


def parse_script(script, speakers):
    """→ [{speaker, text, direction, pause}]"""
    turns = []
    for raw in script.splitlines():
        if not raw.strip():
            continue
        m = _LINE.match(raw)
        if m and m.group(1).strip() in speakers:
            turns.append({"speaker": m.group(1).strip(), "text": m.group(2).strip(), "direction": ""})
        elif turns:                                   # 이름 없는 줄 = 앞 사람 말의 이어짐
            turns[-1]["text"] += " " + raw.strip()
        else:
            raise ValueError(f"대본 첫 줄이 '이름: 대사' 형식이 아니거나 speakers 에 없는 이름입니다: {raw[:40]}")
    for t in turns:
        d = _DIR.match(t["text"])
        if d:
            t["direction"] = d.group(1).strip()
            t["text"] = t["text"][d.end():]
        t["pause"], t["text"] = pause_after(t["text"])
        if not t["text"]:
            raise ValueError(f"{t['speaker']} 의 빈 대사가 있습니다")
    if not turns:
        raise ValueError("대본에서 말할 줄을 못 찾았습니다")
    return turns


def build_style(scene, persona, direction):
    """그 줄에 줄 연기 지시 = 장면 + 화자 성격 + 이 줄만의 지시."""
    parts = [p.strip().rstrip(".。") for p in (scene, persona, direction) if p and p.strip()]
    return ". ".join(parts) + ("." if parts else "")


def stitch(wavs, pauses, out_wav):
    """24kHz 16bit 모노 wav 들을 사이 무음(초)을 넣어 하나로. 마지막 줄 뒤에는 무음을 붙이지 않음."""
    with wave.open(str(out_wav), "wb") as o:
        for i, f in enumerate(wavs):
            with wave.open(str(f)) as r:
                if i == 0:
                    o.setparams(r.getparams())
                    fmt = (r.getnchannels(), r.getsampwidth(), r.getframerate())
                elif (r.getnchannels(), r.getsampwidth(), r.getframerate()) != fmt:
                    raise RuntimeError(f"{f} 의 음성 형식이 앞 파일과 다릅니다")
                o.writeframes(r.readframes(r.getnframes()))
            if i < len(wavs) - 1:
                n = int(fmt[2] * pauses[i]) * fmt[0] * fmt[1]
                o.writeframes(b"\x00" * n)
    return out_wav
