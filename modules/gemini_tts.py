"""기본 음성: 구글 AI 스튜디오 제미나이 TTS (무료 API 키). 브라우저 없이 REST 로 호출해 wav 로 저장."""
import base64
import json
import os
import urllib.error
import urllib.request
import wave

from modules import settings

MODEL = "gemini-2.5-flash-preview-tts"
URL = "https://generativelanguage.googleapis.com/v1beta/models/{m}:generateContent"


def get_key():
    return os.environ.get("GEMINI_API_KEY") or settings.get("gemini_api_key") or ""


def generate(text, out_wav, voice="Kore", style="", log=print):
    key = get_key()
    if not key:
        raise RuntimeError("제미나이 API 키가 없습니다. https://aistudio.google.com/apikey 에서 무료로 발급받은 키를 "
                           "api_key 인자로 한 번 넘겨 주세요 (이 PC 의 settings.json 에 저장됨).")
    prompt = f"{style}: {text}" if style else text
    body = {"contents": [{"parts": [{"text": prompt}]}],
            "generationConfig": {"responseModalities": ["AUDIO"],
                                 "speechConfig": {"voiceConfig": {"prebuiltVoiceConfig": {"voiceName": voice}}}}}
    req = urllib.request.Request(URL.format(m=MODEL), json.dumps(body).encode(),
                                 {"Content-Type": "application/json", "x-goog-api-key": key})
    log(f"제미나이 TTS 요청 ({voice}, {len(text)}자)")
    try:
        with urllib.request.urlopen(req, timeout=120) as r:
            data = json.load(r)
    except urllib.error.HTTPError as e:   # 무료 한도 초과(429) 등은 원문을 그대로 보여 줌
        raise RuntimeError(f"제미나이 TTS 오류 {e.code}: {e.read().decode(errors='replace')[:400]}")
    try:
        pcm = base64.b64decode(data["candidates"][0]["content"]["parts"][0]["inlineData"]["data"])
    except (KeyError, IndexError):
        raise RuntimeError(f"제미나이가 음성을 돌려주지 않았습니다: {json.dumps(data, ensure_ascii=False)[:400]}")
    with wave.open(str(out_wav), "wb") as w:      # 응답은 24kHz 16bit 모노 PCM
        w.setnchannels(1)
        w.setsampwidth(2)
        w.setframerate(24000)
        w.writeframes(pcm)
    return out_wav
