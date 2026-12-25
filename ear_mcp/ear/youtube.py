"""유튜브 주소 → 소리만 임시로 받아 분석. 하루 지난 것은 지운다. 로그인·차단 우회는 하지 않는다."""
import pathlib, re, shutil, sys, time
from urllib.parse import parse_qs, urlparse

TMP = pathlib.Path(__file__).parents[1] / "yt_tmp"
MAX = 2 * 3600


def video_id(s):
    u = urlparse(s.strip() if "://" in s else "https://" + s.strip()); h = (u.hostname or "").lower()
    p = [q for q in u.path.split("/") if q]
    if h == "youtu.be": v = p[0] if p else ""
    elif h in ("youtube.com", "www.youtube.com", "m.youtube.com", "music.youtube.com"):
        v = p[1] if len(p) > 1 and p[0] in ("shorts", "live", "embed") else parse_qs(u.query).get("v", [""])[0]
    else: return None
    return v if re.fullmatch(r"[\w-]{11}", v) else None


def clean():
    for f in TMP.glob("*") if TMP.is_dir() else []:
        if f.is_file() and time.time() - f.stat().st_mtime > 86400: f.unlink(missing_ok=True)


def local(path):
    """유튜브 주소면 받은 파일 경로, 아니면 그대로."""
    clean(); s = str(path).strip().strip('"')
    if not re.match(r"(https?://|www\.|m\.|music\.|youtu)", s, re.I) or pathlib.Path(s).is_file(): return s
    v = video_id(s)
    if not v: raise ValueError("유튜브 영상 주소만 됩니다 (재생목록·채널 주소나 다른 사이트는 안 됨).")
    TMP.mkdir(exist_ok=True)
    old = [f for f in TMP.glob(f"*_{v}.*") if f.suffix not in (".part", ".ytdl")]
    if old: return str(old[0])
    import truststore; truststore.inject_into_ssl()      # 먼데이와 같은 방식: 윈도우가 신뢰하는 인증서(AdGuard·학교망)를 따른다. 확인은 그대로 함
    import yt_dlp
    exe = pathlib.Path(sys.executable).with_name("deno.exe"); exe = str(exe) if exe.is_file() else shutil.which("deno")
    o = dict(format="bestaudio[ext=m4a]/bestaudio/best", noplaylist=True, quiet=True, no_warnings=True, noprogress=True, fixup="never",
             logger=type("L", (), {k: staticmethod(lambda m: None) for k in ("debug", "info", "warning", "error")})(), socket_timeout=20, retries=2)
    if exe: o["js_runtimes"] = {"deno": {"path": exe}}
    try:
        with yt_dlp.YoutubeDL(o) as y: i = y.extract_info(f"https://www.youtube.com/watch?v={v}", download=False)
        if i.get("is_live") or i.get("live_status") in ("is_live", "is_upcoming"): raise ValueError("생방송은 끝난 뒤에 됩니다.")
        if (i.get("duration") or 0) > MAX: raise ValueError("2시간이 넘는 영상은 받지 않습니다.")
        t = re.sub(r"[^0-9A-Za-z가-힣]+", "_", i.get("title") or "youtube").strip("_")[:40]
        o["outtmpl"] = str(TMP / f"{t}_{v}.%(ext)s").replace("%(ext)s", "\0").replace("%", "%%").replace("\0", "%(ext)s")
        with yt_dlp.YoutubeDL(o) as y: y.download([f"https://www.youtube.com/watch?v={v}"])
    except yt_dlp.utils.DownloadError as e:
        m = re.sub(r"\x1b\[[0-9;]*m", "", str(e))[:250]
        raise ValueError(f"유튜브에서 소리를 받지 못했습니다. 비공개·연령 제한·로그인 확인이 필요한 영상이면 안 됩니다. 다른 영상도 안 되면 UPDATE.bat 을 실행하세요. ({m})")
    return next(str(f) for f in TMP.glob(f"*_{v}.*") if f.suffix != ".part")
