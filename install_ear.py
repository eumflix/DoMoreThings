"""귀 MCP 설치 (INSTALL_EAR.bat 이 실행)."""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent))
if hasattr(sys.stdout, "reconfigure"):
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
from modules import ear_sync  # noqa: E402

ok, msg = ear_sync.install(log=lambda t: print(t, flush=True))
print(msg)
sys.exit(0 if ok else 1)
