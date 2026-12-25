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
    # 새로 받은 코드로 마무리 (스킬 반영 · 귀 MCP 갱신). 따로 실행해야 방금 받은 새 코드가 쓰임
    if subprocess.call([sys.executable, str(Path(__file__).parent / "post_update.py")]) != 0:
        print("[알림] 스킬이나 귀 MCP 일부를 갱신하지 못했습니다. 위 내용을 확인해 주세요.")
    print(f"\n완료: v{old} → v{new}. Claude Code 를 껐다 켜면 새 버전이 적용됩니다.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
