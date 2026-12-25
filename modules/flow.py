"""구글 Flow 조작: 이미지·영상 생성 (프롬프트 그대로).

크레딧 보호:
  - 생성 버튼을 누르기 직전, 설정창의 '생성 시 N 크레딧이 사용됩니다'를 읽음.
    승인된 개당 금액보다 크면 생성하지 않고 PriceChanged 를 냄 (→ 새 금액으로 다시 승인받음).
  - 영상 다운로드는 '원본 크기'만 누름 (4K 업스케일 50크레딧은 절대 안 누름).
  - 참조 이미지가 기대한 장수만큼 안 붙으면 생성하지 않음.
기존 쇼츠 툴(flow_driver.py)에서 실제 화면으로 검증된 동작을 그대로 가져옴. 바뀐 점: 비율·개수 선택, 스타일 문구 안 붙임, 결과 전부 돌려줌.
"""
import json
import re
import time
from pathlib import Path

import config
from modules import browser, settings
from modules.selectors import FLOW as S

SEEN = config.DATA_DIR / "credits_seen.json"
LAST_COST = None          # 마지막 생성에서 화면에 표시된 총 크레딧 (표시가 없으면 None)


class SettingsError(RuntimeError):
    pass


class FlowGlitch(RuntimeError):
    """Flow 의 일시 오류 ('문제가 발생했습니다. 다시 시도해 주세요.')."""


class PriceChanged(RuntimeError):
    """화면 금액이 승인 금액보다 큼. actual_per_item 에 화면 금액(개당)."""
    def __init__(self, actual_per_item, approved_per_item):
        self.actual_per_item, self.approved_per_item = actual_per_item, approved_per_item
        super().__init__(f"Flow 화면 금액(개당 {actual_per_item:g})이 승인 금액(개당 {approved_per_item:g})보다 큽니다. 생성하지 않았습니다.")


def seen_credits():
    try:
        return json.loads(SEEN.read_text(encoding="utf-8"))
    except Exception:
        return {}


def _record(key, per_item):
    SEEN.parent.mkdir(parents=True, exist_ok=True)
    d = seen_credits()
    d[key] = per_item
    SEEN.write_text(json.dumps(d, ensure_ascii=False, indent=2), encoding="utf-8")


def price_key(kind, model=None, resolution=None):
    return f"video|{model}|{resolution}" if kind == "video" else "image"


def known_price(kind, model=None, resolution=None):
    """기록된(화면에서 읽은) 개당 단가. 없으면 config 값. (값, 확인됨여부)"""
    v = seen_credits().get(price_key(kind, model, resolution))
    if v is not None:
        return v, True
    if kind == "image":
        return config.IMAGE_CREDITS, False
    return config.VIDEO_MODELS[model]["credits"], False


def _media_srcs(page, css):
    return set(page.eval_on_selector_all(css, """els => els
        .filter(e => e.tagName !== 'IMG' || (e.naturalWidth >= 200 && e.naturalHeight >= 200))
        .map(e => e.currentSrc || e.src).filter(Boolean)"""))


def _visible_last(page, s):
    """화면에 보이는 것 중 마지막 (숨은 목록 항목은 건너뜀)."""
    for el in reversed(page.locator(s).all()):
        try:
            if el.is_visible():
                return el
        except Exception:
            pass
    return None


def _error_count(page, key="error_text"):
    """화면에 보이는 실패 문구 개수 (새로 늘었는지 비교용)."""
    n = 0
    for sel in S[key]:
        for el in page.locator(sel).all():
            try:
                n += el.is_visible()
            except Exception:
                pass
    return n


def _norm(s):
    """대시(-–—), 특수 공백 차이를 없앤 비교용 글자."""
    return re.sub(r"\s+", " ", re.sub(r"[‐-―−]", "-", s.replace("\xa0", " "))).strip().lower()


