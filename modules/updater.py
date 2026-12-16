"""업데이트: 깃허브 저장소(config.REPO)의 최신 코드를 받아 덮어씀.
사용자 자료(settings.json, data/, outputs/, diagnose/)는 건드리지 않음."""
import io
import shutil
import urllib.request
import zipfile
from pathlib import Path

import config

KEEP = {"settings.json", "data", "outputs", "diagnose", ".git"}


def _get(url, timeout=20):
    req = urllib.request.Request(url, headers={"User-Agent": "studio-mcp-updater"})
    with urllib.request.urlopen(req, timeout=timeout) as r:
        return r.read()


def _ver(s):
    try:
        return tuple(int(x) for x in s.strip().split("."))
    except ValueError:
        return (0,)


def latest():
    return _get(f"https://raw.githubusercontent.com/{config.REPO}/{config.REPO_BRANCH}/VERSION", 10).decode().strip()


def check_text():
    cur = config.VERSION
    if config.REPO.startswith("OWNER/"):
        return f"Studio MCP v{cur} (업데이트 저장소가 아직 설정되지 않았습니다)"
    try:
        new = latest()
    except Exception as e:
        return f"Studio MCP v{cur} · 새 버전 확인 실패 ({e})"
    if _ver(new) > _ver(cur):
        return (f"Studio MCP v{cur} → 새 버전 v{new} 이 있습니다. 설치 폴더의 UPDATE.bat 을 실행한 뒤 "
                "Claude Code 를 다시 켜 주세요. (설정·기록·만든 파일은 그대로 남습니다)")
    return f"Studio MCP v{cur} · 최신 버전입니다."


def update(log=print):
    """최신 zip 을 받아 코드만 덮어씀. 돌려주는 값: (이전 버전, 새 버전)."""
    url = f"https://codeload.github.com/{config.REPO}/zip/refs/heads/{config.REPO_BRANCH}"
    log(f"받는 중: {url}")
    data = _get(url, 120)
    root = Path(config.ROOT)
    with zipfile.ZipFile(io.BytesIO(data)) as z:
        names = z.namelist()
        top = names[0].split("/")[0] + "/"
        for n in names:
            rel = n[len(top):]
            if not rel or rel.split("/")[0] in KEEP:
                continue
            dest = root / rel
            if n.endswith("/"):
                dest.mkdir(parents=True, exist_ok=True)
                continue
            dest.parent.mkdir(parents=True, exist_ok=True)
            with z.open(n) as src, open(dest, "wb") as out:
                shutil.copyfileobj(src, out)
    new = (root / "VERSION").read_text(encoding="utf-8").strip()
    return config.VERSION, new
