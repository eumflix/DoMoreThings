"""귀 MCP(소리 분석) 설치·코드 갱신. 원본은 이 저장소의 ear_mcp/ 폴더.

- 이미 다른 폴더에 설치해 둔 PC 는 그 폴더(~/.claude.json 의 mcpServers.ear)의 코드만 새것으로 바꿈.
  음성 인식 모델·전용 파이썬(약 2.2GB)은 다시 받지 않음. 바뀌는 파일은 그 폴더의 _backup/ 에 보관.
- 설치하지 않은 PC 에는 자동으로 깔지 않음 (용량이 커서). install() 이나 INSTALL_EAR.bat 로 설치.
"""
import hashlib
import json
import os
import shutil
import subprocess
import sys
import time
from pathlib import Path

import config

SRC = Path(config.ROOT) / "ear_mcp"
UV = "uv==0.14.0"
CODE = (".py", ".txt", ".md", ".bat")


def registered_dir():
    """클로드에 등록된 귀 MCP 폴더. 없으면 None"""
    try:
        d = json.loads((Path.home() / ".claude.json").read_text(encoding="utf-8"))
        for a in d["mcpServers"]["ear"]["args"]:
            if str(a).lower().endswith("server.py"):
                return Path(a).parent
    except (OSError, ValueError, KeyError, TypeError):
        pass
    return None


def _files(src):
    skip = {"bin", "models", ".venv", "python", ".cache", "out", "yt_tmp", "_backup", "__pycache__"}
    for p in sorted(src.rglob("*")):
        rel = p.relative_to(src)
        if p.is_file() and not skip & set(rel.parts) and (p.suffix in CODE or p.name == "VERSION"):
            yield rel


def _norm(p):
    return p.read_bytes().replace(b"\r\n", b"\n")


def _req(d):
    return hashlib.sha1(_norm(d / "requirements.txt")).hexdigest()


def _env(d):
    return {**os.environ, "UV_PYTHON_INSTALL_DIR": str(d / "python"), "UV_CACHE_DIR": str(d / ".cache"), "UV_LINK_MODE": "copy",
            "UV_NATIVE_TLS": "1", "PYTHONUTF8": "1", "EAR_NOPAUSE": "1"}


def sync(log=print, dst=None, src=None):
    """설치된 귀 MCP 의 코드를 저장소 것과 맞춤. 돌려주는 값: 'none'(미설치) | 'same' | 'updated' | '실패: …'"""
    src = Path(src or SRC)
    dst = Path(dst) if dst else registered_dir()
    if not dst or not (dst / "server.py").is_file() or not (src / "server.py").is_file():
        return "none"
    try:
        stamp = dst / ".req_ok"
        want = _req(src)
        # 표식이 없는 예전 설치본: 지금 requirements 가 같으면 이미 맞게 깔린 것
        had = stamp.read_text().strip() if stamp.is_file() else (_req(dst) if (dst / "requirements.txt").is_file() else "")
        changed = []
        if src.resolve() != dst.resolve():
            changed = [r for r in _files(src) if not (dst / r).is_file() or _norm(src / r) != _norm(dst / r)]
            bak = dst / "_backup" / time.strftime("%Y%m%d_%H%M%S")
            for r in changed:
                if (dst / r).is_file():
                    (bak / r).parent.mkdir(parents=True, exist_ok=True)
                    shutil.copy2(dst / r, bak / r)
                (dst / r).parent.mkdir(parents=True, exist_ok=True)
                shutil.copyfile(src / r, dst / r)
        if had != want:
            stamp.write_text("retry")          # 중간에 실패하면 다음 업데이트 때 다시 시도
            log("  귀 MCP: 필요한 패키지를 맞추는 중...")
            r = subprocess.run([str(dst / "bin/uv.exe"), "pip", "install", "--python", str(dst / ".venv/Scripts/python.exe"), "--only-binary", ":all:",
                                "-r", str(dst / "requirements.txt")], env=_env(dst), capture_output=True, text=True, encoding="utf-8", errors="replace", timeout=900)
            if r.returncode:
                return "실패: 패키지를 맞추지 못했습니다. Claude 앱을 끄고 UPDATE.bat 을 다시 실행해 주세요. " + r.stderr[-200:]
        stamp.write_text(want)
        return "updated" if changed or had != want else "same"
    except (OSError, subprocess.SubprocessError) as e:
        return f"실패: {e}"


def install(log=print, register=True):
    """귀 MCP 새로 설치 (인터넷, 약 2.2GB). 이미 있으면 코드만 갱신. 돌려주는 값: (성공, 안내)"""
    d = registered_dir()
    if d and (d / ".venv/Scripts/python.exe").is_file() and (d / "server.py").is_file():
        res = sync(log)
        return not res.startswith("실패"), f"귀 MCP 는 이미 설치돼 있습니다 ({d}, {res})"
    if shutil.disk_usage(SRC).free < 4 * 1024 ** 3:
        return False, "디스크에 빈 공간이 4GB 이상 필요합니다."
    uv = SRC / "bin" / "uv.exe"
    if not uv.is_file():
        log("설치 도구(uv)를 받는 중...")
        tmp = SRC / ".cache" / "uv_pkg"
        r = subprocess.run([sys.executable, "-m", "pip", "install", "-q", "--disable-pip-version-check", "--no-deps", "--only-binary", ":all:",
                            "--upgrade", "--target", str(tmp), UV], capture_output=True, text=True, encoding="utf-8", errors="replace")
        got = next(tmp.rglob("uv.exe"), None)
        if r.returncode or not got:
            return False, "설치 도구(uv)를 받지 못했습니다: " + r.stderr[-300:]
        uv.parent.mkdir(exist_ok=True)
        shutil.copy2(got, uv)
    log("귀 MCP 설치 중 (약 2.2GB, 몇 분에서 수십 분)...")
    r = subprocess.run(["cmd", "/c", str(SRC / "INSTALL.bat")] + ([] if register else ["--no-register"]), cwd=SRC, env=_env(SRC), stdin=subprocess.DEVNULL, capture_output=True,
                       text=True, encoding="utf-8", errors="replace")
    if r.returncode:
        return False, "귀 MCP 설치에 실패했습니다:\n" + "\n".join((r.stdout + r.stderr).strip().splitlines()[-8:])
    (SRC / ".req_ok").write_text(_req(SRC))
    return True, f"귀 MCP 를 설치했습니다 ({SRC}). Claude 앱을 완전히 껐다 켜면 쓸 수 있습니다."
