"""묶음 작업: 여러 건(Flow 이미지·영상, 타입캐스트 음성)을 한 번 승인받고 서버가 차례로 생성.

- 묶음 견적(batch_quote) → 사용자 확인 → 묶음 생성(batch_generate): 승인 금액 = 견적 총액.
- 항목마다 생성 직전에 화면 금액을 다시 읽음. 견적보다 비싸면 그 항목만 '보류'하고 다음으로 넘어감.
- 실패도 자동 재시도하지 않고 '보류'. 끝나면 보류된 항목만 모아 '추가제안' 묶음 견적을 만듦.
- 참조 이미지에 "item:<id>" 를 쓰면 같은 묶음의 앞 항목 결과(첫 파일)를 참조로 붙임 (캐릭터 → 장면).
- 진행 상황은 묶음 폴더의 manifest.json 에 기록 → 대화가 끊겨도 batch_status / '이어서' 로 계속 가능.
"""
import json
import re
import threading
import time
import uuid
from pathlib import Path

import config
from modules import guard

_lock = threading.Lock()
BATCH_ROOT = config.OUTPUT_DIR / "batches"
IMG_EXT = (".png", ".jpg", ".jpeg", ".webp")


# ───────────────────────── 공통: 드라이버·입력 검사 ─────────────────────────
def driver(site):
    if config.MOCK:
        from modules import mock
        return mock
    if site == "flow":
        from modules import flow
        return flow
    from modules import typecast
    return typecast


def flow_params(kind, prompt, aspect, outputs, model, resolution, ref_images, allow_item_refs=False):
    prompt = (prompt or "").strip()
    if kind not in ("image", "video"):
        raise ValueError("kind 는 image 또는 video")
    if not prompt:
        raise ValueError("프롬프트를 적어 주세요")
    aspects = config.VIDEO_ASPECTS if kind == "video" else config.IMAGE_ASPECTS
    if aspect not in aspects:
        raise ValueError(f"{kind} 비율은 {aspects} 중 하나여야 합니다")
    if not 1 <= int(outputs) <= 4:
        raise ValueError("outputs 는 1~4")
    refs = []
    for r in ref_images or []:
        if allow_item_refs and str(r).startswith("item:"):
            refs.append(str(r))
            continue
        p = Path(r).expanduser().resolve()
        if not p.is_file() or p.suffix.lower() not in IMG_EXT:
            raise ValueError(f"참조 이미지를 찾지 못했거나 그림 파일이 아닙니다: {r}")
        refs.append(str(p))
    if len(refs) > config.MAX_REFS:
        raise ValueError(f"참조 이미지는 {config.MAX_REFS}장까지")
    params = {"prompt": prompt, "aspect": aspect, "outputs": int(outputs), "ref_images": refs}
    if kind == "video":
        if model not in config.VIDEO_MODELS:
            raise ValueError(f"model 은 {list(config.VIDEO_MODELS)} 중 하나")
        if resolution not in config.RESOLUTIONS:
            raise ValueError(f"resolution 은 {config.RESOLUTIONS} 중 하나")
        params.update(model=model, resolution="720p" if config.VIDEO_MODELS[model].get("fixed_res") else resolution)
    return params


def typecast_per_char():
    from modules import flow
    v = flow.seen_credits().get("typecast_per_char")
    return (v, True) if v is not None else (config.TYPECAST_CREDITS_PER_CHAR, False)


def price_item(it):
    """항목 하나의 (개당 단가, 단위 수, 총액, 확인됨여부)."""
    import math
    from modules import flow
    if it["site"] == "flow":
        p = it["params"]
        per, ok = flow.known_price(it["kind"], p.get("model"), p.get("resolution"))
        units = p["outputs"]
    else:
        per, ok = typecast_per_char()
        from modules import typecast
        units = typecast.count_chars(it["params"]["lines"])
    return per, units, int(math.ceil(per * units - 1e-9)), ok


