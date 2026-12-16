"""크레딧 보호: 견적(quote) 발급·승인 확인, 사용 기록(ledger), 하루 상한.

규칙
- 생성은 반드시 유효한 견적으로만. 견적은 한 번만 쓰이고 QUOTE_TTL_SEC 가 지나면 만료.
- approved_credits(사용자가 확인한 금액)가 견적 금액과 정확히 같아야 함.
- 생성 직전 화면 금액이 견적보다 비싸면 생성하지 않고, 실제 금액으로 '추가제안' 견적을 새로 만듦.
"""
import json
import math
import threading
import time
import uuid

import config

_lock = threading.Lock()
QUOTES = config.DATA_DIR / "quotes.json"
LEDGER = config.DATA_DIR / "ledger.jsonl"


class GuardError(RuntimeError):
    pass


def _load():
    try:
        return json.loads(QUOTES.read_text(encoding="utf-8"))
    except Exception:
        return {}


def _save(d):
    config.DATA_DIR.mkdir(parents=True, exist_ok=True)
    now = time.time()
    d = {k: v for k, v in d.items() if now - v["created"] < 24 * 3600}      # 하루 지난 견적은 정리
    QUOTES.write_text(json.dumps(d, ensure_ascii=False, indent=1), encoding="utf-8")


def new_quote(site, kind, params, per_item, units, confirmed, note="", supersedes=None):
    """site: flow|typecast. units: 개수(flow) 또는 글자 수(typecast). 총액은 올림."""
    total = int(math.ceil(per_item * units - 1e-9)) if per_item else 0
    q = {"id": "q_" + uuid.uuid4().hex[:8], "site": site, "kind": kind, "params": params,
         "per_item": per_item, "units": units, "credits": total, "confirmed": confirmed, "note": note,
         "created": time.time(), "used": False, "supersedes": supersedes}
    with _lock:
        d = _load()
        d[q["id"]] = q
        _save(d)
    return q


def get_quote(qid):
    q = _load().get(qid)
    if not q:
        raise GuardError(f"견적 {qid} 를 찾지 못했습니다. 먼저 견적을 받아 주세요.")
    return q


def take_quote(qid, site, approved_credits):
    """승인 확인 후 견적을 '사용됨'으로 표시하고 돌려줌. 하나라도 어긋나면 GuardError."""
    with _lock:
        d = _load()
        q = d.get(qid)
        if not q:
            raise GuardError(f"견적 {qid} 를 찾지 못했습니다. 먼저 견적을 받아 주세요.")
        if q["site"] != site:
            raise GuardError(f"이 견적은 {q['site']} 용입니다.")
        if q["used"]:
            raise GuardError("이미 사용한 견적입니다. 다시 만들려면 새 견적을 받아 주세요.")
        if time.time() - q["created"] > config.QUOTE_TTL_SEC:
            raise GuardError(f"견적 유효 시간({config.QUOTE_TTL_SEC // 60}분)이 지났습니다. 새 견적을 받아 주세요.")
        if approved_credits is None or int(approved_credits) != int(q["credits"]):
            raise GuardError(f"승인 금액({approved_credits})이 견적 금액({q['credits']})과 다릅니다. "
                             "사용자에게 견적 금액을 보여 주고 확인받은 금액을 그대로 넣어 주세요.")
        from modules import prefs
        lim = prefs.daily_limit(site)
        if lim is not None and spent_today(site) + q["credits"] > lim:
            raise GuardError(f"오늘 {site} 사용 상한({lim})을 넘습니다 (오늘 사용 {spent_today(site)}). set_preferences 로 바꿀 수 있습니다.")
        q["used"] = True
        q["used_at"] = time.time()
        _save(d)
        return q


def record(site, credits, quote_id, job_id, files, note=""):
    config.DATA_DIR.mkdir(parents=True, exist_ok=True)
    row = {"time": time.strftime("%Y-%m-%d %H:%M:%S"), "day": time.strftime("%Y-%m-%d"), "site": site,
           "credits": credits, "quote": quote_id, "job": job_id, "files": [str(f) for f in files], "note": note}
    with _lock, LEDGER.open("a", encoding="utf-8") as f:
        f.write(json.dumps(row, ensure_ascii=False) + "\n")


def ledger(limit=50):
    try:
        rows = [json.loads(l) for l in LEDGER.read_text(encoding="utf-8").splitlines() if l.strip()]
    except Exception:
        rows = []
    return rows[-limit:]


def spent_today(site):
    day = time.strftime("%Y-%m-%d")
    return sum(r.get("credits") or 0 for r in ledger(100000) if r["day"] == day and r["site"] == site)
