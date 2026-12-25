"""INSTALL.bat 이 부른다: 음성 인식 모델 내려받기 → 자체 점검 → 클로드에 등록."""
import os, shutil, subprocess, sys
from pathlib import Path
R = Path(__file__).parent
import truststore; truststore.inject_into_ssl()
sys.stdout.reconfigure(encoding="utf-8", errors="replace")
M = R / "models" / "faster-whisper-medium"
SIZE = 1_400_000_000

b = M / "model.bin"
if not (b.is_file() and b.stat().st_size > SIZE):
    print("[3/4] 음성 인식 모델을 내려받습니다 (약 1.5GB, 몇 분에서 수십 분)...", flush=True)
    from huggingface_hub import snapshot_download
    snapshot_download("Systran/faster-whisper-medium", local_dir=M)
if b.stat().st_size < SIZE: sys.exit("모델이 덜 받아졌습니다. INSTALL.bat 을 다시 실행하세요.")
print("[3/4] 모델 준비됨")

import numpy as np, soundfile as sf
sys.path.insert(0, str(R))
from ear import music, speech
t = np.arange(22050 * 2) / 22050; f = R / "out" / "_점검.wav"; f.parent.mkdir(exist_ok=True)
sf.write(f, .3 * np.sin(2 * np.pi * 440 * t).astype("f4"), 22050)
n = music.pitch(str(f))["notes"]; f.unlink()
if not n or n[0]["midi"] != 69: sys.exit("자체 점검 실패: 음높이를 잘못 읽었습니다.")
speech.model(); print("[4/4] 자체 점검 통과 (라 음을 라로 읽음, 음성 인식 모델 열림)")

if "--no-register" in sys.argv: print("등록은 건너뜀"); sys.exit(0)
c = shutil.which("claude") or next((str(p) for p in (Path.home() / ".local/bin/claude.exe", Path(os.environ.get("APPDATA", "")) / "npm/claude.cmd") if p.is_file()), None)
if not c: sys.exit("Claude Code(claude 명령)를 찾지 못해 등록하지 못했습니다. Claude Code 를 설치한 뒤 INSTALL.bat 을 다시 실행하세요.")
subprocess.run([c, "mcp", "remove", "ear", "-s", "user"], capture_output=True)
r = subprocess.run([c, "mcp", "add", "-s", "user", "ear", "--", str(R / ".venv/Scripts/python.exe"), str(R / "server.py")], capture_output=True, text=True, encoding="utf-8", errors="replace")
if r.returncode: sys.exit("등록 실패: " + (r.stderr or r.stdout))
print("\n설치 끝! Claude 앱을 트레이 아이콘까지 완전히 껐다 켜면 쓸 수 있습니다.")
