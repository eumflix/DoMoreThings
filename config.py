"""설정은 전부 여기. (MCP 서버: Flow 이미지·영상 + 타입캐스트 음성)"""
import os
from pathlib import Path

ROOT = Path(__file__).parent
VERSION = (ROOT / "VERSION").read_text(encoding="utf-8").strip() if (ROOT / "VERSION").exists() else "0.0.0"
REPO = "eumflix/DoMoreThings"         # 업데이트를 받아 올 깃허브 저장소 (owner/name)
REPO_BRANCH = "main"


def _extend_path():
    """winget 으로 막 설치한 ffmpeg 가 PATH 에 아직 안 잡혀 있어도 찾도록 (창을 다시 열 필요 없게)."""
    la = os.environ.get("LOCALAPPDATA")
    if not la:
        return
    extra = [Path(la) / "Microsoft" / "WinGet" / "Links"]
    pk = Path(la) / "Microsoft" / "WinGet" / "Packages"
    if pk.exists():
        extra += [e.parent for e in pk.glob("Gyan.FFmpeg*/**/bin/ffmpeg.exe")][:1]
    for d in extra:
        if d.exists() and str(d) not in os.environ.get("PATH", ""):
            os.environ["PATH"] = str(d) + os.pathsep + os.environ.get("PATH", "")


_extend_path()
OUTPUT_DIR = Path(os.environ.get("STUDIO_OUTPUT_DIR") or (ROOT / "outputs"))   # 만든 파일이 쌓이는 곳 (날짜별 폴더)
DATA_DIR = ROOT / "data"                       # 견적·작업·크레딧 기록

# ── 연습 모드: 1 이면 Flow·타입캐스트 대신 가짜 파일 (크레딧 0). MCP 설정의 env 에 STUDIO_MOCK=1 ──
MOCK = os.environ.get("STUDIO_MOCK", "0") == "1"

# ── 브라우저 (start_chrome.py 로 띄운 자동화용 크롬에 붙음) ──
CDP_URL = "http://127.0.0.1:9222"
FLOW_URL = "https://flow.google.com/"
FLOW_HOSTS = ("flow.google.com", "labs.google")
FLOWMUSIC_URL = "https://www.flowmusic.app/"
FLOWMUSIC_HOSTS = ("flowmusic.app",)
TYPECAST_HOSTS = ("typecast.ai",)
TYPECAST_URL = "https://app.typecast.ai/en/dashboard"   # 영어 화면 고정: 코드가 찾는 글자(Create new · Download …)가 영어 기준 (한국어 /ko/ 는 '새로 만들기'·'다운로드')
# 자동화용 크롬 프로필 (로그인 유지). 평소 쓰는 크롬과 분리된 전용 프로필.
# 예전 쇼츠 툴 프로필(video_pipeline_chrome)이 있으면 그 로그인을 그대로 이어 씀. 환경변수 STUDIO_CHROME_PROFILE 로 바꿀 수 있음.
_LA = Path(os.environ.get("LOCALAPPDATA", str(Path.home())))
CHROME_PROFILE = Path(os.environ.get("STUDIO_CHROME_PROFILE") or
                      (_LA / "video_pipeline_chrome" if (_LA / "video_pipeline_chrome").exists() else _LA / "studio_mcp_chrome"))
# 백그라운드: 크롬 창을 화면 밖 이 위치에 둠 (show_browser 로 꺼내 볼 수 있음)
OFFSCREEN_POS = (-2400, -2400)
# 작업이 없는 채로 이 분이 지나면 자동화용 크롬을 끔 (평소 쓰는 크롬은 건드리지 않음). 0 이면 끄지 않음. 환경변수 STUDIO_CHROME_IDLE_MIN.
CHROME_IDLE_CLOSE_MIN = int(os.environ.get("STUDIO_CHROME_IDLE_MIN") or 5)
WINDOW_SIZE = (1400, 1000)

# ── 사람처럼 천천히 (초) ──
HUMAN_DELAY = (1.5, 4.0)
FLOW_GEN_TIMEOUT = 600
TYPECAST_GEN_TIMEOUT = 300

# ── 크레딧 보호 ──
QUOTE_TTL_SEC = 30 * 60            # 견적 유효 시간. 지나면 다시 견적
DAILY_CREDIT_LIMIT = {"flow": None, "typecast": None}   # 하루 상한 (None = 없음). 예: {"flow": 500, "typecast": 5000}

# ── Flow 옵션 ──
# credits: 영상 1개(8초)당 크레딧 — 2026-11-22 실제 Flow 설정창(ULTRA, 720p)에서 읽은 값. 실제 생성 직전에 화면 금액을 다시 읽음
VIDEO_MODELS = {
    "omni_flash":    {"label": "Gemini Omni 1.2 Flash", "ui_name": "Omni 1.2 Flash",    "credits": 24},
    "omni11_flash":  {"label": "Omni 1.1 Flash",        "ui_name": "Omni 1.1 Flash",    "credits": 12},
    "veo31_lite":    {"label": "Veo 3.1 Lite",          "ui_name": "Veo 3.1 - Lite",    "credits": 5,   "fixed_res": True},
    "veo31_fast":    {"label": "Veo 3.1 Fast",          "ui_name": "Veo 3.1 - Fast",    "credits": 10,  "fixed_res": True},
    "veo31_quality": {"label": "Veo 3.1 Quality",       "ui_name": "Veo 3.1 - Quality", "credits": 100, "fixed_res": True},
}
DEFAULT_VIDEO_MODEL = "omni_flash"
VIDEO_ASPECTS = ["16:9", "9:16"]
IMAGE_ASPECTS = ["16:9", "9:16", "1:1", "4:3", "3:4"]
RESOLUTIONS = ["720p", "360p"]
IMAGE_CREDITS = 0                  # 이미지 1장 크레딧 (ULTRA 에서 '0 크레딧'으로 확인. 화면에 다르게 나오면 그 값을 씀)
MAX_REFS = 3

# ── 타입캐스트 ──
# 1글자 ≈ 크레딧 (기록이 없을 때 쓰는 추정치: 약 56초에 416크레딧, 1글자 ≈ 0.18초)
TYPECAST_CREDITS_PER_CHAR = 416 / 56 * 0.18
VOICE_NAMES = ["Jaejun"]           # 목소리를 안 정하면 이것 (settings.json 의 typecast_voice 가 우선)
TYPECAST_VOICES = {"무료 계정": [["Jaejun", "재준"]], "유료 계정": [["Piljae", "필재"]]}

# ── 자동 로그인 (modules/login.py) ──
GOOGLE_ACCOUNT_HINT = ""
GOOGLE_ACCOUNT_TYPECAST = ""       # 비우면 맨 위 계정. settings.json 의 google_account_typecast 가 우선
GOOGLE_ACCOUNT_FLOW = ""
GOOGLE_ACCOUNT_FLOWMUSIC = ""      # 비우면 맨 위 계정. settings.json 의 google_account_flowmusic 이 우선
