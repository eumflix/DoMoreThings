"""작업 대기열: 브라우저를 쓰는 일은 전부 한 줄로 차례대로 (Flow·타입캐스트 동시 조작 방지).

작업 상태: queued → running → done | error | price_changed(추가제안 견적 있음) | cancelled
"""
import json
import queue
import threading
import time
import traceback
import uuid

import config

_q = queue.Queue()
_jobs = {}
_lock = threading.Lock()
HISTORY = config.DATA_DIR / "jobs.jsonl"


def submit(kind, fn, summary, quote_id=None, extra=None):
    """fn(job, log) → dict(files=[...], ...) 를 돌려주거나 예외. 작업 id 를 돌려줌."""
    jid = "job_" + uuid.uuid4().hex[:8]
    job = {"id": jid, "kind": kind, "summary": summary, "quote": quote_id, "status": "queued",
           "log": [], "files": [], "error": None, "proposal": None,
           "created": time.time(), "started": None, "finished": None, **(extra or {})}
    with _lock:
        _jobs[jid] = job
    _q.put((jid, fn))
    _ensure_worker()
    return jid


def get(jid):
    j = _jobs.get(jid)
    if not j:
        raise KeyError(f"작업 {jid} 를 찾지 못했습니다 (서버를 다시 켜면 진행 중이던 목록은 사라집니다. list_outputs 로 만든 파일을 확인하세요)")
    return j


def all_jobs():
    return sorted(_jobs.values(), key=lambda j: j["created"], reverse=True)


def cancel(jid):
    j = get(jid)
    if j["status"] == "queued":
        j["status"] = "cancelled"
        j["finished"] = time.time()
        return f"작업 {jid} 를 취소했습니다 (크레딧 0)."
    if j["status"] == "running" and j["kind"] == "batch":
        j["stop"] = True
        return "지금 만드는 항목까지만 하고 멈춥니다. 남은 항목은 보류되고, 나중에 batch_resume_quote 로 이어서 할 수 있어요."
    raise RuntimeError("이미 시작된 한 건짜리 작업은 멈출 수 없습니다 (생성 버튼을 누른 뒤라 크레딧은 이미 쓰였을 수 있음).")


def queue_position(jid):
    waiting = [j["id"] for j in all_jobs()[::-1] if j["status"] == "queued"]
    return waiting.index(jid) + 1 if jid in waiting else 0


def wait(jid, seconds):
    t0 = time.time()
    while time.time() - t0 < seconds:
        if get(jid)["status"] not in ("queued", "running"):
            break
        time.sleep(0.5)
    return get(jid)


_worker = None


def _ensure_worker():
    global _worker
    if _worker and _worker.is_alive():
        return
    _worker = threading.Thread(target=_loop, daemon=True, name="studio-worker")
    _worker.start()


def _loop():
    while True:
        try:
            jid, fn = _q.get(timeout=(config.CHROME_IDLE_CLOSE_MIN * 60) or None)
        except queue.Empty:           # 작업 없이 한참 지남 → 자동화용 크롬 끄기
            try:
                from modules import chrome
                chrome.stop_if_hidden()
            except Exception:
                pass
            continue
        job = _jobs[jid]
        if job["status"] == "cancelled":
            continue
        job["status"], job["started"] = "running", time.time()

        def log(msg, job=job):
            job["log"].append(time.strftime("%H:%M:%S ") + str(msg))
        try:
            res = fn(job, log) or {}
            job["files"] = [str(f) for f in res.get("files", [])]
            job["proposal"] = res.get("proposal")
            job["status"] = res.get("status", "done")
        except Exception as e:
            job["status"], job["error"] = "error", str(e)
            log("❌ " + str(e))
            log(traceback.format_exc(limit=3))
        job["finished"] = time.time()
        try:
            config.DATA_DIR.mkdir(parents=True, exist_ok=True)
            row = {k: job[k] for k in ("id", "kind", "summary", "quote", "status", "files", "error", "created", "finished")}
            with HISTORY.open("a", encoding="utf-8") as f:
                f.write(json.dumps(row, ensure_ascii=False) + "\n")
        except Exception:
            pass
