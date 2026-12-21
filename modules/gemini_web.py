"""제미나이 TTS 웹판: 구글 AI 스튜디오 '음성 생성'(aistudio.google.com/generate-speech)을 자동화용 크롬으로 조작.
API 키·무료 API 한도와 별개로, 로그인한 구글 계정의 웹 사용량으로 만든다 (2026-12 화면 확인: Gemini 3.8 Flash TTS).

확인한 화면 구조:
  · 대사 입력칸  textarea[aria-label='Speech block text']  (첫 화면은 'Create new dialog' 타일을 눌러야 나타남)
  · 목소리       버튼 'Speaker 1 - <이름>' → 오른쪽 패널 '검색(Search … voices)' → 결과 줄 클릭 (Charon·Puck·Kore 등 예전 이름도 검색됨)
  · 말투         버튼 'Style' → 메뉴 안 textarea[aria-label='Describe the voice style']
  · 실행         입력칸에서 Ctrl+Enter (아래 재생바 Run 버튼은 쿠키 배너에 가려질 수 있음)
  · 결과         재생바의 <audio> 가 data:audio/wav;base64 로 들고 있음 → 그대로 파일 저장 (다운로드 버튼 불필요)
대사 안에 <laugh> <gasp> 같은 표정 태그를 쓸 수 있음.
"""
import base64
import time

from modules import browser

URL = "https://aistudio.google.com/generate-speech"
HOSTS = ("aistudio.google.com",)
TEXT_BOX = "textarea[aria-label='Speech block text']"
STYLE_BOX = "textarea[aria-label='Describe the voice style']"
_AUDIO_JS = "() => { const a = document.querySelector('audio'); const s = a && (a.currentSrc || a.src); return s && s.startsWith('data:audio') ? s : null; }"
_ERR_JS = r"""() => { const t = [...document.querySelectorAll('snack-bar-container, simple-snack-bar, .mat-mdc-snack-bar-label, [role=alert], .error-message')]
  .map(e => (e.innerText || '').trim()).filter(Boolean).join(' | '); return t.slice(0, 300); }"""


def _wav_seconds(data):
    import io, wave
    try:
        with wave.open(io.BytesIO(data)) as w:
            return w.getnframes() / w.getframerate()
    except Exception:
        return 0


def _dismiss_cookie(page):
    for lab in ("나중에", "Not now", "Later"):         # 쿠키 배너: 동의하지 않는 쪽
        try:
            b = page.get_by_role("button", name=lab, exact=True).locator("visible=true")
            if b.count():
                b.first.click(timeout=2000)
                browser.pause(0.5, 1)
                return
        except Exception:
            pass


def ensure_login(page, log=print, wait=90):
    """구글 로그인 화면에 걸렸을 때: ① 저장된 계정이 있으면 자동 선택 ② 아니면 자동화용 크롬 창을 화면에 꺼내 두고
    사용자가 직접 로그인할 때까지 wait 초 기다림 (비밀번호·인증번호는 입력하지 않음). 로그인되면 창을 다시 숨김."""
    from modules import chrome, login
    if "accounts.google.com" not in page.url:
        return
    try:
        login._pick_google_account(page, log, timeout=15, site="aistudio")
        return
    except login.LoginNeeded:
        pass
    try:
        chrome.show(True)
    except Exception as e:
        log(f"  창 꺼내기 실패: {e}")
    log(f"AI 스튜디오 로그인이 필요합니다 → 크롬 창을 화면에 꺼냈습니다. 그 창에서 구글 로그인을 해 주세요 (최대 {wait}초 기다림)")
    t0 = time.time()
    while time.time() - t0 < wait:
        page.wait_for_timeout(2000)
        if "accounts.google.com" not in page.url:
            try:
                chrome.show(False)
            except Exception:
                pass
            return
    raise RuntimeError("AI 스튜디오에 로그인이 안 돼 있습니다. 화면에 꺼내 둔 크롬 창에서 구글 로그인을 마친 뒤 다시 해 주세요 "
                       "(비밀번호·인증번호는 직접 입력).")


def _open_editor(page):
    if page.locator(TEXT_BOX).locator("visible=true").count():
        return
    for lab in ("Create new dialog", "새 대화 만들기"):
        t = page.get_by_text(lab, exact=True).locator("visible=true")
        if t.count():
            t.first.click()
            break
    page.locator(TEXT_BOX).first.wait_for(state="visible", timeout=15000)


def _set_voice(page, voice, log):
    btn = page.get_by_role("button", name="Speaker 1").first
    if voice.lower() in (btn.inner_text() or "").lower():
        return
    btn.click()
    box = page.locator(".voice-search-input input, .voice-search-input textarea").first
    box.wait_for(state="visible", timeout=10000)
    box.fill(voice)
    browser.pause(1.2, 2)
    row = page.get_by_text(voice, exact=True).locator("visible=true")
    if not row.count():
        page.keyboard.press("Escape")
        raise RuntimeError(f"AI 스튜디오 목소리 목록에서 '{voice}' 를 못 찾았습니다 (Charon, Puck, Kore, Zephyr, Fenrir, Aoede … 중에서 골라 주세요)")
    row.last.click()                                   # 맨 위 '현재 목소리' 글자가 아니라 검색 결과 줄
    browser.pause(0.8, 1.5)
    page.keyboard.press("Escape")                      # 패널 닫기
    browser.pause(0.6, 1.2)
    if voice.lower() not in (page.get_by_role("button", name="Speaker 1").first.inner_text() or "").lower():
        raise RuntimeError(f"목소리가 '{voice}' 로 안 바뀌었습니다")
    log(f"  목소리 {voice} 선택")


def _set_style(page, style):
    page.get_by_role("button", name="Style", exact=True).first.click()
    box = page.locator(STYLE_BOX)
    box.first.wait_for(state="visible", timeout=8000)
    box.first.fill(style)
    browser.pause(0.5, 1)
    page.keyboard.press("Escape")                      # 메뉴 닫기 (입력한 글은 칩에 남음)
    browser.pause(0.5, 1)


def generate(text, out_wav, voice="Charon", style="", log=print, timeout=150):
    with browser.attach(URL, HOSTS) as page:
        page.goto(URL, wait_until="domcontentloaded")
        browser.pause(2, 3)
        ensure_login(page, log)
        browser.pause(1, 2)
        _dismiss_cookie(page)
        _open_editor(page)
        _set_voice(page, voice, log)
        if style.strip():
            _set_style(page, style.strip())
        box = page.locator(TEXT_BOX).first
        box.click()
        box.fill(text)
        browser.pause(0.6, 1.2)
        before = page.evaluate(_AUDIO_JS)
        log(f"AI 스튜디오 웹 TTS 요청 ({voice}, {len(text)}자)")
        box.press("Control+Enter")
        t0, last = time.time(), None
        while time.time() - t0 < timeout:
            time.sleep(2)
            src = page.evaluate(_AUDIO_JS)
            if src and src != before and src == last:      # 두 번 연속 같은 값 = 다 만들어짐
                data = base64.b64decode(src.split(",", 1)[1])
                if _wav_seconds(data) > 0.3:               # 시작 직후의 빈 파일은 건너뜀
                    out_wav.write_bytes(data)
                    return out_wav
            last = src
            err = page.evaluate(_ERR_JS)
            if err and any(k in err.lower() for k in ("error", "quota", "limit", "exceed", "fail", "오류", "한도", "실패")):
                raise RuntimeError("AI 스튜디오가 오류를 표시했습니다: " + err)
        raise TimeoutError(f"{timeout}초 안에 음성이 안 나왔습니다")