def normalize_items(items):
    """사용자/Claude 가 준 항목 목록 → 검사된 항목 목록."""
    from modules import typecast
    if not items:
        raise ValueError("항목이 없습니다")
    out, seen = [], set()
    for i, raw in enumerate(items, 1):
        raw = dict(raw)
        iid = str(raw.get("id") or f"item{i:02d}")
        if not re.fullmatch(r"[0-9A-Za-z가-힣_-]{1,40}", iid):
            raise ValueError(f"항목 id '{iid}' 는 글자·숫자·_·- 만 (40자 이내)")
        if iid in seen:
            raise ValueError(f"항목 id '{iid}' 가 겹칩니다")
        seen.add(iid)
        site = raw.get("site") or ("typecast" if raw.get("kind") == "voice" else "flow")
        if site == "flow":
            params = flow_params(raw.get("kind", "image"), raw.get("prompt"), raw.get("aspect", "16:9"),
                                 raw.get("outputs", 1), raw.get("model", config.DEFAULT_VIDEO_MODEL),
                                 raw.get("resolution", "720p"), raw.get("ref_images"), allow_item_refs=True)
            for r in params["ref_images"]:
                if r.startswith("item:") and r[5:] not in seen - {iid}:
                    raise ValueError(f"항목 {iid}: 참조 '{r}' 는 앞에 있는 항목이어야 합니다 (캐릭터 → 장면 순서로)")
            out.append({"id": iid, "site": "flow", "kind": raw.get("kind", "image"), "params": params})
        elif site == "typecast":
            lines = raw.get("lines") or typecast.split_lines(raw.get("text", ""))
            if not lines:
                raise ValueError(f"항목 {iid}: 대본이 없습니다")
            out.append({"id": iid, "site": "typecast", "kind": "voice",
                        "params": {"lines": lines, "voice": raw.get("voice"), "make_srt": raw.get("make_srt", True)}})
        else:
            raise ValueError(f"항목 {iid}: site 는 flow 또는 typecast")
    return out


# ───────────────────────── manifest ─────────────────────────
def _dir(bid):
    return BATCH_ROOT / bid


def load(bid):
    p = _dir(bid) / "manifest.json"
    if not p.exists():
        raise KeyError(f"묶음 {bid} 를 찾지 못했습니다 (list_batches 로 확인)")
    return json.loads(p.read_text(encoding="utf-8"))


def save(m):
    with _lock:
        d = _dir(m["id"])
        d.mkdir(parents=True, exist_ok=True)
        (d / "manifest.json").write_text(json.dumps(m, ensure_ascii=False, indent=1), encoding="utf-8")


def list_all():
    if not BATCH_ROOT.is_dir():
        return []
    ms = []
    for d in BATCH_ROOT.iterdir():
        try:
            ms.append(load(d.name))
        except Exception:
            pass
    return sorted(ms, key=lambda m: m["created"], reverse=True)


def check_save_dir(save_dir):
    """결과를 복사해 둘 폴더 (예: 웹앱의 public/images). 절대 경로만."""
    if not save_dir:
        return None
    p = Path(save_dir).expanduser()
    if not p.is_absolute():
        raise ValueError("save_dir 는 절대 경로로 적어 주세요 (예: C:/myapp/public/images)")
    return str(p)


def copy_out(files, save_dir, log=print):
    """만든 파일을 save_dir 에도 복사 (원본은 outputs 에 그대로 보관). 복사본 경로 목록."""
    if not save_dir:
        return []
    import shutil
    d = Path(save_dir)
    d.mkdir(parents=True, exist_ok=True)
    outs = []
    for f in files:
        dst = d / Path(f).name
        shutil.copy2(f, dst)
        outs.append(str(dst))
    log(f"  복사: {d}")
    return outs


def create(name, items, save_dir=None):
    safe = re.sub(r"[^0-9A-Za-z가-힣_-]", "", (name or "").replace(" ", "_"))[:30]
    bid = time.strftime("%m%d_%H%M%S") + (f"_{safe}" if safe else "") + "_" + uuid.uuid4().hex[:4]
    m = {"id": bid, "name": name or bid, "dir": str(_dir(bid)), "save_dir": save_dir, "created": time.time(), "items": [], "rounds": []}
    for it in items:
        m["items"].append({**it, "status": "new", "files": [], "error": None, "note": None})
    save(m)
    return m