# 화면에서 글자로 요소 찾기. 버튼 안 아이콘 글자(mat-icon: 'info', 'crop_9_16' 등)는 빼고 비교.
_LABEL_JS = r"""([label, mode, scoped]) => {
  const norm = s => (s||'').replace(/\u00a0/g,' ').replace(/[\u2010-\u2015\u2212]/g,'-').replace(/\s+/g,' ').trim().toLowerCase();
  // scoped=true: '\uc124\uc815\ucc3d \uc548'\uc5d0\uc11c\ub9cc \ucc3e\uc74c. (\uccab \uc774\ubbf8\uc9c0\uac00 \uc0dd\uae30\uba74 \uc67c\ucabd \uba54\ub274\uc5d0 '\uc774\ubbf8\uc9c0' \uac00 \uc0dd\uaca8\uc11c, \ubc94\uc704\ub97c \uc548 \uc881\ud788\uba74
  //  \uc124\uc815\ucc3d\uc758 '\uc774\ubbf8\uc9c0' \ud0ed \ub300\uc2e0 \uc67c\ucabd \uba54\ub274\ub97c \ub20c\ub7ec \uc124\uc815\ucc3d\uc774 \ub2eb\ud600 \ubc84\ub9bc \u2014 \uc2e4\uc81c \ud654\uba74\uc5d0\uc11c \ud655\uc778\ub41c \uc624\ub958)
  let ROOT = document;
  if (scoped === 'menu') {
    // 열려 있는 드롭다운 메뉴 안에서만 찾음 (2026-12: 비율·모델 드롭다운 항목은 설정창 밖 오버레이에 뜸)
    const menus = [...document.querySelectorAll('[role=menu],[role=listbox]')].filter(m => { const b = m.getBoundingClientRect(); return b.width > 2 && b.height > 2; });
    if (!menus.length) return null;
    ROOT = menus[menus.length - 1];
  } else if (scoped) {
    const radio = [...document.querySelectorAll('[role=radio]')].find(r => { const b = r.getBoundingClientRect(); return b.width > 2 && b.height > 2; });
    let box = radio;
    while (box && !/\ud06c\ub808\ub527\uc774 \uc0ac\uc6a9|credits? will be used/i.test(box.textContent || '')) box = box.parentElement;
    if (!box || box === document.body || box === document.documentElement) return null;   // \uc124\uc815\ucc3d\uc774 \uc548 \uc5f4\ub824 \uc788\uc74c
    ROOT = box;
  }
  const ICON = 'mat-icon, .material-icons, .material-symbols-outlined, .material-symbols-rounded, .google-symbols, i, svg';
  const clean = el => { const c = el.cloneNode(true); c.querySelectorAll(ICON).forEach(x => x.remove()); return norm(c.textContent); };
  const want = norm(label);
  let best = null, bestLen = 1e9;
  for (const el of ROOT.querySelectorAll('*')) {
    if (el.matches(ICON) || el.closest('[role=textbox],[contenteditable=true],textarea')) continue;
    const r = el.getBoundingClientRect();
    if (r.width < 2 || r.height < 2) continue;
    const st = getComputedStyle(el);
    if (st.visibility === 'hidden' || st.display === 'none' || st.opacity === '0') continue;
    const txt = clean(el);
    let ok = mode === 'exact' ? txt === want : txt.startsWith(want);
    if (ok && mode !== 'exact') { const nx = txt.charAt(want.length); if (nx && /[a-z0-9.]/.test(nx)) ok = false; }
    if (!ok) continue;
    const len = (el.textContent || '').length;
    if (len < bestLen) { best = el; bestLen = len; }
  }
  if (!best) return null;
  const target = best.closest('button,[role=button],[role=tab],[role=option],[role=radio],[role=menuitem],li') || best;
  target.scrollIntoView({block:'nearest'});
  // ★ el.click() 은 Flow 의 x1~x4 같은 라디오에서 안 먹음(실제 화면 확인) → 위치만 돌려주고 실제 마우스로 누름
  const b = target.getBoundingClientRect();
  return {x: b.left + b.width / 2, y: b.top + b.height / 2, t: clean(target)};
}"""


def press_label(page, label, mode, scoped=False):
    """_LABEL_JS 로 찾은 요소를 실제 마우스로 누름. 눌렀으면 그 글자, 못 찾으면 None. scoped=True 면 설정창 안에서만 찾음."""
    pos = page.evaluate(_LABEL_JS, [label, mode, scoped])
    if not pos:
        return None
    page.mouse.click(pos["x"], pos["y"])
    return pos["t"] or label


