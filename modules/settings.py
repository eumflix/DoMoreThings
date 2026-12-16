"""프로그램이 기억해 두는 값 (settings.json). 예: 타입캐스트 필재 프로젝트 주소."""
import json

import config

PATH = config.ROOT / "settings.json"


def get(key, default=None):
    try:
        return json.loads(PATH.read_text(encoding="utf-8")).get(key, default)
    except Exception:
        return default


def set(key, value):
    try:
        d = json.loads(PATH.read_text(encoding="utf-8"))
    except Exception:
        d = {}
    d[key] = value
    PATH.write_text(json.dumps(d, ensure_ascii=False, indent=2), encoding="utf-8")
