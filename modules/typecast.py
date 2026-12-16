"""타입캐스트 조작 (기존 쇼츠 툴 voice.py 에서 실제 화면으로 검증된 동작을 그대로 가져옴).

방식: 목소리를 정해 둔 프로젝트 하나를 계속 재사용
  1) 작업 프로젝트가 없으면: 대시보드 → Create new → New Project 로 자동 생성 (기본 목소리 Jinwoo)
     주소를 settings.json 에 기억 → 다음부터 그 프로젝트를 엶
     (필재로 쓸 때는 그 프로젝트의 목소리를 한 번 필재로 바꿔 두면 됨)
  2) 매번: 기존 글 지우기 → 대본 붙여넣기(문장마다 줄바꿈) → MP3 + SRT 다운로드
"""
import re

import config
from modules import browser, settings
from modules.selectors import TYPECAST as S

LAST_COST = None          # 마지막 다운로드 때 결제 창에 표시된 크레딧


def _en(url):
    """타입캐스트 주소를 영어 화면(/en/)으로. 코드가 찾는 글자(Create new · Download · Credit deduction …)가 전부 영어 기준인데,
    크롬이 한국어(/ko/)로 열면 '새로 만들기'·'다운로드' 로 보여서 전부 어긋남 (2026-12 실제 화면 확인: /en/ 주소는 그대로 열림)."""
    return re.sub(r"(typecast\.ai)/[a-z]{2}(?:-[A-Za-z]+)?/", r"\1/en/", url, count=1)


def _force_english(page, log):
    u = page.url
    if "typecast.ai" in u and _en(u) != u:
        log("  타입캐스트 화면 언어를 영어로 바꿈 (코드가 영어 글자를 찾음)")
        page.goto(_en(u), wait_until="domcontentloaded")
        browser.pause(3, 5)


def _click_text(page, labels, timeout=8000):
    """실제 마우스 클릭으로 글자 버튼 누르기. (타입캐스트는 JS el.click() 으로는 메뉴가 안 열림 — 실제 화면에서 확인)"""
    import time
    t0 = time.time()
    while True:
        for lab in labels:
            loc = page.get_by_text(lab, exact=True).locator("visible=true").first
            try:
                if loc.count():
                    loc.click(timeout=3000)
                    browser.pause()
                    return
            except Exception:
                pass
        if time.time() - t0 > timeout / 1000:
            raise browser.SelectorNotFound(f"화면에서 못 찾음: {labels}  → modules/selectors.py 를 고쳐 주세요")
        time.sleep(0.5)


def _dismiss_popups(page, log):
    for labels in (S["cookie_labels"], S["tooltip_close"]):
        try:
            _click_text(page, labels, timeout=2500)
        except browser.SelectorNotFound:
            pass


def _create_project(page, log):
    """대시보드 → Create new → New Project → 에디터. 새 주소를 작업 프로젝트로 기억."""
    log("  타입캐스트 대시보드 → Create new → New Project")
    if "/dashboard" not in page.url:
        page.goto(config.TYPECAST_URL, wait_until="domcontentloaded")
        browser.pause(3, 5)
    _dismiss_popups(page, log)
    page.get_by_role("button", name="Create new").first.click()
    browser.pause(1, 2)
    _click_text(page, S["new_project_labels"])
    browser.pause(1.5, 2.5)
    if page.get_by_text("up to 3 projects").count():       # 무료 플랜: 프로젝트 3개까지 (실제 화면 확인)
        try:
            page.get_by_role("button", name="Confirm").click()
        except Exception:
            pass
        # 한도에 걸리면 이미 있는 'Untitled' 프로젝트를 재사용 (대본은 어차피 새로 덮어씀)
        log("  프로젝트가 3개라 새로 못 만듭니다 → 기존 'Untitled' 프로젝트를 재사용합니다")
        browser.pause(1, 2)
        try:
            page.get_by_text("Untitled", exact=True).first.click()
        except Exception:
            raise RuntimeError("타입캐스트 무료 플랜은 프로젝트를 3개까지만 만들 수 있고, 재사용할 'Untitled' 프로젝트도 "
                               "못 찾았습니다. 타입캐스트 대시보드에서 프로젝트 하나를 열어 두고 다시 실행해 주세요 "
                               "(열린 프로젝트는 자동으로 작업 프로젝트로 기억합니다).")
    page.wait_for_url("**/editor/**", timeout=30000)
    browser.pause(4, 6)
    url = page.url.split("?")[0]
    settings.set("typecast_project_url", url)
    log("  새 작업 프로젝트를 만들고 기억했습니다")