# ───────────────────────── 견적 ─────────────────────────
def quote(m, only_ids=None, note=""):
    """m 의 항목 중 아직 안 된 것(또는 only_ids)에 대해 묶음 견적을 만듦."""
    todo = [it for it in m["items"] if it["status"] != "done" and (only_ids is None or it["id"] in only_ids)]
    if not todo:
        raise ValueError("새로 만들 항목이 없습니다 (모두 완료)")
    rows, total = [], 0
    for it in todo:
        per, units, credits, ok = price_item(it)
        rows.append({"id": it["id"], "per_item": per, "units": units, "credits": credits, "confirmed": ok})
        total += credits
    q = guard.new_quote("batch", "batch", {"batch": m["id"], "items": rows}, total, 1, all(r["confirmed"] for r in rows), note=note)
    return q


def quote_text(m, q):
    by = {it["id"]: it for it in m["items"]}
    lines = [f"묶음 견적 {q['id']} (묶음 {m['id']}): {len(q['params']['items'])}건, 예상 총 {q['credits']} 크레딧"]
    if q.get("note"):
        lines.append(q["note"])
    for r in q["params"]["items"]:
        it = by[r["id"]]
        p = it["params"]
        if it["site"] == "flow":
            desc = (f"Flow {'이미지' if it['kind'] == 'image' else '영상'} {p['aspect']} x{p['outputs']}"
                    + (f" {config.VIDEO_MODELS[p['model']]['label']}" if it["kind"] == "video" else "")
                    + (f" 참조{len(p['ref_images'])}" if p["ref_images"] else ""))
        else:
            desc = f"타입캐스트 {r['units']}자 {p.get('voice') or '기본 목소리'}"
        lines.append(f"  - {r['id']}: {desc} → {r['credits']}{'' if r['confirmed'] else ' (추정)'}"
                     + (f"  [이전: {it['note']}]" if it.get("note") else ""))
    lines.append("생성 직전에 항목마다 화면 금액을 다시 확인하고, 비싸지면 그 항목만 보류합니다.")
    lines.append(f"→ 사용자가 확인하면 batch_generate(quote_id='{q['id']}', approved_credits={q['credits']})")
    return "\n".join(lines)


# ───────────────────────── 실행 ─────────────────────────
def _resolve_refs(m, refs):
    out = []
    by = {it["id"]: it for it in m["items"]}
    for r in refs:
        if r.startswith("item:"):
            dep = by.get(r[5:])
            files = [f for f in (dep or {}).get("files", []) if f.lower().endswith(IMG_EXT)]
            if not dep or dep["status"] != "done" or not files:
                raise LookupError(f"참조할 항목 {r[5:]} 의 이미지가 아직 없습니다")
            out.append(files[0])
        else:
            out.append(r)
    return out


def _set(m, it, **kw):
    it.update(kw)
    save(m)