_CURRENT_MODEL_JS = r"""(names) => {
  const norm = s => (s||'').replace(/\u00a0/g,' ').replace(/[\u2010-\u2015\u2212]/g,'-').replace(/\s+/g,' ').trim().toLowerCase();
  const ICON = 'mat-icon, .material-icons, .material-symbols-outlined, .google-symbols, i, svg';
  const clean = el => { const c = el.cloneNode(true); c.querySelectorAll(ICON).forEach(x => x.remove()); return norm(c.textContent); };
  for (const el of document.querySelectorAll('button,[role=button],[role=combobox],[aria-haspopup]')) {
    const r = el.getBoundingClientRect(); if (r.width < 2 || r.height < 2) continue;
    if (el.getAttribute('aria-label') === '설정 트리거') continue;
    const txt = clean(el);
    for (const n of names) if (txt.startsWith(norm(n))) return n;
  }
  return null;
}"""


def _click_label(page, labels, mode="exact", scoped=False, **fmt):
    """글자로 눌러 줌 (아이콘 글자 무시). 정확히 같은 글자 → 없으면 그 글자로 시작하는 것. scoped: 설정창 안에서만."""
    modes = [mode] if mode != "exact" else ["exact", "prefix"]
    for md in modes:
        for lab in labels:
            lab = lab.format(**fmt)
            try:
                hit = press_label(page, lab, md, scoped)
            except Exception:
                hit = None
            if hit:
                browser.pause(0.6, 1.4)
                return
    raise browser.SelectorNotFound(f"설정창에서 못 찾음: {[l.format(**fmt) for l in labels]}")


def _chip_text(page):
    """아래 설정 버튼에 보이는 글자 (예: '동영상 · 360p · 8초 crop_9_16 x1')."""
    try:
        return _norm(page.locator(S["settings_chip"][0]).first.inner_text(timeout=3000))
    except Exception:
        return ""


def _current_model(page):
    names = [m["ui_name"] for m in config.VIDEO_MODELS.values()]
    try:
        return page.evaluate(_CURRENT_MODEL_JS, names)
    except Exception:
        return None


def _set_ratio(page, ratio):
    """비율 맞추기. 2026-12 개편: 이미지 탭은 드롭다운(버튼 aria-label '가로세로 비율: 16:9' → 메뉴 항목),
    영상 탭은 16:9 / 9:16 라디오. 드롭다운 버튼이 보이면 그쪽, 아니면 예전처럼 라디오."""
    trig = page.locator(S["aspect_trigger"]).locator("visible=true")
    if not trig.count():
        _click_label(page, S["ratio"], ratio=ratio, scoped=True)
        return
    pat = rf"(?<![\d:]){re.escape(ratio)}(?![\d:])"
    cur = (trig.first.get_attribute("aria-label") or "") + " " + (trig.first.inner_text() or "")
    if re.search(pat, cur):
        return                                            # 이미 그 비율
    trig.first.click()
    browser.pause(0.6, 1.2)
    _click_label(page, S["ratio"], ratio=ratio, scoped="menu")
    trig = page.locator(S["aspect_trigger"]).locator("visible=true")
    now = (trig.first.get_attribute("aria-label") or "") if trig.count() else ""
    if now and not re.search(pat, now):
        raise browser.SelectorNotFound(f"비율이 {ratio}(으)로 안 바뀜 (지금: {now})")


def _open_settings(page):
    """설정창이 이미 열려 있으면 그대로, 아니면 아래 칩을 눌러 엶."""
    if _visible_last(page, S["cost_text"]):
        return
    browser.click(page, S["settings_chip"])
    t0 = time.time()
    while time.time() - t0 < 5 and not _visible_last(page, S["cost_text"]):
        time.sleep(0.3)


def _read_cost(page):
    el = _visible_last(page, S["cost_text"])
    if not el:
        return None
    m = re.search(r"(\d[\d,]*)", el.inner_text())
    return int(m.group(1).replace(",", "")) if m else None


def _close_overlays(page):
    """열려 있는 팝업/패널(cdk-overlay)을 닫음. 남아 있으면 프롬프트 입력칸 클릭이 가로채여 멈춤(실제 오류 확인)."""
    for _ in range(4):
        if not page.locator(".cdk-overlay-backdrop-showing").count():
            return
        page.keyboard.press("Escape")
        browser.pause(0.6, 1.0)


_THUMBS_JS = """() => { const tb = document.querySelector('[role=textbox][aria-label*="만들고 싶으신가요"]')
    || document.querySelector('[role=textbox][aria-label*="목표를 설명"]')
    || document.querySelector('.ProseMirror[role=textbox]') || document.querySelector('[role=textbox]'); let c = tb;
  for (let i = 0; i < 6 && c; i++) { if (c.querySelector("[aria-label='설정 트리거']")) break; c = c.parentElement; }
  return c ? [...c.querySelectorAll('img')].filter(i => i.getBoundingClientRect().width > 8).length : -1; }"""


