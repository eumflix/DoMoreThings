"""구글 Flow Music(flowmusic.app) 조작: 'Producer' AI 에게 채팅으로 곡을 부탁하고, 만들어진 곡을 파일로 받음.

2026-12 실제 화면에서 확인한 흐름:
  홈(flowmusic.app) → /session/<id> 채팅 화면 → 입력칸 'Chat message' 에 부탁 글 → 'Send message'(또는 Enter)
  → Producer 가 한두 문장 답하고 곡 카드(제목 · 길이 · 장르)를 올림 → 카드의 ⋯ → Download ▸ M4A / MP3 / WAV / As stems

주의:
  - 로그인(구글 계정 연결)은 사람이 해야 함. 이 코드는 비밀번호·권한 동의를 절대 입력하지 않고, 로그아웃 상태면 멈추고 알려 줌.
  - Producer 가 곡 대신 되물을 수도 있음 (장르가 뭐냐 등). 그러면 곡이 안 올라와서 시간 초과로 멈추고, Producer 의 마지막 말을 오류에 담아 줌
    → 프롬프트에 장르·분위기·길이·보컬 유무를 처음부터 구체적으로 적으면 되물음이 줄어듦.
  - 곡 생성이 크레딧을 쓰는지는 아직 화면에서 확인 못 함 (무료 스튜디오로 안내됨). 그래서 크레딧 보호(guard)는 아직 안 걸어 둠.
"""
import re
import time

import config
from modules import browser
from modules.selectors import FLOWMUSIC as S

MUSIC_TIMEOUT = 300          # 곡이 올라올 때까지 최대 초


class MusicLoginNeeded(RuntimeError):
    pass


def _songs(page):
    # 하단 재생 바에도 같은 이름의 ⋯ 버튼이 있어서(마지막으로 잡히면 바 안에서 클릭이 가로채임) 재생 바 안의 것은 뺀다
    return page.locator(f"{S['song_more']}:not([class*='player'] *)").locator("visible=true")


def _song_links(page):
    """화면에 보이는 곡 링크(/song/<id>) 목록 (중복 없이, 순서 유지)."""
    try:
        hs = page.evaluate("() => [...document.querySelectorAll('a[href^=\"/song/\"]')].map(a => a.getAttribute('href'))")
    except Exception:
        return []
    return list(dict.fromkeys(hs))


def _logged_in(page):
    """채팅 입력칸이 보이면 로그인된 화면."""
    try:
        return page.locator(S["chat_box"][0]).locator("visible=true").count() > 0
    except Exception:
        return False


def _ensure_chat(page, log):
    if "flowmusic" not in page.url:
        page.goto(config.FLOWMUSIC_URL, wait_until="domcontentloaded")
    t0 = time.time()
    while time.time() - t0 < 15:                       # 홈이 /session/<id> 로 넘어갈 때까지 잠깐
        if _logged_in(page):
            return
        page.wait_for_timeout(700)
    if "/session" not in page.url:
        page.goto(config.FLOWMUSIC_URL, wait_until="domcontentloaded")
        page.wait_for_timeout(5000)
        if _logged_in(page):
            return
    try:                                               # 저장된(지정) 구글 계정으로 자동 로그인 시도
        from modules import login
        login.ensure_flowmusic(page, log)
        if _logged_in(page):
            return
    except Exception as e:
        raise MusicLoginNeeded(f"Flow Music 에 로그인돼 있지 않습니다: {e}\n"
                               "자동화용 크롬(show_browser)에서 flowmusic.app 에 한 번만 직접 로그인해 주세요 "
                               "(그 뒤로는 저장돼서 자동으로 됩니다). 비밀번호·권한 동의는 이 도구가 입력하지 않습니다.")
    raise MusicLoginNeeded("Flow Music 에 로그인돼 있지 않은 것 같습니다 (채팅 입력칸이 안 보임). 자동화용 크롬에서 직접 로그인해 주세요.")


def _last_chat_text(page):
    try:
        return re.sub(r"\s+", " ", page.inner_text("main", timeout=3000))[-300:]
    except Exception:
        return ""


def _open_more(page, more):
    """곡 카드의 ⋯ 를 누름. 하단 재생 바가 가리면(클릭 가로채기) 가운데로 스크롤해서 다시 시도."""
    try:
        more.click(timeout=8000)
        return
    except Exception:
        pass
    more.evaluate("el => el.scrollIntoView({block: 'center'})")
    page.wait_for_timeout(500)
    try:
        more.click(timeout=8000)
        return
    except Exception:
        pass
    # 마지막 수단: 재생 바를 잠깐 클릭 대상에서 빼고 누름
    page.add_style_tag(content="[class*='player-left'] { pointer-events: none !important; }")
    more.click(timeout=8000)


def generate(prompt, out_base, fmt="mp3", log=print):
    """곡 하나 만들기 → [파일 경로]. out_base: 확장자 없는 경로. fmt: mp3 | m4a | wav."""
    fmt = (fmt or "mp3").lower()
    if fmt not in S["formats"]:
        raise ValueError(f"fmt 는 {list(S['formats'])} 중 하나")
    with browser.attach(config.FLOWMUSIC_URL, config.FLOWMUSIC_HOSTS) as page:
        try:
            page.bring_to_front()                        # 백그라운드 탭이면 화면 갱신·클릭이 멈출 수 있어서
        except Exception:
            pass
        _ensure_chat(page, log)
        before = _song_links(page)
        box = browser.find(page, S["chat_box"])
        box.click()
        box.fill(prompt)
        browser.pause()
        box.press("Enter")
        log("  Producer 에게 부탁 보냄, 곡 기다리는 중…")

        t0 = time.time()
        href = None
        while time.time() - t0 < MUSIC_TIMEOUT:
            time.sleep(4)
            new = [h for h in _song_links(page) if h not in before]
            if new:
                href = new[0]
                break
        if not href:
            raise TimeoutError(f"{MUSIC_TIMEOUT}초 안에 곡이 안 올라왔습니다. Producer 가 되물었을 수 있어요.\n"
                               f"화면 마지막 글: {_last_chat_text(page)}")
        browser.pause(3, 5)                              # 카드가 올라온 직후엔 오디오가 덜 준비됐을 수 있어서 잠깐
        log(f"  새 곡: {href}")
        # 채팅 카드의 ⋯ 는 재생 바·라이브러리 패널과 겹쳐서 클릭이 가로채이는 일이 있어, 곡 페이지에서 내려받는다
        page.goto(config.FLOWMUSIC_URL.rstrip("/") + href, wait_until="domcontentloaded")
        page.wait_for_timeout(5000)
        try:
            title = page.title().split(" - ")[0].split(" | ")[0].strip() or "song"
        except Exception:
            title = "song"
        page.get_by_role("button", name="More options", exact=True).first.click(timeout=15000)
        browser.pause(0.6, 1.2)
        page.get_by_role("menuitem", name=S["download_item"]).locator("visible=true").first.click(timeout=15000)
        browser.pause(0.6, 1.2)
        out = out_base.with_suffix("." + fmt)
        with page.expect_download(timeout=180000) as dl:
            page.get_by_text(S["formats"][fmt], exact=True).locator("visible=true").first.click(timeout=15000)
        dl.value.save_as(str(out))
        if out.stat().st_size < 10_000:
            raise RuntimeError("받은 곡 파일이 너무 작거나 비정상입니다")
        log(f"  저장: {out.name}")
        return [out], title
