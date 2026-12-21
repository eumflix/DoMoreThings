"""Studio MCP 설치 (INSTALL.bat 이 실행). 여러 번 실행해도 안전합니다."""
import os
import shutil
import subprocess
import sys
from pathlib import Path

HERE = Path(__file__).parent.resolve()
sys.path.insert(0, str(HERE))


def step(t):
    print(f"\n== {t} ==")


def winget(pkg_id):
    if not shutil.which("winget"):
        return False
    return subprocess.call(["winget", "install", "-e", "--id", pkg_id, "--silent",
                            "--accept-package-agreements", "--accept-source-agreements"]) == 0


def find_claude():
    c = shutil.which("claude")
    if c:
        return c
    for p in (Path.home() / ".local" / "bin" / "claude.exe", Path.home() / ".local" / "bin" / "claude",
              Path(os.environ.get("APPDATA", "")) / "npm" / "claude.cmd"):
        if p.is_file():
            return str(p)
    return None


def main():
    problems = []
    if sys.version_info < (3, 10):
        print(f"[실패] Python 3.10 이상이 필요합니다 (지금 {sys.version.split()[0]}).")
        return 1

    step("1/6 파이썬 패키지")
    if subprocess.call([sys.executable, "-m", "pip", "install", "-q", "--disable-pip-version-check",
                        "-r", str(HERE / "requirements.txt")]) != 0:
        print("[실패] 패키지 설치에 실패했습니다. 인터넷 연결을 확인하고 다시 실행해 주세요.")
        return 1
    print("완료")

    step("2/6 ffmpeg (자막·미리보기용)")
    import config  # noqa: E402  (winget 경로를 PATH 에 붙여 줌)
    if not shutil.which("ffmpeg"):
        print("ffmpeg 설치 중 (winget)...")
        winget("Gyan.FFmpeg")
        config._extend_path()
    if shutil.which("ffmpeg"):
        print("완료")
    else:
        problems.append("ffmpeg 를 설치하지 못했습니다 (없어도 이미지·영상·음성 생성은 됩니다). 수동: winget install Gyan.FFmpeg")

    step("3/6 크롬")
    from modules import chrome  # noqa: E402
    if not chrome._chrome_exe():
        print("크롬 설치 중 (winget)...")
        winget("Google.Chrome")
    if chrome._chrome_exe():
        print("완료")
    else:
        problems.append("크롬을 찾지 못했습니다. https://www.google.com/chrome 에서 설치해 주세요.")

    step("4/6 Claude Code")
    claude = find_claude()
    if not claude:
        print("Claude Code 가 없습니다. 공식 설치 명령을 실행합니다 (PowerShell: irm https://claude.ai/install.ps1 | iex)")
        if os.name == "nt":
            subprocess.call(["powershell", "-NoProfile", "-ExecutionPolicy", "Bypass", "-Command",
                             "irm https://claude.ai/install.ps1 | iex"])
        claude = find_claude()
    if claude:
        print(f"완료 ({claude})")
    else:
        problems.append("Claude Code 를 설치하지 못했습니다. https://claude.com/claude-code 안내대로 설치한 뒤 INSTALL.bat 을 다시 실행해 주세요.")

    step("5/6 Claude Code 에 등록")
    if claude:
        subprocess.call([claude, "mcp", "remove", "studio", "--scope", "user"],
                        stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
        rc = subprocess.call([claude, "mcp", "add", "studio", "--scope", "user", "--",
                              sys.executable, str(HERE / "server.py")])
        if rc == 0:
            print("완료 (모든 폴더의 Claude Code 에서 쓸 수 있습니다)")
            from modules import cc_perms, prefs  # noqa: E402
            cc_perms.apply_mode(prefs.mode() or "confirm")   # 크레딧 안 드는 도구는 허용 창 없이
            from modules import cc_memory  # noqa: E402
            cc_memory.ensure()                                # Claude 가 '도구 없음'이라고 하지 않게
        else:
            problems.append("Claude Code 등록에 실패했습니다. 직접 실행: "
                            f'claude mcp add studio --scope user -- "{sys.executable}" "{HERE / "server.py"}"')
    else:
        problems.append("Claude Code 가 없어 등록을 건너뛰었습니다.")

    step("6/6 스킬 설치 (opera-style, puppet-style, script-shorts)")
    try:
        from modules import skills_sync  # noqa: E402
        res = skills_sync.ensure(log=print)
        print("완료" if res else "설치할 스킬이 없습니다")
    except Exception as e:
        problems.append(f"스킬 설치에 실패했습니다 ({e}). 나중에 UPDATE.bat 을 실행하거나 skills 폴더를 ~/.claude/skills 에 직접 복사해 주세요.")

    print("\n" + "=" * 50)
    if problems:
        print("남은 문제:")
        for p in problems:
            print(" - " + p)
    else:
        print("설치 완료!")
    print("\n다음: Claude Code 를 열고 하고 싶은 걸 그냥 말하세요 (예: '고양이 이미지 만들어 줘').")
    print("      처음 한 번은 Claude 가 설정(로그인 점검)부터 안내합니다.")
    return 0 if not problems else 2


if __name__ == "__main__":
    sys.exit(main())