def _prompt_thumbs(page):
    """프롬프트 입력칸에 붙어 있는 참조 이미지(소재) 수."""
    try:
        return page.evaluate(_THUMBS_JS)
    except Exception:
        return -1


def _clear_prompt(page):
    """프롬프트 상자에 남아 있는 참조 이미지·글을 비움. (앞 장면의 참조 이미지가 다음 장면에 섞이지 않게)"""
    for _ in range(3):
        if _prompt_thumbs(page) <= 0:
            return
        btn = page.locator(S["clear_prompt"])
        if not btn.count():
            return
        btn.first.click()
        browser.pause(0.8, 1.5)


def _asset_panel_open(page):
    return page.get_by_text(S["upload_label"], exact=True).locator("visible=true").count() > 0


def _open_asset_panel(page):
    if not _asset_panel_open(page):
        browser.click(page, S["add_ref_btn"])
        browser.pause(1, 2)


def _attach_refs(page, files, log):
    """참조 이미지를 프롬프트에 붙임. (실제 화면에서 확인한 순서)
    '+' → '애셋 검색' 패널 → '미디어 업로드'(파일 선택창) → 올린 파일이 목록에 뜸 → 목록에서 파일을 누름.
      · 첫 장: 미리보기와 '프롬프트에 추가' 버튼이 나타남 → 눌러야 붙고 패널이 닫힘
      · 이미 한 장 이상 붙어 있으면: 파일을 누르는 즉시 자동으로 붙고 패널이 닫힘 (버튼 없음)
    (붙이지 않고 두면 패널이 열린 채 남아 입력칸 클릭이 가로채여 멈춤 — 실제 오류)
    크레딧 보호: 기대한 장수가 안 붙었으면 생성하지 않고 멈춤."""
    if not files:
        return
    import pathlib
    files = [str(f) for f in files]
    names = [pathlib.Path(f).name for f in files]

    _open_asset_panel(page)
    with page.expect_file_chooser(timeout=8000) as fc:
        page.get_by_text(S["upload_label"], exact=True).locator("visible=true").first.click()
    fc.value.set_files(files)
    pane = page.locator(".cdk-overlay-pane")
    for name in names:                                   # 올린 파일이 목록에 보일 때까지 (최대 90초)
        pane.get_by_text(name, exact=True).locator("visible=true").first.wait_for(timeout=90000)
    browser.pause(1, 2)

    for i, name in enumerate(names):
        if i:                                            # 한 장 붙이면 패널이 닫힘 → 다시 열기
            _open_asset_panel(page)
        before = _prompt_thumbs(page)
        item = pane.get_by_text(name, exact=True).locator("visible=true").first   # 목록은 '최근' 순 → 방금 올린 것이 맨 위
        item.wait_for(timeout=20000)
        item.click()
        t0 = time.time()
        while time.time() - t0 < 10:
            if _prompt_thumbs(page) > before:            # 자동으로 붙음
                break
            btn = page.get_by_text(S["add_to_prompt"], exact=True).locator("visible=true")
            if btn.count():                              # 버튼이 나타나면 눌러서 붙임 (그 사이 자동으로 붙어 사라질 수도 있어서 짧게 시도)
                try:
                    btn.first.click(timeout=2500)
                except Exception:
                    pass
                browser.pause(0.6, 1.0)
            time.sleep(0.4)
        t0 = time.time()
        while page.locator(".cdk-overlay-backdrop-showing").count() and time.time() - t0 < 10:
            time.sleep(0.4)
        browser.pause(0.8, 1.5)
    _close_overlays(page)
    got = _prompt_thumbs(page)
    if got != len(files):
        raise RuntimeError(f"참조 이미지가 제대로 붙지 않았습니다 (필요 {len(files)}장, 지금 {got}장). "
                           "크레딧 보호를 위해 생성하지 않았습니다.")
    log(f"  참조 이미지 {len(files)}개 첨부")
    browser.pause(1, 2)

