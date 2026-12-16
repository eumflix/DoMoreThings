"""자동 로그인: 크롬에 이미 저장된 구글 계정을 골라 줌 (타입캐스트 · Flow).

- 하는 일: 로그인 화면이면 'Continue with Google'(타입캐스트) / '로그인'(Flow) 을 누르고,
  구글 '계정 선택' 화면에서 저장된 계정 타일을 누름.
- 절대 안 하는 일: 비밀번호·인증번호 입력, 처음 보는 권한 동의 화면 허용.
  그런 화면이 나오면 LoginNeeded 로 멈추고 '크롬에서 한 번만 직접 로그인' 하라고 알려 줌.
- 이미 로그인돼 있으면 아무것도 안 함 (빠르게 지나감).
"""
import time

import config
from modules import browser


class LoginNeeded(RuntimeError):
    pass


def _click_text(page, labels, timeout=4000):
    """보이는 글자(정확히 일치)로 실제 마우스 클릭. 눌렀으면 True."""
    t0 = time.time()
    while True:
        for lab in labels:
            loc = page.get_by_text(lab, exact=True).locator("visible=true").first
            try:
                if loc.count():
                    loc.click(timeout=3000)
                    return True
            except Exception:
                pass
        if time.time() - t0 > timeout / 1000:
            return False
        page.wait_for_timeout(400)


def _decline_cookies(page):
    _click_text(page, ["DECLINE ALL", "모두 거부"], timeout=1500)


def _account_hint(site):
    """어느 구글 계정을 고를지 (우선순위):
      1) settings.json 의 google_account_<사이트>  (빈 값 "" 이면 '맨 위 계정'을 고르라는 뜻 — 이 PC 만 다르게 쓰고 싶을 때)
      2) config.GOOGLE_ACCOUNT_<사이트>  (실제 제작용 기본 계정, 꾸러미에 포함)
      3) config.GOOGLE_ACCOUNT_HINT"""
    from modules import settings
    v = settings.get(f"google_account_{site}")
    if v is not None:
        return str(v).strip().lower()
    v = getattr(config, f"GOOGLE_ACCOUNT_{site.upper()}", "") or getattr(config, "GOOGLE_ACCOUNT_HINT", "")
    return (v or "").strip().lower()


def _pick_google_account(page, log, timeout=40, site=""):
    """구글 화면이 떠 있는 동안: 계정 선택이면 저장된 계정 클릭. 구글을 벗어나면 성공."""
    t0 = time.time()
    clicked = False
    while time.time() - t0 < timeout:
        if "accounts.google.com" not in page.url:
            return True
        # 사람이 해야 하는 화면 → 멈춤 (비밀번호 입력 금지)
        if page.locator("input[type=password]").locator("visible=true").count() or \
                any(k in page.url for k in ("/challenge", "/pwd", "/signin/v2/identifier")):
            raise LoginNeeded("구글이 비밀번호/본인 확인을 요구합니다. 자동화용 크롬에서 한 번만 직접 로그인해 주세요 "
                              "(그 뒤로는 저장돼서 자동으로 됩니다).")
        accs = page.locator("[data-identifier]").locator("visible=true")
        if accs.count() and not clicked:
            hint = _account_hint(site)
            target = None
            if hint:
                for i in range(accs.count()):
                    if hint in (accs.nth(i).get_attribute("data-identifier") or "").lower():
                        target = accs.nth(i)
                        break
                if target is None:      # 지정한 계정이 목록에 없으면 엉뚱한 계정으로 로그인하지 않고 멈춤
                    raise LoginNeeded("지정한 구글 계정이 이 크롬에 저장돼 있지 않습니다. 자동화용 크롬에서 그 계정으로 한 번만 직접 로그인해 주세요.")
            target = target or accs.first
            log("  구글 로그인: 저장된 계정 선택")
            target.click()
            clicked = True
        elif clicked:
            # 계정을 누른 뒤에 또 구글 화면이면 (권한 동의 등) 사람이 확인해야 함
            if page.get_by_role("button", name="계속").count() or page.get_by_role("button", name="Continue").count():
                raise LoginNeeded("구글이 권한 동의 화면을 띄웠습니다. 자동화용 크롬에서 한 번만 직접 '계속'을 눌러 주세요.")
        page.wait_for_timeout(700)
    raise LoginNeeded("구글 로그인 화면에서 계정을 고르지 못했습니다. 자동화용 크롬에서 직접 로그인해 주세요.")


