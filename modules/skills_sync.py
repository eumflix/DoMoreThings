"""저장소의 skills/ 폴더(opera-style, puppet-style …)를 Claude Code 전역 스킬 폴더(~/.claude/skills)에 설치·갱신.

- INSTALL.bat(install.py), UPDATE.bat(update.py), 서버 시작 때 불러도 안전합니다 (바뀐 게 없으면 아무것도 안 함).
- 이미 같은 이름의 스킬이 있으면 ~/.claude/skills_backup/ 에 백업한 뒤 바꿉니다
  (백업을 skills/ 안에 두면 같은 이름의 스킬이 둘로 잡히므로 밖에 둡니다).
- 스킬 문서·코드에 적힌 'C:\\Users\\USER' 는 이 PC 의 사용자 폴더로 바꿔 넣습니다.
- 설치한 스킬 폴더에 .studio_skill 표식(Studio 버전·내용 해시)을 남겨, 같은 내용이면 건너뜁니다.
"""
import hashlib
import re
import shutil
import time
from pathlib import Path

import config

SRC = Path(config.ROOT) / "skills"
MARK = ".studio_skill"
TEXT_EXT = {".md", ".py", ".txt", ".json", ".bat", ".yml", ".yaml"}
SKIP_DIRS = {"__pycache__"}
_HOME_RE = re.compile(r"C:([\\/]+)Users\1USER", re.I)


def dst_root():
    return Path.home() / ".claude" / "skills"


def backup_root():
    return Path.home() / ".claude" / "skills_backup"


def _files(d):
    for p in sorted(d.rglob("*")):
        if p.is_file() and not (SKIP_DIRS & set(p.relative_to(d).parts)):
            yield p


def _digest(d):
    h = hashlib.sha1()
    for p in _files(d):
        h.update(str(p.relative_to(d)).replace("\\", "/").encode("utf-8"))
        h.update(p.read_bytes())
    return h.hexdigest()


def _digest_dst(d):
    h = hashlib.sha1()
    for p in _files(d):
        if p.name != MARK:
            h.update(str(p.relative_to(d)).replace("\\", "/").encode("utf-8"))
            h.update(p.read_bytes())
    return h.hexdigest()


def _localize(text, home):
    """C:\\Users\\USER (또는 C:/Users/USER) → 이 PC 의 사용자 폴더 (슬래시 모양은 원문 유지)."""
    fwd = str(home).replace("\\", "/")

    def rep(m):
        return fwd.replace("/", m.group(1))       # 원문의 구분자('\\', '\\\\', '/')를 그대로 씀
    return _HOME_RE.sub(rep, text)


def install_one(src, dst_base, home, backup_base):
    """스킬 하나 설치. 돌려주는 값: 'installed' | 'updated' | 'same'."""
    name = src.name
    dst = dst_base / name
    digest = _digest(src) + "|" + str(home)
    mark = dst / MARK
    if dst.exists() and mark.exists() and mark.read_text(encoding="utf-8").split("\n")[0] == digest:
        return "same"
    existed = dst.exists()
    edited = False
    if existed:
        old = mark.read_text(encoding="utf-8").split("\n") if mark.exists() else []
        edited = len(old) < 3 or not old[2] or old[2] != _digest_dst(dst)     # 깔아 준 뒤 이 PC 에서 고쳤나 (표식이 없으면 알 수 없어 고친 것으로 봄)
        backup_base.mkdir(parents=True, exist_ok=True)
        bak = backup_base / f"{name}.{time.strftime('%Y%m%d_%H%M%S')}"
        while bak.exists():
            bak = bak.with_name(bak.name + "_")
        shutil.copytree(dst, bak)
        shutil.rmtree(dst)
    for p in _files(src):
        out = dst / p.relative_to(src)
        out.parent.mkdir(parents=True, exist_ok=True)
        if p.suffix.lower() in TEXT_EXT:
            raw = p.read_bytes()
            try:
                txt = raw.decode("utf-8")
            except UnicodeDecodeError:
                out.write_bytes(raw)
                continue
            new = _localize(txt, home)
            out.write_bytes(new.encode("utf-8"))      # 줄바꿈·BOM 은 원문 그대로 (바이트 단위로 씀)
        else:
            shutil.copy2(p, out)
    mark.write_text(digest + "\n" + config.VERSION + "\n" + _digest_dst(dst) + "\n", encoding="utf-8")
    if edited:
        return f"updated (이 PC 에서 고친 내용이 있었다면 여기 보관: {bak})"
    return "updated" if existed else "installed"


def ensure(log=None, dst_base=None, home=None, backup_base=None):
    """skills/ 안의 모든 스킬을 설치·갱신. 돌려주는 값: {스킬이름: 결과}. 실패해도 예외를 밖으로 내지 않음."""
    out = {}
    if not SRC.is_dir():
        return out
    dst_base = Path(dst_base) if dst_base else dst_root()
    home = Path(home) if home else Path.home()
    backup_base = Path(backup_base) if backup_base else backup_root()
    for d in sorted(SRC.iterdir()):
        if not (d.is_dir() and (d / "SKILL.md").exists()):
            continue
        try:
            out[d.name] = install_one(d, dst_base, home, backup_base)
        except Exception as e:                      # 한 스킬이 실패해도 나머지는 계속
            out[d.name] = f"실패: {e}"
        if log:
            log(f"  {d.name}: {out[d.name]}")
    return out
