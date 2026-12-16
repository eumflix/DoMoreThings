"""화면 진단: Flow·타입캐스트 탭의 버튼·입력칸 목록과 스크린샷을 저장.
이 파일을 Claude 에게 보내면 selectors.py 를 정확히 맞출 수 있음. (크레딧 0, 클릭 안 함)"""
import time
from pathlib import Path

import config

JS = r"""() => {
  const sel = 'button, a, input, textarea, select, [role], [contenteditable="true"], [aria-label], video, img';
  const out = [];
  for (const el of document.querySelectorAll(sel)) {
    const r = el.getBoundingClientRect();
    if (r.width < 2 || r.height < 2) continue;
    const st = getComputedStyle(el);
    if (st.visibility === 'hidden' || st.display === 'none') continue;
    const txt = (el.innerText || el.value || '').replace(/\s+/g, ' ').trim().slice(0, 60);
    out.push([el.tagName.toLowerCase(), el.getAttribute('role') || '', el.getAttribute('aria-label') || '',
              el.getAttribute('placeholder') || '', el.getAttribute('type') || '', txt,
              (el.tagName === 'VIDEO' || el.tagName === 'IMG') ? (el.currentSrc || el.src || '').slice(0, 80) : '',
              Math.round(r.x) + ',' + Math.round(r.y) + ' ' + Math.round(r.width) + 'x' + Math.round(r.height)]);
  }
  return out;
}"""


def run(project=None, log=print, error=None):
    from playwright.sync_api import sync_playwright
    outdir = config.ROOT / "diagnose"
    outdir.mkdir(exist_ok=True)
    stamp = time.strftime("%m%d_%H%M%S")
    with sync_playwright() as p:
        br = p.chromium.connect_over_cdp(config.CDP_URL)
        pages = [pg for ctx in br.contexts for pg in ctx.pages]
        lines = [f"진단 시각 {stamp}"]
        if error:
            lines += ["", "★ 멈춘 이유:", str(error), ""]
        lines += [f"열린 탭 {len(pages)}개", ""]
        for i, pg in enumerate(pages):
            site = ("flow" if any(h in pg.url for h in config.FLOW_HOSTS) else
                    "typecast" if any(h in pg.url for h in config.TYPECAST_HOSTS) else None)
            lines.append(f"[탭 {i}] {pg.url}")
            if not site:
                continue
            shot = outdir / f"{stamp}_{site}_{i}.png"
            try:
                pg.screenshot(path=str(shot), timeout=10000)
            except Exception:
                shot = Path("(스크린샷 실패)")
            try:
                items = pg.evaluate(JS)
            except Exception as e:
                lines.append(f"  (읽기 실패: {e})")
                continue
            lines.append(f"  제목: {pg.title()}   스크린샷: {shot.name}")
            lines.append("  태그 | role | aria-label | placeholder | type | 글자 | src | 위치")
            for it in items:
                lines.append("  " + " | ".join(it))
            lines.append("")
    out = outdir / f"{stamp}_진단.txt"
    out.write_text("\n".join(lines), encoding="utf-8")
    log(f"🔍 진단 저장: {out}")
    log("   → 이 txt 파일과 png 를 Claude 에게 보내 주세요")
    try:
        import os
        os.startfile(outdir)          # Windows: 폴더 열기
    except Exception:
        pass
    return out
