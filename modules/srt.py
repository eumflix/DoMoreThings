"""SRT 자막 읽기/쓰기."""
import re

_TIME = re.compile(r"(\d+):(\d+):(\d+)[,.](\d+)")


def _to_sec(t):
    h, m, s, ms = _TIME.match(t.strip()).groups()
    return int(h) * 3600 + int(m) * 60 + int(s) + int(ms.ljust(3, "0")[:3]) / 1000


def _to_ts(sec):
    ms = int(round(sec * 1000))
    h, ms = divmod(ms, 3600000)
    m, ms = divmod(ms, 60000)
    s, ms = divmod(ms, 1000)
    return f"{h:02d}:{m:02d}:{s:02d},{ms:03d}"


def parse(path):
    """[{start, end, text}, ...]"""
    raw = open(path, encoding="utf-8-sig").read().replace("\r\n", "\n")
    items = []
    for block in re.split(r"\n\s*\n", raw.strip()):
        lines = [l for l in block.split("\n") if l.strip()]
        for i, line in enumerate(lines):
            if "-->" in line:
                a, b = line.split("-->")
                text = " ".join(lines[i + 1:]).strip()
                items.append({"start": _to_sec(a), "end": _to_sec(b), "text": text})
                break
    return items


def write(path, items):
    with open(path, "w", encoding="utf-8") as f:
        for i, it in enumerate(items, 1):
            f.write(f"{i}\n{_to_ts(it['start'])} --> {_to_ts(it['end'])}\n{it['text']}\n\n")
