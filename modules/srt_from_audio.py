"""음성 파일(mp3)과 대본 문장들로 SRT 를 직접 만듦.

왜: 타입캐스트 구버전 에디터에는 SRT(자막) 내보내기가 없음 (실제 화면 확인: Audio/Video 다운로드 창, File 메뉴, Caption 탭 모두 없음).
방법: 문장 사이에는 (에디터에서 Enter 로 넣은) 짧은 쉼이 있으므로 ffmpeg silencedetect 로 쉼을 찾고,
      가장 긴 쉼 (문장수-1)개를 문장 경계로 씀. 쉼을 충분히 못 찾으면 글자 수 비율로 나눔(경고).
크레딧: 0 (이미 받은 mp3 만 사용).
"""
import re
import shutil
import subprocess

from modules import srt


def _duration(mp3):
    r = subprocess.run(["ffprobe", "-v", "error", "-show_entries", "format=duration", "-of", "default=nw=1:nk=1", str(mp3)],
                       capture_output=True, text=True)
    return float(r.stdout.strip())


def _silences(mp3, noise_db=-35, min_dur=0.12):
    """[(start, end), ...] — 소리가 없는 구간"""
    r = subprocess.run(["ffmpeg", "-hide_banner", "-nostats", "-i", str(mp3),
                        "-af", f"silencedetect=noise={noise_db}dB:d={min_dur}", "-f", "null", "-"],
                       capture_output=True, text=True)
    starts = [float(x) for x in re.findall(r"silence_start:\s*(-?[\d.]+)", r.stderr)]
    ends = [float(x) for x in re.findall(r"silence_end:\s*([\d.]+)", r.stderr)]
    out = []
    for i, s in enumerate(starts):
        e = ends[i] if i < len(ends) else None
        out.append((max(s, 0.0), e))
    return out


def build(mp3, lines, out_srt, log=print):
    """lines: 문장 목록. out_srt 에 저장하고 [{start,end,text}] 를 돌려줌."""
    if not shutil.which("ffmpeg") or not shutil.which("ffprobe"):
        raise RuntimeError("ffmpeg 를 찾지 못했습니다 (INSTALL.bat 을 다시 실행해 주세요)")
    total = _duration(mp3)
    n = len(lines)
    sil = _silences(mp3)
    lead_end = 0.0
    tail_start = total
    inner = []
    for s, e in sil:
        if e is None:                                   # 끝까지 이어지는 쉼 = 맨 끝 무음
            tail_start = min(tail_start, s)
        elif s < 0.05:                                  # 맨 앞 무음
            lead_end = e
        elif e >= total - 0.05:                         # 맨 뒤 무음
            tail_start = min(tail_start, s)
        else:
            inner.append((s, e))
    bounds = None
    if n == 1:
        bounds = []
    elif len(inner) >= n - 1:
        pick = sorted(sorted(inner, key=lambda x: x[1] - x[0], reverse=True)[:n - 1])      # 가장 긴 n-1 개, 시간순
        bounds = [(s, e) for s, e in pick]
    items = []
    if bounds is not None:
        edges = [(lead_end, None)] + bounds + [(None, tail_start)]
        starts = [lead_end] + [e for _, e in bounds]
        ends = [s for s, _ in bounds] + [tail_start]
        for i, line in enumerate(lines):
            items.append({"start": round(starts[i], 3), "end": round(max(ends[i], starts[i] + 0.1), 3), "text": line})
        log(f"  SRT: 음성에서 쉼 {len(bounds)}곳을 찾아 문장 시간을 맞춤")
    else:
        log(f"  ⚠ SRT: 문장 사이 쉼을 {len(inner)}곳만 찾아 (필요 {n - 1}) 글자 수 비율로 나눕니다 — 정확도가 낮을 수 있어요")
        weights = [max(len(re.sub(r"\s", "", l)), 1) for l in lines]
        span = max(tail_start - lead_end, 0.1)
        t = lead_end
        for line, w in zip(lines, weights):
            d = span * w / sum(weights)
            items.append({"start": round(t, 3), "end": round(t + d, 3), "text": line})
            t += d
    srt.write(out_srt, items)
    return items