_tc_checked = False


def _typecast_menu_emails(page):
    """프로필 메뉴를 열고 보이는 이메일 집합을 돌려줌 (메뉴는 열어 둠). 못 열면 None."""
    import re
    try:
        # 프로필 버튼: 사진일 때도 '현도' 같은 글자 원일 때도 있어서, 화면 오른쪽 위에서 가장 오른쪽 버튼을 누름
        pos = page.evaluate("""() => { const w = innerWidth; let best = null;
          for (const b of document.querySelectorAll('button, a')) { const r = b.getBoundingClientRect();
            if (r.width > 0 && r.top >= 0 && r.top < 150 && r.right > w - 250 && (!best || r.right > best.right)) best = r; }
          return best && {x: best.left + best.width / 2, y: best.top + best.height / 2}; }""")
        if not pos:
            return None
        page.mouse.click(pos["x"], pos["y"])
        page.wait_for_timeout(1200)
        txt = page.locator("body").inner_text(timeout=4000)
    except Exception:
        return None
    return {e.lower() for e in re.findall(r"[\w.+-]+@[\w-]+(?:\.[\w-]+)+", txt)}


def _verify_typecast_account(page, log, retry=True):
    """지금 타입캐스트에 로그인된 계정이 지정 계정인지 확인 (켠 뒤 처음 한 번).
    이미 로그인돼 있으면 구글 계정 선택 화면이 안 나와 지정이 무시되므로, 프로필 메뉴의 이메일을 읽어 비교함.
    다른 계정이 확실하면 자동으로 로그아웃 → 지정 계정으로 다시 로그인. 이메일이 안 보이면 확인 못 했다고만 알리고 계속함."""
    global _tc_checked
    hint = _account_hint("typecast")
    if _tc_checked or not hint:
        return
    found = _typecast_menu_emails(page)
    if found is None:
        log("  타입캐스트: 로그인 계정을 확인하지 못했습니다 (프로필 메뉴를 못 열었음)")
        return
    if hint in found:
        page.keyboard.press("Escape")
        _tc_checked = True
        log(f"  타입캐스트: 지정 계정({hint}) 로그인 확인")
    elif found:
        if not retry:
            raise LoginNeeded(f"다시 로그인했는데도 타입캐스트가 {', '.join(sorted(found))} 로 로그인돼 있습니다. "
                              f"자동화용 크롬에서 직접 {hint} 로 로그인해 주세요.")
        log(f"  타입캐스트: {', '.join(sorted(found))} 로 로그인돼 있음 → 로그아웃하고 {hint} 로 다시 로그인합니다")
        if not _click_text(page, ["Log out", "Logout", "Sign out", "로그아웃"], timeout=4000):
            raise LoginNeeded(f"타입캐스트가 {hint} 가 아닌 계정으로 로그인돼 있는데 로그아웃 버튼을 못 찾았습니다. "
                              "자동화용 크롬에서 직접 로그아웃한 뒤 다시 실행해 주세요.")
        page.wait_for_timeout(3000)
        page.goto(config.TYPECAST_URL, wait_until="domcontentloaded")
        _ensure_typecast(page, log)             # 로그인 화면 → Google → 지정 계정 선택
        _verify_typecast_account(page, log, retry=False)
    else:
        page.keyboard.press("Escape")
        log("  타입캐스트: 프로필 메뉴에 이메일이 안 보여 계정을 확인하지 못했습니다")


def ensure_typecast(page, log=print):
    """타입캐스트 로그인 + 지정 계정 확인."""
    _ensure_typecast(page, log)
    _verify_typecast_account(page, log)