# ── 영상 결과: Flow 는 그리드에서 <video> 가 아니라 썸네일 이미지(flow-video-tile > img.thumbnail)로 보여줌 ──
# 파일은 타일을 열어서 '미디어 다운로드 → 원본 크기'(크레딧 없음)로 받음. (4K 업스케일은 50크레딧 → 절대 안 누름)
_VIDEO_TILES_JS = """() => [...document.querySelectorAll('flow-video-tile')].map(t => {
  const img = t.querySelector('img.thumbnail'); const host = t.closest('flow-grid-tile-container') || t;
  const txt = (host.innerText || '').replace(/\\s+/g, ' ');
  return {src: (img && img.complete && img.naturalWidth > 0) ? (img.currentSrc || img.src) : null,
          busy: /\\d+\\s*%|생성 중|Generating/i.test(txt)};
}).filter(x => x.src && !x.busy).map(x => x.src)"""

_TILE_INDEX_JS = """(src) => [...document.querySelectorAll('flow-video-tile')].findIndex(t => { const i = t.querySelector('img.thumbnail'); return i && (i.currentSrc || i.src) === src; })"""


def _video_tiles(page):
    """다 만들어진 영상 타일들의 썸네일 주소 (생성 중인 것은 제외)."""
    try:
        return page.evaluate(_VIDEO_TILES_JS)
    except Exception:
        return []


def _submit_prompt(page, prompt, log):
    _close_overlays(page)
    box = browser.find(page, S["prompt_box"])
    box.click()
    box.fill("")
    browser.pause(0.5, 1.2)
    box.fill(prompt)
    browser.pause()
    browser.click(page, S["generate_btn"])
    log("  생성 버튼 누름, 결과 기다리는 중…")


def _wait_new_video_tiles(page, before, outputs, log):
    """새 영상 타일이 나타나고(썸네일 로드·진행률 없음) 8초간 그대로일 때까지 기다림. 새 썸네일 주소 목록을 돌려줌."""
    t0 = time.time()
    stable_since, last = None, None
    glitch0 = _error_count(page, "glitch_text")
    while time.time() - t0 < config.FLOW_GEN_TIMEOUT:
        time.sleep(4)
        new = [s for s in _video_tiles(page) if s not in before]
        if new:
            if new == last:
                if stable_since and time.time() - stable_since >= 8 and (len(new) >= outputs or time.time() - stable_since >= 90):
                    return new
            else:
                last, stable_since = new, time.time()
        else:
            for sel in S["error_text"]:
                loc = page.locator(sel)
                if loc.count() and loc.first.is_visible():
                    raise RuntimeError("Flow 가 생성 실패를 표시했습니다: " + loc.first.inner_text()[:120])
            if _error_count(page, "glitch_text") > glitch0:
                raise FlowGlitch("Flow 에 잠깐 문제가 생겨 영상을 만들지 못했습니다. 다시 만들면 됩니다")
    raise TimeoutError(f"{config.FLOW_GEN_TIMEOUT}초 안에 결과가 안 나왔습니다")


def _back_to_grid(page):
    url = page.url
    if "/edit/" not in url:
        return
    back = page.locator(S["back_btn"])
    if back.count():
        back.first.click()
    else:
        page.go_back()
    t0 = time.time()
    while "/edit/" in page.url and time.time() - t0 < 10:
        page.wait_for_timeout(400)          # time.sleep 은 Playwright 이벤트(주소 변경)를 못 받아서 이걸 씀
    if "/edit/" in page.url:
        page.goto(url.split("/edit/")[0], wait_until="domcontentloaded")
    browser.pause(1.5, 2.5)


def _download_video_tile(page, src, out, log):
    """영상 타일을 열어 '미디어 다운로드 → 원본 크기' 로 저장하고 목록 화면으로 돌아옴."""
    idx = page.evaluate(_TILE_INDEX_JS, src)
    if idx is None or idx < 0:
        raise RuntimeError("Flow 화면에서 새 영상 타일을 못 찾았습니다")
    page.locator("flow-video-tile").nth(idx).click()
    t0 = time.time()
    while "/edit/" not in page.url and time.time() - t0 < 20:
        page.wait_for_timeout(400)
    if "/edit/" not in page.url:
        raise RuntimeError("영상 상세 화면이 열리지 않았습니다")
    browser.pause(2, 3)
    try:
        browser.click(page, S["media_download_btn"])
        # '원본 크기'가 들어 있고 업스케일 글자가 없는 항목만 누름 (2026-12 이미지 메뉴: '1K 원본 크기(1K)' / '2K 업스케일링됨' / '4K 업스케일링됨')
        item = None
        for cand in page.get_by_text(S["original_size_label"]).locator("visible=true").all():
            t = (cand.inner_text() or "").lower()
            if "업스케일" not in t and "upscal" not in t:
                item = cand
                break
        if item is None:
            raise browser.SelectorNotFound("다운로드 메뉴에서 '원본 크기' 항목을 못 찾음 (업스케일은 크레딧이 들어서 누르지 않았습니다)")
        with page.expect_download(timeout=180000) as dl:
            item.click()
        dl.value.save_as(str(out))
    finally:
        _back_to_grid(page)
    from modules.ffmpeg_util import duration
    if duration(out) < 1.0:
        raise RuntimeError("받은 영상 파일이 너무 짧거나 비정상입니다")




