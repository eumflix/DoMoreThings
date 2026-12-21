"""Studio MCP 업데이트 (UPDATE.bat 이 실행). 설정·기록·만든 파일은 유지."""
import subprocess
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent))
from modules import updater  # noqa: E402


def main():
    print(updater.check_text())
    try:
        old, new = updater.update()
    except Exception as e:
        print(f"[실패] 업데이트를 받지 못했습니다: {e}")
        return 1
    print("필요한 패키지 확인 중...")
    subprocess.call([sys.executable, "-m", "pip", "install", "-q", "--disable-pip-version-check",
                     "-r", str(Path(__file__).parent / "requirements.txt")])
    try:                      # 새로 받은 skills/ 를 ~/.claude/skills 에 반영 (새 버전의 코드를 다시 불러서 씀)
        import importlib
        import config
        importlib.reload(config)
        from modules import skills_sync
        importlib.reload(skills_sync)
        print("스킬 확인 중...")
        skills_sync.ensure(log=print)
    except Exception as e:
        print(f"[알림] 스킬 설치는 건너뛰었습니다 ({e}). Claude Code 를 다시 켜면 자동으로 시도합니다.")
    print(f"\n완료: v{old} → v{new}. Claude Code 를 껐다 켜면 새 버전이 적용됩니다.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
