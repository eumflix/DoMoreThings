"""새 코드를 받은 뒤 마무리: 스킬을 ~/.claude/skills 에, 귀 MCP 코드를 설치된 폴더에 반영. 여러 번 실행해도 안전합니다."""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent))
if hasattr(sys.stdout, "reconfigure"):
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
from modules import ear_sync, skills_sync  # noqa: E402


def main():
    print("스킬 확인 중...")
    bad = [n for n, r in skills_sync.ensure(log=print).items() if r.startswith("실패")]
    res = ear_sync.sync()
    print("  귀 MCP:", {"none": "설치 안 됨 (INSTALL_EAR.bat 로 설치)", "same": "최신", "updated": "새 코드로 바꿈"}.get(res, res))
    return 1 if bad or res.startswith("실패") else 0


if __name__ == "__main__":
    sys.exit(main())