# ───────────────────────── 설정창 ─────────────────────────
def _open_new_project(page, log):
    """새 프로젝트 열기. 2026-12 Flow 개편(나노바나나 3) 뒤로는 첫 화면에 '새 프로젝트' 버튼이 없고
    아래 'Create Image' 같은 타일을 눌러야 프로젝트 화면이 열림. 예전 버튼도 남아 있으면 그걸 씀."""
    def _via_projects_tab():
        # 2026-12 실제 화면 확인: '새 프로젝트' 버튼은 홈의 '프로젝트' 탭 안에 있음 (기본 탭 '빠른 흐름' 에는 없음).
        # 'Create Image' 타일은 홈에서 입력창만 펼칠 뿐 주소가 /project 로 안 바뀌므로 아래 타일 방법은 마지막 수단.
        try:
            browser.click(page, S["home_projects_tab"], timeout=4000)
            browser.pause(1, 2)
        except browser.SelectorNotFound:
            pass
        browser.click(page, S["new_project"][:2], timeout=4000)

    tries = [("프로젝트 탭의 '새 프로젝트' 버튼", _via_projects_tab),
             ("새 프로젝트 버튼", lambda: browser.click(page, S["new_project"][:2], timeout=3000))]
    for lab in ("Create Image", "이미지 만들기", "이미지 생성"):
        tries.append((f"'{lab}' 타일", lambda lab=lab: page.get_by_text(lab, exact=True).first.click(timeout=3000)))
    last = None
    for name, act in tries:
        try:
            act()
        except Exception as e:
            last = e
            continue
        log(f"  Flow: {name} 누름")
        try:
            page.wait_for_url("**/project/**", timeout=30000)
            return
        except Exception as e:
            last = RuntimeError(f"{name} 를 눌렀지만 프로젝트 화면(/project)이 안 열림 (지금 주소 {page.url})")
            break
    raise last or RuntimeError("새 프로젝트를 여는 버튼을 못 찾음")


def _ensure_project(page, log):
    """작업 화면이 아니면: 기억해 둔 MCP 전용 Flow 프로젝트로 가거나, 새 프로젝트를 만들어 기억."""
    if "/project" in page.url and "/edit/" not in page.url:
        settings.set("flow_project_url", page.url.split("?")[0])
        return
    saved = settings.get("flow_project_url")
    if saved:
        page.goto(saved, wait_until="domcontentloaded")
        browser.pause(3, 5)
        if "/project" in page.url:
            return
    try:
        browser.click(page, S["close_popup"], timeout=2500)
    except browser.SelectorNotFound:
        pass
    log("  Flow 새 프로젝트 만들기 (다음부터 이 프로젝트를 계속 씀)")
    try:
        _open_new_project(page, log)
    except Exception as e:
        try:
            from modules import diagnose
            diagnose.run(None, log, error=f"새 프로젝트 만들기 실패: {e}")
        except Exception:
            pass
        raise SettingsError("Flow 첫 화면이 바뀌어서 '새 프로젝트' 버튼을 못 찾았습니다. "
                            "임시 해결: 크롬 창(show_browser)의 Flow 에서 프로젝트를 하나 직접 만들어 열어 두면 그 프로젝트를 계속 씁니다. "
                            f"진단 파일을 {config.ROOT / 'diagnose'} 에 저장했으니 개발자에게 보내 주세요.")
    browser.pause(3, 5)
    settings.set("flow_project_url", page.url.split("?")[0])


