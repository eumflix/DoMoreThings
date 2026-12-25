"""소리 파일 읽기 (ffmpeg). 원본은 읽기만 한다."""
import pathlib, shutil, subprocess
import numpy as np



def ffmpeg():
    f = shutil.which("ffmpeg")
    if f: return f
    import imageio_ffmpeg
    return imageio_ffmpeg.get_ffmpeg_exe()


def load(path, sr=22050, start=0.0, dur=None):
    p = pathlib.Path(path)
    if not p.is_file():
        raise FileNotFoundError(f"파일이 없습니다: {p}")
    c = [ffmpeg(), "-v", "error", "-nostdin"] + (["-ss", str(start)] if start else []) + ["-i", str(p)]
    c += (["-t", str(dur)] if dur else []) + ["-vn", "-ac", "1", "-ar", str(sr), "-f", "f32le", "-"]
    r = subprocess.run(c, capture_output=True, stdin=subprocess.DEVNULL)
    x = np.frombuffer(r.stdout, np.float32)
    if r.returncode or not len(x):
        raise ValueError(f"소리를 읽지 못했습니다: {p.name} {r.stderr.decode('utf-8', 'replace')[-200:]}")
    return x


def sounding(x, sr, min_gap=0.25, min_len=0.08, hop=0.01):
    """소리가 나는 구간 [(시작, 끝)]. 조용한 곳이 min_gap 초 이상일 때만 나눈다."""
    h = int(sr * hop); n = len(x) // h
    if n < 3:
        return []
    e = np.sqrt((x[:n * h].reshape(n, h) ** 2).mean(1) + 1e-12)
    e = np.convolve(e, np.ones(3) / 3, "same")
    db = 20 * np.log10(e)
    peak, floor = np.percentile(db, 95), np.percentile(db, 5)
    th = max(peak - 35, min(floor + 8, peak - 15))
    on = np.flatnonzero(db > th)
    if not len(on):
        return []
    cut = np.flatnonzero(np.diff(on) * hop > min_gap)
    s = on[np.r_[0, cut + 1]] * hop
    t = (on[np.r_[cut, len(on) - 1]] + 1) * hop
    return [(float(a), float(b)) for a, b in zip(s, t) if b - a >= min_len]
