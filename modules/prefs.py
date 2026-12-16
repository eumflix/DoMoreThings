"""사용자 설정 (settings.json): 크레딧 확인 방식·하루 상한. 처음 한 번 Claude 가 사용자에게 물어서 저장."""
import config
from modules import settings

MODES = {"confirm": "사전 확인 — 만들기 전에 예상 크레딧을 보여 주고 확인받음",
         "report": "사후 보고 — 확인 없이 바로 만들고, 쓴 크레딧만 간단히 알려 줌"}

SETUP_MSG = ("[처음 설정 필요] 이 도구를 처음 씁니다. 사용자에게 크레딧 확인 방식을 물어보세요:\n"
             "  1) 사전 확인 (confirm): 만들기 전에 예상 크레딧을 보여 주고 확인받음\n"
             "  2) 사후 보고 (report): 확인 없이 바로 만들고 쓴 크레딧만 알려 줌\n"
             "선택에 따라 하루 상한(Flow·타입캐스트, 없으면 비움)도 정할 수 있습니다. 정해지면 set_preferences 를 부르세요.")


CHECK_MSG = ("[처음 설정 필요] 이 PC 에서 아직 설정 점검을 안 했습니다. 만들기 전에 설정부터 해야 합니다.\n"
             "사용자에게 '처음이라 설정부터 할게요 (크레딧 안 듦)'라고 한 줄 알리고 바로 setup_check 를 부르세요. "
             "점검이 모두 통과하면 원래 요청을 이어서 하면 됩니다.")


class SetupNeeded(RuntimeError):
    pass


def mode():
    m = settings.get("approval_mode")
    return m if m in MODES else None


def require():
    if not config.MOCK and not settings.get("setup_done"):
        raise SetupNeeded(CHECK_MSG)
    m = mode()
    if not m:
        raise SetupNeeded(SETUP_MSG)
    return m


def daily_limit(site):
    v = settings.get(f"daily_limit_{site}", "unset")
    return config.DAILY_CREDIT_LIMIT.get(site) if v == "unset" else v


def save(approval_mode, daily_limit_flow=None, daily_limit_typecast=None):
    if approval_mode not in MODES:
        raise ValueError(f"approval_mode 는 {list(MODES)} 중 하나")
    for site, v in (("flow", daily_limit_flow), ("typecast", daily_limit_typecast)):
        if v is None:                       # 안 주면 지금 값 그대로
            continue
        settings.set(f"daily_limit_{site}", None if int(v) < 0 else int(v))     # -1 = 상한 없앰
    settings.set("approval_mode", approval_mode)


def text():
    m = mode()
    return (f"크레딧 확인 방식: {MODES[m] if m else '(아직 안 정함)'}\n"
            f"하루 상한: Flow {daily_limit('flow') or '없음'} · 타입캐스트 {daily_limit('typecast') or '없음'}")