def run(m, q, job, log, auto=False):
    """승인된 묶음 견적 q 로 항목들을 차례로 생성. 결과 dict (files, proposal, status).
    auto=True(사후 보고 모드): 화면 금액이 견적과 달라도 보류하지 않고 만들고, 실제 금액을 기록."""
    rows = {r["id"]: r for r in q["params"]["items"]}
    rnd = {"quote": q["id"], "credits": q["credits"], "started": time.time(), "spent": 0}
    m["rounds"].append(rnd)
    save(m)
    d = Path(m["dir"])
    all_files, held = [], []
    for it in m["items"]:
        if it["id"] not in rows:
            continue
        if job.get("stop"):
            _set(m, it, status="held", note="사용자가 중간에 멈춤 (크레딧 안 씀)")
            held.append(it["id"])
            continue
        r = rows[it["id"]]
        if it["status"] == "done":                      # 다른 견적으로 이미 만든 항목 → 다시 만들지 않음 (크레딧 안 씀)
            log(f"[{it['id']}] 이미 완료 → 건너뜀")
            continue
        _set(m, it, status="running", error=None)
        log(f"[{it['id']}] 시작 ({r['credits']} 크레딧 승인)")
        mark = len(job["log"])
        drv = driver(it["site"])
        if hasattr(drv, "LAST_COST"):
            drv.LAST_COST = None
        try:
            if it["site"] == "flow":
                params = {**it["params"], "ref_images": _resolve_refs(m, it["params"]["ref_images"])}
                fn = drv.generate_image if it["kind"] == "image" else drv.generate_video
                files = fn(params, d / it["id"], float("inf") if auto else r["per_item"], log)
            else:
                gen = drv.typecast_generate if config.MOCK else drv.generate
                mp3 = d / f"{it['id']}.mp3"
                srt = d / f"{it['id']}.srt" if it["params"].get("make_srt") else None
                gen(it["params"]["lines"], mp3, srt, 10 ** 9 if auto else r["credits"], log=log, voice=it["params"].get("voice"))
                files = [mp3] + ([srt] if srt and srt.exists() else [])
        except LookupError as e:
            _set(m, it, status="held", error=str(e), note="앞 항목이 없어 건너뜀 (크레딧 안 씀)")
            held.append(it["id"])
            log(f"[{it['id']}] 보류: {e}")
            continue
        except Exception as e:
            if type(e).__name__ == "PriceChanged":
                actual = getattr(e, "actual_per_item", None) or getattr(e, "actual", None)
                from modules import flow                 # 다음 견적이 실제 금액으로 나오게 기록
                if it["site"] == "typecast":             # 타입캐스트는 결제 창 총액 → 글자당 단가
                    flow._record("typecast_per_char", actual / max(r["units"], 1))
                else:
                    p = it["params"]
                    flow._record(flow.price_key(it["kind"], p.get("model"), p.get("resolution")), actual)
                _set(m, it, status="held", error=str(e), note=f"화면 금액이 견적보다 큼 (견적 {r['credits']})")
                held.append(it["id"])
                log(f"[{it['id']}] 보류: {e}")
                continue
            spent_maybe = any(k in l for l in job["log"][mark:] for k in ("생성 버튼 누름", "Download 누름"))
            if spent_maybe:
                guard.record(it["site"], r["credits"], q["id"], job["id"], [], note=f"{m['id']}/{it['id']} 생성 뒤 실패 — 크레딧이 쓰였을 수 있음")
                rnd["spent"] += r["credits"]
            _set(m, it, status="held", error=str(e),
                 note="생성 뒤 실패 (크레딧이 쓰였을 수 있음, 화면 확인 필요)" if spent_maybe else "생성 전 실패 (크레딧 안 씀)")
            held.append(it["id"])
            log(f"[{it['id']}] 실패 → 보류: {e}")
            continue
        files = [str(f) for f in files]
        copies = copy_out(files, m.get("save_dir"), log)
        used = getattr(drv, "LAST_COST", None)
        used = r["credits"] if used is None else used
        guard.record(it["site"], used, q["id"], job["id"], files + copies,
                     note=f"{m['id']}/{it['id']}" + (f" (견적 {r['credits']})" if used != r["credits"] else ""))
        rnd["spent"] += used
        all_files += files
        _set(m, it, status="done", files=files, copies=copies, note=None)
        log(f"[{it['id']}] 완료: {', '.join(Path(f).name for f in files)}")
    rnd["finished"] = time.time()
    save(m)
    proposal = None
    if held:
        try:
            proposal = quote(m, only_ids=set(held), note="[추가제안] 보류된 항목만 다시 견적했습니다. 사용자에게 다시 확인받으세요.")
        except Exception as e:
            log(f"추가제안 견적을 만들지 못함: {e}")
    return {"files": all_files, "proposal": proposal, "status": "done" if not held else "partial"}


def status_text(m, job=None):
    icon = {"done": "✅", "running": "⏳", "held": "⏸", "new": "·"}
    cnt = {}
    for it in m["items"]:
        cnt[it["status"]] = cnt.get(it["status"], 0) + 1
    spent = sum(r.get("spent", 0) for r in m["rounds"])
    lines = [f"묶음 {m['id']} ({m['name']}): " + ", ".join(f"{k} {v}" for k, v in cnt.items()) + f" · 이 묶음 사용 {spent} 크레딧",
             f"폴더: {m['dir']}" + (f" (복사: {m['save_dir']})" if m.get("save_dir") else "")]
    for it in m["items"]:
        lines.append(f"  {icon.get(it['status'], '?')} {it['id']} [{it['status']}]"
                     + (f" {', '.join(Path(f).name for f in it['files'])}" if it["files"] else "")
                     + (f" — {it['note']}" if it.get("note") else "")
                     + (f" ({it['error'][:120]})" if it.get("error") and it["status"] != "done" else ""))
    return "\n".join(lines)