def _ensure_typecast(page, log=print):
    """타입캐스트 로그인 화면이면 구글 계정으로 자동 로그인."""
    page.wait_for_timeout(1500)
    if "typecast.ai" not in page.url and "accounts.google.com" not in page.url:
        return
    if "accounts.google.com" in page.url:
        _pick_google_account(page, log, site="typecast")
    if "/login" not in page.url and "accounts.typecast.ai" not in page.url:
        return
    log("  타입캐스트: 로그인 화면 → 자동 로그인 시도")
    _decline_cookies(page)
    # 로그인 화면이 저절로 구글로 넘어가는 경우가 있어서 잠깐 기다림
    for _ in range(8):
        if "accounts.google.com" in page.url:
            break
        page.wait_for_timeout(500)
    if "accounts.google.com" not in page.url:
        if not _click_text(page, ["Continue with Google", "Google로 계속하기"], timeout=8000):
            raise LoginNeeded("타입캐스트 로그인 화면에서 'Continue with Google' 을 못 찾았습니다. 직접 로그인해 주세요.")
    _pick_google_account(page, log, site="typecast")
    t0 = time.time()
    while time.time() - t0 < 30:
        if "typecast.ai" in page.url and "/login" not in page.url and "accounts." not in page.url:
            browser.pause(2, 3)
            log("  타입캐스트: 로그인 완료")
            return
        page.wait_for_timeout(700)
    raise LoginNeeded("타입캐스트 로그인이 끝나지 않았습니다. 자동화용 크롬 화면을 확인해 주세요.")


def _flow_logged_in(page, wait=8):
    """Flow 에 로그인돼 있는지. 화면이 자주 바뀌어서 여러 신호로 판단 (몇 초 기다리며 확인).
    - 작업 화면(/project) · '새 프로젝트' 버튼 · 구글 계정 버튼(aria-label 에 이메일) → 로그인됨
    - 구글 로그인 화면 · 소개(/about) · '로그인'/'Sign in' 버튼 → 안 됨"""
    import re
    signin = re.compile(r"^\s*(로그인|Sign in|Sign In)\s*$")
    t0 = time.time()
    while True:
        u = page.url
        if "accounts.google.com" in u:
            return False
        if "/project" in u:
            return True
        try:
            if page.get_by_role("button", name=re.compile("새 프로젝트|New project", re.I)).count():
                return True
            if page.locator("[aria-label*='@']").count():          # 오른쪽 위 구글 계정 버튼
                return True
            if "/about" not in u and not (page.get_by_role("link", name=signin).count()
                                          or page.get_by_role("button", name=signin).count()):
                # 로그인 버튼이 없고 만들기 입력칸이 보이면 로그인된 첫 화면
                if page.locator("textarea, [contenteditable='true'], input[type='text']").locator("visible=true").count():
                    return True
        except Exception:
            pass
        if time.time() - t0 > wait:
            return False
        page.wait_for_timeout(700)


_flow_checked = False


def _verify_flow_account(page, log):
    """Flow 오른쪽 위 계정 버튼(aria-label 에 이메일이 들어 있음)을 읽어 지정 계정인지 확인 (켠 뒤 처음 한 번)."""
    global _flow_checked
    hint = _account_hint("flow")
    if _flow_checked or not hint:
        return
    import re
    try:
        label = page.locator("[aria-label*='@']").first.get_attribute("aria-label", timeout=4000) or ""
    except Exception:
        log("  Flow: 로그인 계정을 확인하지 못했습니다 (계정 버튼을 못 찾음)")
        return
    found = {e.lower() for e in re.findall(r"[\w.+-]+@[\w-]+(?:\.[\w-]+)+", label)}
    _flow_checked = True
    if hint in found:
        log(f"  Flow: 지정 계정({hint}) 로그인 확인")
    elif found:
        raise LoginNeeded(f"Flow 에 지정한 계정({hint})이 아니라 {', '.join(sorted(found))} 로 로그인돼 있습니다. "
                          "자동화용 크롬의 Flow 에서 계정을 바꿔 주세요. "
                          "(이 확인을 끄려면 settings.json 에 \"google_account_flow\": \"\" 를 적으세요)")


def _flowmusic_logged_in(page):
    """Flow Music 은 로그인하면 홈이 곧바로 채팅 화면(/session/…)이 되고 입력칸 'Chat message' 가 보임 (2026-12 확인)."""
    try:
        return page.locator("[aria-label='Chat message']").locator("visible=true").count() > 0
    except Exception:
        return False


