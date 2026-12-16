"""처음 설정 점검: ffmpeg · 크롬 · Flow 로그인 · 타입캐스트 로그인 · 크레딧 확인 방식.

- 크레딧이 드는 버튼은 절대 누르지 않음. 비밀번호·인증번호도 입력하지 않음.
- 로그인이 필요하면 크롬 창을 화면에 꺼내 두고 '이 창에서 직접 로그인' 하라고 안내함.
- 전부 통과하면 창을 다시 화면 밖으로 숨김.
"""
import shutil
import sys

import config
from modules import browser, chrome, login, prefs

OK, NO, WARN = "✅", "❌", "⚠️"


def _ffmpeg():
    if shutil.which("ffmpeg") and shutil.which("ffprobe"):
        return OK, "ffmpeg 준비됨"
    return WARN, "ffmpeg 없음 (자막 타이밍·미리보기에 필요). INSTALL.bat 을 다시 실행하거나: winget install Gyan.FFmpeg"


def _flow(log):
    with browser.attach(config.FLOW_URL, config.FLOW_HOSTS) as page:
        if "labs.google" not in page.url:
            page.goto(config.FLOW_URL, wait_until="domcontentloaded")
        page.wait_for_timeout(3000)
        if login._flow_logged_in(page):
            return OK, "Flow 로그인됨"
        try:
            login.ensure_flow(page, log)
            if login._flow_logged_in(page):
                return OK, "Flow 로그인됨 (저장된 구글 계정으로 자동 로그인)"
        except login.LoginNeeded as e:
            return NO, f"Flow 로그인 필요: {e}"
        except Exception as e:
            return NO, f"Flow 확인 실패: {e}"
        return NO, "Flow 로그인 필요: 꺼내 둔 크롬 창의 Flow 탭에서 구글 계정으로 로그인해 주세요."


def _typecast(log):
    with browser.attach(config.TYPECAST_URL, config.TYPECAST_HOSTS) as page:
        if "typecast.ai" not in page.url:
            page.goto(config.TYPECAST_URL, wait_until="domcontentloaded")
        page.wait_for_timeout(3000)
        try:
            login._ensure_typecast(page, log)       # 이미 Flow 에 쓴 구글 계정이 있으면 그걸로 자동 로그인
        except login.LoginNeeded as e:
            return NO, f"타입캐스트 로그인 필요: {e}"
        except Exception as e:
            return NO, f"타입캐스트 확인 실패: {e}"
        u = page.url
        if "typecast.ai" in u and "/login" not in u and "accounts." not in u:
            return OK, "타입캐스트 로그인됨"
        return NO, ("타입캐스트 로그인 필요: 꺼내 둔 크롬 창의 타입캐스트 탭에서 'Continue with Google' 로 로그인해 주세요 "
                    "(처음 가입이면 약관 동의까지 직접).")


def run(log=print):
    rows = []
    rows.append(("Python", OK, f"Python {sys.version.split()[0]}"))
    rows.append(("ffmpeg", *_ffmpeg()))
    if config.MOCK:
        rows.append(("크롬", OK, "연습 모드 (크롬·로그인 확인 생략)"))
    else:
        try:
            msg = chrome.start(visible=False)
            rows.append(("크롬", OK, msg.split(".")[0]))
            for name, fn in (("Flow", _flow), ("타입캐스트", _typecast)):
                try:
                    rows.append((name, *fn(log)))
                except Exception as e:
                    rows.append((name, NO, f"확인 실패: {e}"))
        except Exception as e:
            rows.append(("크롬", NO, str(e)))
    need_prefs = prefs.mode() is None
    if need_prefs:
        rows.append(("크레딧 확인 방식", NO, "아직 안 정함 → 사전 확인(confirm) / 사후 보고(report) 중 골라 set_preferences"))
    else:
        rows.append(("크레딧 확인 방식", OK, prefs.text().replace("\n", " / ")))

    login_bad = any(r[0] in ("Flow", "타입캐스트", "크롬") and r[1] == NO for r in rows)
    from modules import settings
    settings.set("setup_done", not login_bad)      # 로그인까지 통과해야 생성 도구가 열림
    window = ""
    if not config.MOCK and chrome.running():
        try:
            window = chrome.show(login_bad)
        except Exception as e:
            window = f"(창 위치 바꾸기 실패: {e})"

    lines = [f"Studio MCP v{config.VERSION} 설정 점검"] + [f"{s} {n}: {m}" for n, s, m in rows]
    if login_bad:
        lines += ["", "할 일: 화면에 꺼낸 '자동화용 크롬' 창에서 ❌ 표시된 사이트에 직접 로그인해 주세요.",
                  "  - 비밀번호·인증번호는 사용자가 직접 입력합니다 (도구는 입력하지 않음).",
                  "  - 한 번 로그인하면 이 크롬 프로필에 저장돼서 다음부터는 자동입니다.",
                  "  - 다 했으면 Claude 에게 '다시 점검해 줘' 라고 하세요.",
                  "참고: Flow 는 크레딧이 있는 구글 AI 요금제가 필요하고, 타입캐스트 무료 요금제는 목소리·프로젝트 수 제한이 있습니다."]
    elif window:
        lines.append(window)
    if need_prefs:
        lines.append(prefs.SETUP_MSG)
    ok = not login_bad and not need_prefs and all(r[1] != NO for r in rows)
    lines.append("모두 준비됐습니다. 이제 '○○ 이미지 만들어 줘' 처럼 말하면 됩니다." if ok else "")
    return "\n".join(l for l in lines if l is not None).rstrip()