def _open_project(page, log):
    url = page.url
    if "/editor/" in url and "character-casting" not in url:
        if settings.get("typecast_project_url") != url.split("?")[0]:
            settings.set("typecast_project_url", url.split("?")[0])
            log("  지금 열린 타입캐스트 프로젝트를 '작업 프로젝트'로 기억했습니다")
        return
    saved = settings.get("typecast_project_url")
    if not saved:
        _create_project(page, log)
        return
    log("  작업 프로젝트 열기")
    page.goto(_en(saved), wait_until="domcontentloaded")
    browser.pause(4, 6)


def _wanted_voices(voice):
    """쓸 목소리 이름 후보: 인자 > settings.json 의 typecast_voice > config.VOICE_NAMES"""
    v = voice or settings.get("typecast_voice")
    return [v] if v else list(config.VOICE_NAMES)


def _current_voice(page):
    """스크립트 머리말의 목소리 이름 (예: 'Jinwoo')"""
    loc = page.locator(S["voice_name"]).locator("visible=true").first
    return loc.inner_text().strip() if loc.count() else ""


def _set_voice(page, name, log):
    """목소리 바꾸기 (확인된 경로): 이름 ▾ → ⋮ → Change → Character Casting 검색 → 카드 → Change.
    바꿔도 대본은 유지되고 크레딧은 들지 않음. 영어 화면의 영문 이름(예: Jinhyuk)으로 검색해야 함."""
    log(f"  목소리 변경 → {name}")
    cur = _current_voice(page)
    if cur and cur.lower() == name.lower():
        return
    if not page.locator(S["voice_more"]).locator("visible=true").count():   # 이미 열려 있으면 다시 누르지 않음
        page.locator(S["voice_dropdown"]).locator("visible=true").first.click()
        browser.pause(1, 2)
    page.locator(S["voice_more"]).locator("visible=true").first.click()   # ⋮ (첫 캐릭터 행)
    browser.pause(1, 2)
    _click_text(page, ["Change"])
    page.wait_for_url("**/character-casting**", timeout=15000)
    box = browser.find(page, ["input[placeholder^='Describe your desired']", "input.search"])
    box.click()
    box.fill(name)
    page.keyboard.press("Enter")
    browser.pause(2, 4)
    import re
    card = page.locator(".card-name", has_text=re.compile(rf"^\s*{re.escape(name)}\s*$", re.I)).first
    if not card.count():
        raise RuntimeError(f"타입캐스트에서 목소리 '{name}' 을(를) 못 찾았습니다. 영문 표기(예: Jinhyuk)를 알려 주세요.")
    card.click()
    browser.pause(1, 2)
    page.get_by_role("button", name="Change").click()
    page.wait_for_url(lambda u: "character-casting" not in u, timeout=15000)
    browser.pause(2, 4)


def _check_voice(page, names):
    body = page.inner_text("body")
    if not any(n.lower() in body.lower() for n in names):
        raise RuntimeError(
            f"에디터에 목소리 이름({', '.join(names)})이 안 보입니다. 크레딧 보호를 위해 멈췄습니다.\n"
            "프로젝트의 목소리가 맞는지 확인해 주세요. 영어 화면에서 이름이 다르게 보이면 그 이름을 알려 주세요.")


def _open_audio_dialog(page):
    """다운로드 아이콘 → 'Download format'(Audio/Video) → Audio → 'Credit deduction' 창 (Download 를 눌러야 차감됨)."""
    browser.click(page, S["download_btn"])
    _click_text(page, S["download_audio_labels"])
    page.locator(".custom-modal").get_by_text("Credit deduction").first.wait_for(timeout=10000)


def _dialog_credits(page):
    """결제 확인 창에 표시된 크레딧 (예: '22 credits')."""
    import re
    txt = page.locator(".custom-modal").last.inner_text()
    m = re.search(r"([\d,]+)\s*credits?", txt, re.I)
    if not m:
        raise RuntimeError("타입캐스트 결제 확인 창에서 크레딧 금액을 못 읽었습니다. 크레딧 보호를 위해 멈췄습니다.")
    return int(m.group(1).replace(",", ""))


def _cancel_dialog(page):
    page.locator(".custom-modal").get_by_role("button", name="Cancel").click()
    browser.pause(1, 2)


def _record_cost(lines, cost):
    """읽은 금액을 credits_seen.json 에 기록 → 대시보드 예상 금액이 정확해짐 (글자당 크레딧)."""
    from modules import flow
    chars = count_chars(lines)
    if chars:
        flow._record("typecast_per_char", cost / chars)
    flow._record("typecast_last", cost)