def ensure_flowmusic(page, log=print):
    """Flow Music 로그인 화면이면 '시작하기' → 'Google로 계속하기' → 저장된(지정) 구글 계정 선택.
    비밀번호·권한 동의는 입력하지 않고, 그런 화면이 나오면 LoginNeeded 로 멈춤.
    (홈 → 시작하기 → 'Google로 계속하기' 창까지는 실제 화면에서 확인함. 계정 선택 이후는 아직 못 돌려 봄.)"""
    if "flowmusic" not in page.url and "accounts.google.com" not in page.url:
        page.goto(config.FLOWMUSIC_URL, wait_until="domcontentloaded")
    t0 = time.time()
    while time.time() - t0 < 12:                       # 로그인돼 있으면 홈이 채팅 화면으로 넘어감
        if "accounts.google.com" in page.url or _flowmusic_logged_in(page):
            break
        page.wait_for_timeout(700)
    if _flowmusic_logged_in(page):
        return
    if "accounts.google.com" not in page.url:
        log("  Flow Music: 로그인 전 화면 → 자동 로그인 시도")
        _click_text(page, ["나중에", "Not now"], timeout=1500)             # 쿠키 배너: 필수 아닌 쿠키 거절
        if not _click_text(page, ["시작하기", "로그인", "Get started", "Log in"], timeout=5000):
            raise LoginNeeded("Flow Music 에서 '시작하기'/'로그인' 버튼을 못 찾았습니다. 자동화용 크롬에서 직접 로그인해 주세요.")
        page.wait_for_timeout(1500)
        if not _click_text(page, ["Google로 계속하기", "Continue with Google"], timeout=6000):
            raise LoginNeeded("Flow Music 에서 'Google로 계속하기' 를 못 찾았습니다. 자동화용 크롬에서 직접 로그인해 주세요.")
        page.wait_for_timeout(2500)
    if "accounts.google.com" in page.url:
        _pick_google_account(page, log, site="flowmusic")
    t0 = time.time()
    while time.time() - t0 < 30:
        if _flowmusic_logged_in(page):
            log("  Flow Music: 로그인 완료")
            return
        page.wait_for_timeout(1000)
    raise LoginNeeded("Flow Music 로그인이 끝나지 않았습니다. 자동화용 크롬 화면을 확인해 주세요.")


def ensure_flow(page, log=print):
    """Flow 로그인 + 지정 계정 확인."""
    _ensure_flow(page, log)
    _verify_flow_account(page, log)


def _ensure_flow(page, log=print):
    """Flow 소개 화면(로그인 전)이면 '로그인' → 구글 저장 계정으로 자동 로그인."""
    page.wait_for_timeout(1500)
    if "accounts.google.com" in page.url:
        _pick_google_account(page, log, site="flow")
    if "flow.google" not in page.url and "labs.google" not in page.url:
        page.goto(config.FLOW_URL, wait_until="domcontentloaded")
        page.wait_for_timeout(3000)
    if _flow_logged_in(page):
        return
    log("  Flow: 로그인 전 화면 → 자동 로그인 시도")
    link = page.get_by_role("link", name="로그인").first
    if not link.count():
        link = page.get_by_role("link", name="Sign in").first
    if not link.count():
        page.goto(config.FLOW_URL, wait_until="domcontentloaded")   # 이미 로그인돼 있으면 목록으로 감
        page.wait_for_timeout(4000)
        if _flow_logged_in(page):
            return
        raise LoginNeeded("Flow 에서 로그인 버튼을 못 찾았습니다. 자동화용 크롬에서 직접 로그인해 주세요.")
    link.click()
    page.wait_for_timeout(3000)
    if "accounts.google.com" in page.url:
        _pick_google_account(page, log, site="flow")
    t0 = time.time()
    while time.time() - t0 < 30:
        if _flow_logged_in(page):
            browser.pause(1, 2)
            log("  Flow: 로그인 완료")
            return
        if "flow.google" in page.url and "/about" in page.url:
            page.goto(config.FLOW_URL, wait_until="domcontentloaded")
        page.wait_for_timeout(1000)
    raise LoginNeeded("Flow 로그인이 끝나지 않았습니다. 자동화용 크롬 화면을 확인해 주세요.")