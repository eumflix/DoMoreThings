"""자동화용 크롬 켜기 · 상태 · 화면 밖으로 숨기기/꺼내기.

백그라운드 동작 원리
- 클릭·입력은 전부 크롬 안으로 보내는 신호(CDP)라서, 진짜 마우스 커서·키보드를 쓰지 않음
  → 크롬이 화면 밖에 있어도 되고, 그동안 사용자가 마우스·키보드를 써도 서로 영향 없음.
- 창을 화면 밖 좌표에 둠(최소화가 아님: 최소화하면 페이지가 '숨김' 상태가 되어 사이트 동작이 달라질 수 있음).
- 가려진 창·백그라운드 탭이 느려지지 않게 하는 실행 옵션을 붙여 켬.
"""
import os
import shutil
import subprocess
import urllib.request
from pathlib import Path

import config

BG_FLAGS = ["--disable-backgrounding-occluded-windows", "--disable-renderer-backgrounding",
            "--disable-background-timer-throttling"]


def running():
    try:
        urllib.request.urlopen(config.CDP_URL + "/json/version", timeout=2)
        return True
    except Exception:
        return False


def _chrome_exe():
    env = os.environ.get("CHROME_PATH")
    if env and Path(env).is_file():
        return env
    cands = [Path(os.environ.get(v, "")) / "Google/Chrome/Application/chrome.exe"
             for v in ("PROGRAMFILES", "PROGRAMFILES(X86)", "LOCALAPPDATA") if os.environ.get(v)]
    cands.append(Path("/Applications/Google Chrome.app/Contents/MacOS/Google Chrome"))
    for c in cands:
        if c.is_file():
            return str(c)
    return shutil.which("google-chrome") or shutil.which("chrome")


def start(visible=False):
    """자동화용 크롬을 켬 (이미 켜져 있으면 그대로). 돌려주는 값: 안내 글."""
    if running():
        return "자동화용 크롬이 이미 켜져 있습니다. (예전 방식으로 켠 크롬이면 느려짐 방지 옵션이 없으니, 문제가 있으면 크롬을 닫고 다시 켜 주세요)"
    exe = _chrome_exe()
    if not exe:
        raise RuntimeError("크롬을 찾지 못했습니다. 크롬을 설치하거나 환경변수 CHROME_PATH 에 chrome.exe 경로를 적어 주세요.")
    x, y = (100, 60) if visible else config.OFFSCREEN_POS
    w, h = config.WINDOW_SIZE
    subprocess.Popen([exe, "--remote-debugging-port=9222", "--no-first-run", "--no-default-browser-check",
                      f"--user-data-dir={config.CHROME_PROFILE}", f"--window-position={x},{y}",
                      f"--window-size={w},{h}", *BG_FLAGS, config.FLOW_URL, config.TYPECAST_URL, config.FLOWMUSIC_URL])
    import time
    for _ in range(30):
        if running():
            return "자동화용 크롬을 켰습니다" + ("" if visible else " (화면 밖, 백그라운드)") + \
                   ". 처음이면 show_browser 로 꺼내서 Flow·타입캐스트에 한 번 로그인해 주세요."
        time.sleep(0.5)
    raise RuntimeError("크롬을 켰지만 연결(포트 9222)이 안 됩니다. 이미 켜진 일반 크롬과 프로필이 겹치는지 확인해 주세요.")


def status():
    if not running():
        return {"running": False}
    from playwright.sync_api import sync_playwright
    with sync_playwright() as p:
        br = p.chromium.connect_over_cdp(config.CDP_URL)
        pages = [pg for c in br.contexts for pg in c.pages]
        tabs = [{"url": pg.url[:120], "title": (pg.title() or "")[:60]} for pg in pages]
        pos = None
        if pages:
            try:
                s = pages[0].context.new_cdp_session(pages[0])
                win = s.send("Browser.getWindowForTarget")
                pos = win["bounds"]
            except Exception:
                pass
    offscreen = bool(pos) and (pos.get("left", 0) < -1000 or pos.get("top", 0) < -1000)
    return {"running": True, "tabs": tabs, "window": pos, "offscreen": offscreen,
            "flow_open": any(any(h in t["url"] for h in config.FLOW_HOSTS) for t in tabs),
            "typecast_open": any(any(h in t["url"] for h in config.TYPECAST_HOSTS) for t in tabs)}


def stop_if_hidden():
    """자동화용 크롬(9222 포트, 전용 프로필)만 끔. 화면에 꺼내 둔 상태(로그인 중)면 그대로 둠. 껐으면 True."""
    if not running():
        return False
    from playwright.sync_api import sync_playwright
    with sync_playwright() as p:
        br = p.chromium.connect_over_cdp(config.CDP_URL)
        pages = [pg for c in br.contexts for pg in c.pages]
        s = br.new_browser_cdp_session()
        if pages:
            b = pages[0].context.new_cdp_session(pages[0]).send("Browser.getWindowForTarget")["bounds"]
            if b.get("left", 0) > -1000 and b.get("top", 0) > -1000:
                return False
        s.send("Browser.close")
    return True


def show(visible=True):
    """창을 화면 안으로 꺼내거나(visible=True) 화면 밖으로 숨김."""
    if not running():
        raise RuntimeError("자동화용 크롬이 꺼져 있습니다. start_browser 로 켜 주세요.")
    from playwright.sync_api import sync_playwright
    with sync_playwright() as p:
        br = p.chromium.connect_over_cdp(config.CDP_URL)
        ctx = br.contexts[0]
        page = ctx.pages[0] if ctx.pages else ctx.new_page()
        s = ctx.new_cdp_session(page)
        wid = s.send("Browser.getWindowForTarget")["windowId"]
        s.send("Browser.setWindowBounds", {"windowId": wid, "bounds": {"windowState": "normal"}})
        x, y = (100, 60) if visible else config.OFFSCREEN_POS
        w, h = config.WINDOW_SIZE
        s.send("Browser.setWindowBounds", {"windowId": wid, "bounds": {"left": x, "top": y, "width": w, "height": h}})
        b = s.send("Browser.getWindowForTarget")["bounds"]
    if not visible and b.get("left", 0) > -1000 and b.get("top", 0) > -1000:
        return f"창을 화면 밖으로 보내려 했지만 위치가 {b.get('left')},{b.get('top')} 로 남았습니다 (운영체제가 막음). 다른 가상 데스크톱으로 옮겨 두셔도 됩니다."
    return "크롬 창을 화면에 꺼냈습니다" if visible else "크롬 창을 화면 밖으로 보냈습니다 (작업은 그대로 계속됨)"