def _apply_settings(page, kind, params, log):
    """설정창을 열어 종류·비율·모델·화질·개수를 맞추고, 화면에 표시된 총 크레딧(없으면 None)을 돌려줌."""
    n = int(params.get("outputs", 1))
    has_refs = bool(params.get("ref_images"))
    has_res = False
    if not page.locator(S["settings_chip"][0]).locator("visible=true").count():
        # 2026-12 Flow 에이전트(채팅) 개편: 설정 칩이 없고 입력창이 채팅. 이미지는 프롬프트 문장으로 개수·비율을 지정함.
        if kind != "image":
            raise SettingsError("새 Flow 채팅 화면에서는 영상 설정을 아직 자동으로 못 맞춥니다 (이미지만 지원).")
        params["_agent"] = True
        return None
    try:
        _open_settings(page)
        if kind == "video":
            _click_label(page, S["tab_video"], scoped=True)
            _click_label(page, S["mode_ingredients"] if has_refs else S["mode_frames"], scoped=True)
        else:
            _click_label(page, S["tab_image"], scoped=True)
        _set_ratio(page, params["aspect"])
        if kind == "video":
            m = config.VIDEO_MODELS[params["model"]]
            cur = _current_model(page)
            if cur is None:
                raise browser.SelectorNotFound("모델 선택칸")
            if _norm(cur) != _norm(m["ui_name"]):
                _click_label(page, [cur], mode="prefix", scoped=True)             # 모델 드롭다운 열기 (설정창 안)
                browser.pause(0.8, 1.5)
                _click_label(page, [m["ui_name"]], mode="prefix", scoped="menu")   # 열린 메뉴에서 고르기 (2026-12: 영상 모델은 Omni 1.2 Flash / Veo 3.1 - Lite 만 보임)
                browser.pause(0.8, 1.5)
                if _norm(_current_model(page) or "") != _norm(m["ui_name"]):
                    raise browser.SelectorNotFound(f"모델이 '{m['ui_name']}'로 안 바뀜")
            has_res = page.get_by_role("radio", name=re.compile(r"^(360p|720p)")).count() > 0
            if has_res:
                _click_label(page, S["resolution"], res=params.get("resolution", "720p"), scoped=True)
        _click_label(page, S["outputs"], n=n, scoped=True)
        chip = _chip_text(page)
        if chip:
            if kind == "video" and has_res and _norm(params.get("resolution", "720p")) not in chip:
                raise browser.SelectorNotFound(f"화질이 {params.get('resolution')}(으)로 안 바뀜 (지금: {chip})")
            if f"x{n}" not in chip:
                raise browser.SelectorNotFound(f"결과물 개수가 x{n}(으)로 안 바뀜 (지금: {chip})")
        cost = _read_cost(page)
    except Exception as e:
        page.keyboard.press("Escape")
        raise SettingsError(f"Flow 설정을 자동으로 못 맞췄습니다 ({e}). 크레딧 보호를 위해 생성하지 않았습니다.")
    page.keyboard.press("Escape")
    browser.pause()
    if cost is not None:
        _record(price_key(kind, params.get("model"), params.get("resolution")), cost / max(n, 1))
    return cost


def _session(log):
    ctx = browser.attach(config.FLOW_URL, config.FLOW_HOSTS)
    page = ctx.__enter__()
    try:
        from modules import login
        login.ensure_flow(page, log)
        _ensure_project(page, log)
    except Exception:
        ctx.__exit__(None, None, None)
        raise
    return ctx, page


def _total_from_screen(kind, cost, n):
    if cost is None:
        if kind == "image":
            return None                      # 이미지 모드는 금액 표시가 없을 수 있음 → 기록값/설정값 사용
        raise SettingsError("Flow 화면에서 '생성 시 N 크레딧' 표시를 못 읽어서, 크레딧 보호를 위해 멈췄습니다.")
    return cost


# ───────────────────────── 공개 함수 ─────────────────────────
def quote(kind, params, log=print):
    """생성 없이 화면 금액만 읽음. 돌려주는 값: 개당 크레딧 (화면 표시가 없으면 None)."""
    ctx, page = _session(log)
    try:
        cost = _total_from_screen(kind, _apply_settings(page, kind, params, log), int(params.get("outputs", 1)))
        return None if cost is None else cost / max(int(params.get("outputs", 1)), 1)
    finally:
        ctx.__exit__(None, None, None)


def _check_price(kind, cost, params, approved_per_item, log):
    global LAST_COST
    n = max(int(params.get("outputs", 1)), 1)
    cost = _total_from_screen(kind, cost, n)
    LAST_COST = cost
    if cost is None:
        log("  (이미지 모드: 화면에 금액 표시 없음 → 계속)")
        return
    per = cost / n
    log(f"  Flow 표시: 생성 시 {cost} 크레딧 (개당 {per:g}, 승인 개당 {approved_per_item:g})")
    if per > approved_per_item + 1e-9:
        raise PriceChanged(per, approved_per_item)


