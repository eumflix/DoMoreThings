"""이미 로그인된 크롬(start_chrome.bat 으로 띄운 것)에 붙어서 조작하는 공통 도구."""
import random
import time
from contextlib import contextmanager

import config


class SelectorNotFound(RuntimeError):
    pass


def pause(a=None, b=None):
    """사람처럼 쉬기."""
    lo, hi = (a, b) if a is not None else config.HUMAN_DELAY
    time.sleep(random.uniform(lo, hi))


@contextmanager
def attach(url, url_contains):
    """크롬에 붙어서 해당 사이트 탭을 돌려줌. 끝나면 연결만 끊고 크롬은 그대로 둠."""
    try:
        from playwright.sync_api import sync_playwright
    except ImportError:
        raise RuntimeError("playwright 가 설치되지 않았습니다:  pip install playwright")
    from modules import chrome
    if not chrome.running():          # 놀다가 자동으로 꺼졌으면 여기서 다시 켬 (로그인은 프로필에 남아 있음)
        chrome.start(visible=False)
    with sync_playwright() as p:
        try:
            br = p.chromium.connect_over_cdp(config.CDP_URL)
        except Exception as e:
            raise RuntimeError("크롬에 연결 못 했습니다. start_chrome.bat(또는 MCP 도구 start_browser)으로 자동화용 크롬을 먼저 켜 두세요.\n"
                               f"({e})")
        ctx = br.contexts[0]
        hosts = (url_contains,) if isinstance(url_contains, str) else tuple(url_contains)
        mine = [pg for pg in ctx.pages if any(h in pg.url for h in hosts)]
        # 작업 화면(프로젝트) 탭을 우선
        page = next((pg for pg in mine if "/project" in pg.url), None) or (mine[0] if mine else None)
        if page is None:
            page = ctx.new_page()
            page.goto(url, wait_until="domcontentloaded")
            pause()
        # bring_to_front 는 하지 않음: 화면 밖(백그라운드)에서 돌 때 창이 튀어나오지 않게
        yield page


def find(page, candidates, timeout=8000, fmt=None):
    """후보 셀렉터를 차례로 시도해서 처음 보이는 요소를 돌려줌."""
    if isinstance(candidates, str):
        candidates = [candidates]
    per = max(timeout // len(candidates), 1500)
    for sel in candidates:
        if fmt:
            sel = sel.format(**fmt)
        loc = page.locator(sel).first
        try:
            loc.wait_for(state="visible", timeout=per)
            return loc
        except Exception:
            continue
    raise SelectorNotFound(f"화면에서 못 찾음: {candidates}  → modules/selectors.py 를 고쳐 주세요")


def click(page, candidates, **kw):
    el = find(page, candidates, **kw)
    el.click()
    pause()
    return el


def save_media(page, src, out):
    """<video>/<img> 의 주소로 파일 저장. 로그인 쿠키를 그대로 씀."""
    if src.startswith("blob:") or src.startswith("data:"):
        b64 = page.evaluate("""async (u) => {
            const r = await fetch(u); const b = await r.blob();
            return await new Promise(res => { const f = new FileReader();
              f.onload = () => res(f.result.split(',')[1]); f.readAsDataURL(b); });
        }""", src)
        import base64
        out.write_bytes(base64.b64decode(b64))
    else:
        r = page.context.request.get(src)
        if not r.ok:
            raise RuntimeError(f"다운로드 실패 ({r.status}): {src[:80]}")
        out.write_bytes(r.body())


def click_label(page, labels, timeout=8000):
    """보이는 글자로 버튼 누르기 (아이콘 글자 무시, 대소문자 무시). 못 찾으면 SelectorNotFound."""
    from modules.flow import press_label
    if isinstance(labels, str):
        labels = [labels]
    t0 = time.time()
    while True:
        for mode in ("exact", "prefix"):
            for lab in labels:
                try:
                    if press_label(page, lab, mode):
                        pause()
                        return
                except Exception:
                    pass
        if time.time() - t0 > timeout / 1000:
            raise SelectorNotFound(f"화면에서 못 찾음: {labels}  → modules/selectors.py 를 고쳐 주세요")
        time.sleep(0.5)
