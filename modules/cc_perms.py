"""Claude Code 허용 목록(~/.claude/settings.json 의 permissions.allow) 관리.
크레딧이 안 드는 도구는 늘 허용 → 사용자가 '허용' 창을 볼 일이 없게.
사후 보고 모드면 바로 만드는 도구(*_create)도 허용, 사전 확인 모드면 빼서 허용 창이 확인 버튼 역할을 하게 함."""
import json
import shutil
from pathlib import Path

P = "mcp__studio__"
FREE = ["flow_quote", "typecast_quote", "batch_quote", "batch_resume_quote", "batch_status", "list_batches",
        "job_status", "cancel_job", "list_outputs", "credit_summary", "list_options", "get_preferences",
        "set_preferences", "setup_check", "studio_version", "start_browser", "show_browser", "browser_status",
        "diagnose_browser", "set_google_account", "voice_engines", "set_gemini_key", "gemini_tts_create"]
CREATE = ["flow_create", "typecast_create", "batch_create", "batch_resume"]
GENERATE = ["flow_generate", "typecast_generate", "batch_generate"]       # 사전 확인 모드의 '확인 버튼' → 절대 자동 허용 안 함


def _path():
    return Path.home() / ".claude" / "settings.json"


def update(add=(), remove=()):
    """허용 목록에 도구를 넣거나 뺌. 다른 설정은 그대로 둠. 돌려주는 값: 바뀌었는지."""
    p = _path()
    data = {}
    if p.exists():
        try:
            data = json.loads(p.read_text(encoding="utf-8") or "{}")
        except Exception:
            return False                     # 사용자가 직접 고친 파일이 깨져 있으면 건드리지 않음
    allow = data.setdefault("permissions", {}).setdefault("allow", [])
    before = list(allow)
    for t in add:
        if P + t not in allow:
            allow.append(P + t)
    rm = {P + t for t in remove} | {P + t for t in GENERATE}
    allow[:] = [a for a in allow if a not in rm and a != "mcp__studio"]
    if allow == before:
        return False
    p.parent.mkdir(parents=True, exist_ok=True)
    if p.exists():
        shutil.copy2(p, p.with_suffix(".json.bak"))
    p.write_text(json.dumps(data, ensure_ascii=False, indent=2), encoding="utf-8")
    return True


def apply_mode(mode):
    if mode == "report":
        return update(add=FREE + CREATE)
    return update(add=FREE, remove=CREATE)