def _save_image(page, src, out_base):
    """이미지 저장 후 실제 형식에 맞게 확장자를 고침."""
    tmp = out_base.with_suffix(".bin")
    browser.save_media(page, src, tmp)
    try:
        from PIL import Image
        with Image.open(tmp) as im:
            fmt = (im.format or "png").lower()
    except Exception:
        tmp.unlink(missing_ok=True)
        raise RuntimeError("받은 이미지 파일이 비정상입니다")
    out = out_base.with_suffix("." + {"jpeg": "jpg"}.get(fmt, fmt))
    tmp.replace(out)
    return out


def generate_image(params, out_base, approved_per_item, log=print):
    """이미지 생성 → 파일 경로 목록. out_base: 확장자 없는 경로 (뒤에 _1, _2 …). 일시 오류면 최대 5번까지 시도."""
    for left in (4, 3, 2, 1, 0):
        try:
            return _generate_image(params, out_base, approved_per_item, log)
        except FlowGlitch as e:
            if not left or LAST_COST:           # 크레딧이 드는 생성은 실패도 차감되는지 몰라서 저절로 다시 만들지 않음
                raise
            log(f"  {e} → 다시 만드는 중 (남은 시도 {left}번)")
            time.sleep(5)


def _generate_image(params, out_base, approved_per_item, log):
    n = int(params.get("outputs", 1))
    ctx, page = _session(log)
    try:
        cost = _apply_settings(page, "image", params, log)
        _check_price("image", cost, params, approved_per_item, log)
        _close_overlays(page)
        _clear_prompt(page)
        _attach_refs(page, params.get("ref_images") or [], log)
        css = S["result_image"]
        before = _media_srcs(page, css)
        prompt = params["prompt"]
        if params.get("_agent"):
            nb = page.locator("button[aria-label='새 채팅']").locator("visible=true")
            if nb.count():                      # 앞 대화 내용이 섞이지 않게 새 채팅에서 시작
                nb.first.click()
                browser.pause(1, 2)
            prompt = f"Generate exactly {n} image{'s' if n > 1 else ''} at {params['aspect']} aspect ratio. {prompt}"
        err0, glitch0 = _error_count(page), _error_count(page, "glitch_text")
        _submit_prompt(page, prompt, log)
        t0 = time.time()
        while time.time() - t0 < config.FLOW_GEN_TIMEOUT:
            time.sleep(5)
            new = _media_srcs(page, css) - before
            if new:
                t1 = time.time()
                while len(new) < n and time.time() - t1 < 90:
                    time.sleep(5)
                    new = _media_srcs(page, css) - before
                browser.pause(2, 4)
                return [_save_image(page, src, out_base.parent / f"{out_base.name}_{i}")
                        for i, src in enumerate(sorted(new)[:n], 1)]
            if _error_count(page, "glitch_text") > glitch0:
                raise FlowGlitch("Flow 에 잠깐 문제가 생겨 이미지를 만들지 못했습니다")
            if _error_count(page) > err0:       # 예전 실패 타일은 무시, 새로 생긴 실패만
                raise RuntimeError("Flow 가 생성 실패를 표시했습니다")
        raise TimeoutError(f"{config.FLOW_GEN_TIMEOUT}초 안에 결과가 안 나왔습니다")
    finally:
        ctx.__exit__(None, None, None)


def generate_video(params, out_base, approved_per_item, log=print):
    """영상 생성 → 파일 경로 목록 (원본 크기 mp4)."""
    n = int(params.get("outputs", 1))
    ctx, page = _session(log)
    try:
        cost = _apply_settings(page, "video", params, log)
        _check_price("video", cost, params, approved_per_item, log)
        _close_overlays(page)
        _clear_prompt(page)
        _attach_refs(page, params.get("ref_images") or [], log)
        before = set(_video_tiles(page))
        _submit_prompt(page, params["prompt"], log)
        new = _wait_new_video_tiles(page, before, n, log)
        log(f"  새 영상 {len(new)}개 확인 → 원본 크기로 저장 (크레딧 없음)")
        browser.pause(2, 4)
        outs = []
        for i, src in enumerate(new[:n], 1):
            out = out_base.parent / f"{out_base.name}_{i}.mp4"
            _download_video_tile(page, src, out, log)
            outs.append(out)
        return outs
    finally:
        ctx.__exit__(None, None, None)