def _prepare(page, lines, voice, log):
    """프로젝트 열기 → 목소리 맞추기 → 대본 입력. (크레딧 안 듦)"""
    wanted = _wanted_voices(voice)
    # 창 폭에 따라 에디터 구조가 달라짐(좁으면 모바일, 넓으면 PC 레이아웃). 검증된 좁은 레이아웃으로 고정.
    page.set_viewport_size({"width": 920, "height": 900})
    from modules import login
    login.ensure_typecast(page, log)          # 로그인 전이면 저장된 구글 계정으로 자동 로그인
    _force_english(page, log)                 # 한국어(/ko/)로 열렸으면 영어(/en/)로
    _dismiss_popups(page, log)
    _open_project(page, log)
    _dismiss_popups(page, log)
    cur = _current_voice(page)
    if cur.lower() not in [w.lower() for w in wanted]:
        _set_voice(page, wanted[0], log)
    _check_voice(page, wanted)

    # 기존 글 전부 지우고 새 대본 입력 (문장마다 Enter → 문장 사이 쉼 표시, 문단은 그대로)
    ed = browser.find(page, S["editor"])
    ed.click()
    page.keyboard.press("Control+A")
    page.keyboard.press("Delete")
    browser.pause(1, 2)
    for i, line in enumerate(lines):
        page.keyboard.insert_text(line)
        if i < len(lines) - 1:
            page.keyboard.press("Enter")
        browser.pause(0.3, 0.8)
    log(f"  대본 {len(lines)}문장 입력")
    browser.pause(2, 4)


def preview_cost(lines, log=print, voice=None):
    """결제 없이 예상 크레딧만 확인: 목소리·대본을 넣고 Audio 결제 창의 금액을 읽은 뒤 Cancel (다운로드 안 함)."""
    with browser.attach(config.TYPECAST_URL, config.TYPECAST_HOSTS) as page:
        _prepare(page, lines, voice, log)
        _open_audio_dialog(page)
        cost = _dialog_credits(page)
        _cancel_dialog(page)
        _record_cost(lines, cost)
        log(f"  타입캐스트 결제 미리보기: {cost} 크레딧 (목소리 {_current_voice(page)}) — 결제 안 함")
        return cost


class PriceChanged(RuntimeError):
    def __init__(self, actual, approved):
        self.actual, self.approved = actual, approved
        super().__init__(f"타입캐스트 결제 창 금액({actual})이 승인 금액({approved})보다 큽니다. 다운로드하지 않았습니다.")


def _download_audio(page, lines, out, log, approved_credits):
    _open_audio_dialog(page)
    global LAST_COST
    cost = _dialog_credits(page)
    _record_cost(lines, cost)
    LAST_COST = cost
    log(f"  타입캐스트 결제 창: {cost} 크레딧 (승인 {approved_credits})")
    if cost > approved_credits:
        _cancel_dialog(page)
        raise PriceChanged(cost, approved_credits)
    log("  결제 창 Download 누름 (크레딧 차감)")
    with page.expect_download(timeout=config.TYPECAST_GEN_TIMEOUT * 1000) as dl:
        page.locator(".custom-modal").get_by_role("button", name="Download").click()
    dl.value.save_as(str(out))
    log(f"  저장: {out.name}")


def count_chars(lines):
    return len("".join(lines).replace(" ", "").replace("\n", ""))


def split_lines(text):
    """대본 → 문장 목록. 줄바꿈이 있으면 줄 단위, 없으면 . ? ! 뒤에서 나눔."""
    import re
    rows = [r.strip() for r in (text or "").splitlines() if r.strip()]
    if len(rows) > 1:
        return rows
    return [p.strip() for p in re.split(r"(?<=[.?!。])\s+", (text or "").strip()) if p.strip()]


def generate(lines, out_mp3, out_srt, approved_credits, log=print, voice=None):
    """approved_credits 이하일 때만 Download. out_srt 가 있으면 음성에서 문장 경계를 찾아 SRT 도 만듦."""
    with browser.attach(config.TYPECAST_URL, config.TYPECAST_HOSTS) as page:
        _prepare(page, lines, voice, log)
        _download_audio(page, lines, out_mp3, log, approved_credits)
    if out_srt:
        from modules import srt_from_audio
        srt_from_audio.build(out_mp3, lines, out_srt, log)
    return out_mp3, out_srt
