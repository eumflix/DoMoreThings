"""기본 음성 모델: 구글 AI 스튜디오의 제미나이 TTS (무료 키로 사용). 타입캐스트를 안 쓰기로 했을 때의 대안.

방식: 공식 REST API 를 직접 호출 (브라우저·크레딧 없음, 추가 설치 없음).
  - 문장마다 한 번씩 요청 → 문장 사이에 짧은 쉼을 넣어 이어 붙임 → 문장 경계가 정확해서 SRT 도 정확하게 만듦.
  - 응답은 24kHz 16bit 모노 PCM → ffmpeg 로 mp3 변환.
  - 무료 키는 분당 요청 수 제한이 있어서 429 가 오면 안내된 시간만큼 기다렸다가 다시 시도.
API 키: 환경변수 GEMINI_API_KEY 또는 settings.json 의 gemini_api_key (https://aistudio.google.com/apikey 에서 무료 발급).
"""
import base64
import json
import os
import re
import shutil
import subprocess
import time
import urllib.error
import urllib.request

from modules import settings, srt

MODEL = "gemini-3.8-flash-tts"          # AI 스튜디오 Audio → Text to speech 화면에 표시된 모델 id
FALLBACK_MODEL = "gemini-2.5-flash-preview-tts"   # 위 모델이 404 일 때
ENDPOINT = "https://generativelanguage.googleapis.com/v1beta/models/{model}:generateContent"
DEFAULT_VOICE = "Kore"          # 차분한 또렷한 톤. 한국어도 자연스럽게 읽음
VOICES = ["Kore", "Puck", "Charon", "Zephyr", "Fenrir", "Leda", "Aoede", "Orus", "Callirrhoe", "Sulafat"]
RATE = 24000
GAP = 0.35                      # 문장 사이 쉼(초)
MAX_TRIES = 5
_use_fallback = [False]


def api_key():
    return (os.environ.get("GEMINI_API_KEY") or settings.get("gemini_api_key") or "").strip()


def has_key():
    return bool(api_key())


def _call(text, voice, key, style, model=None):
    prompt = f"{style}: {text}" if style else text
    body = {"contents": [{"parts": [{"text": prompt}]}],
            "generationConfig": {"responseModalities": ["AUDIO"],
                                 "speechConfig": {"voiceConfig": {"prebuiltVoiceConfig": {"voiceName": voice}}}}}
    req = urllib.request.Request(ENDPOINT.format(model=model or MODEL), data=json.dumps(body).encode("utf-8"),
                                 headers={"Content-Type": "application/json", "x-goog-api-key": key})
    with urllib.request.urlopen(req, timeout=120) as r:
        data = json.loads(r.read().decode("utf-8"))
    try:
        part = data["candidates"][0]["content"]["parts"][0]["inlineData"]
        return base64.b64decode(part["data"])
    except (KeyError, IndexError, TypeError):
        raise RuntimeError(f"제미나이가 음성을 돌려주지 않았습니다: {json.dumps(data, ensure_ascii=False)[:300]}")


def _synth(text, voice, key, style, log):
    """한 문장 → PCM 바이트. 429(분당 한도)·일시 오류는 기다렸다가 다시."""
    for n in range(1, MAX_TRIES + 1):
        try:
            return _call(text, voice, key, style, FALLBACK_MODEL if _use_fallback[0] else None)
        except urllib.error.HTTPError as e:
            msg = e.read().decode("utf-8", "replace")
            if e.code == 404 and not _use_fallback[0]:
                _use_fallback[0] = True
                log("  제미나이 3.8 TTS 를 못 찾아 2.5 TTS 로 바꿔 다시 시도")
                continue
            if e.code in (401, 403) or "API_KEY_INVALID" in msg:
                raise RuntimeError("제미나이 API 키가 맞지 않습니다. https://aistudio.google.com/apikey 에서 키를 확인해 "
                                   "set_gemini_key 로 다시 저장해 주세요.")
            if e.code in (429, 500, 503) and n < MAX_TRIES:
                m = re.search(r"retry in ([\d.]+)s", msg) or re.search(r'"retryDelay":\s*"(\d+)', msg)
                wait = min(float(m.group(1)) + 1 if m else 8 * n, 70)
                log(f"  제미나이 요청이 몰려서 {wait:.0f}초 기다렸다가 다시 시도 ({n}/{MAX_TRIES - 1})")
                time.sleep(wait)
                continue
            if e.code == 429:
                raise RuntimeError("제미나이 무료 한도(분당·하루)에 걸렸습니다. 잠시 뒤에 다시 하거나, 타입캐스트로 만들어 주세요.")
            raise RuntimeError(f"제미나이 오류 {e.code}: {msg[:300]}")
    raise RuntimeError("제미나이 요청이 계속 실패했습니다.")


def _wav_to_mp3(pcm, out_mp3):
    r = subprocess.run(["ffmpeg", "-y", "-v", "error", "-f", "s16le", "-ar", str(RATE), "-ac", "1", "-i", "-",
                        "-c:a", "libmp3lame", "-q:a", "3", str(out_mp3)], input=pcm, capture_output=True)
    if r.returncode:
        raise RuntimeError("mp3 변환 실패: " + r.stderr.decode("utf-8", "replace")[:300])


def generate(lines, out_mp3, out_srt, log=print, voice=None, style=None):
    """lines → mp3 (+ 정확한 SRT). 크레딧 0."""
    key = api_key()
    if not key:
        raise RuntimeError("제미나이 API 키가 없습니다. https://aistudio.google.com/apikey 에서 무료로 만든 뒤 set_gemini_key 로 저장해 주세요.")
    if not shutil.which("ffmpeg"):
        raise RuntimeError("ffmpeg 를 찾지 못했습니다 (INSTALL.bat 을 다시 실행해 주세요)")
    voice = voice or settings.get("gemini_voice") or DEFAULT_VOICE
    gap = b"\x00\x00" * int(RATE * GAP)
    pcm, items, t = b"", [], 0.0
    for i, line in enumerate(lines, 1):
        log(f"  제미나이 TTS {i}/{len(lines)} (목소리 {voice})")
        chunk = _synth(line, voice, key, style, log)
        d = len(chunk) / 2 / RATE
        items.append({"start": t, "end": t + d, "text": line})
        pcm += chunk + gap
        t += d + GAP
    _wav_to_mp3(pcm, out_mp3)
    if out_srt:
        srt.write(out_srt, items)
    log(f"  저장: {out_mp3.name}")
    return out_mp3, out_srt
