"""Studio MCP 서버: 구글 Flow(이미지·영상) + 타입캐스트(음성)를 자동화용 크롬으로 조작.

실행: INSTALL.bat 이 Claude Code 에 등록함 (README.md 참고). 직접 켤 필요 없음.
연습 모드: 환경변수 STUDIO_MOCK=1 (가짜 파일, 크레딧 0, 크롬 불필요)
"""
import asyncio
import io
import subprocess
import sys
import time
from pathlib import Path
from typing import Literal

sys.path.insert(0, str(Path(__file__).parent))

import config  # noqa: E402
from mcp.server.mcpserver import Image, MCPServer  # noqa: E402
from mcp.server.mcpserver.exceptions import ToolError  # noqa: E402
from modules import guard, jobs  # noqa: E402

INSTRUCTIONS = """이미지·그림·일러스트·사진·배경·썸네일, 짧은 영상 클립, 음성(내레이션·TTS)을 실제로 만들어 파일로 저장하는 도구입니다.
(구글 Flow = 이미지·영상, 타입캐스트 = 한국어 음성. 크레딧이 듭니다.)

사용자는 이 도구가 있다는 걸 몰라도 됩니다. 평소처럼 대화하다가 필요하면 Claude 가 스스로 판단해 씁니다.
- '○○ 이미지(그림·사진) 만들어 줘', '영상으로 만들어 줘', '읽어 줘·내레이션 넣어 줘' 같은 요청은 물론이고,
  웹앱·문서·발표 자료·영상 작업 중에 실제 이미지·영상·음성이 있으면 더 좋은 곳(히어로 이미지, 배경, 캐릭터,
  안내 음성 등)이면 자리표시자 대신 이 도구로 만들어 넣는다. 아이콘·로고·도표처럼 코드(SVG 등)로 그리는 게 나은 것은 제외.
- 캐릭터·인물·동물·장면·배경 그림, '영상에 쓸' 이미지는 SVG·HTML·캔버스 코드로 직접 그리지 말고 반드시 이 도구(Flow)로 만든다.
  사용자가 'SVG로', '코드로 그려 줘'라고 콕 집어 말한 경우만 예외.
- 도구 이름·견적 id·모드 같은 내부 용어는 말하지 않는다. 결과만 '○○ 이미지 만들어서 public/images/hero.png 에 넣었어요
  (Flow 0크레딧, 오늘 누적 24)'처럼 한 줄로 알린다.
- 저장 위치는 Claude 가 판단해 save_dir 에 절대 경로로 넣는다 (작업 중인 프로젝트 폴더 등). 묻지 않는다. 원본은 outputs 폴더에도 남는다.

처음 한 번: 도구가 '[처음 설정 필요]'라고 하면 그 안내대로 한다.
- 설정 점검이 필요하면 '처음이라 이미지·음성 도구 설정부터 할게요 (크레딧 안 듦)'라고 알리고 setup_check 를 부른다.
  처음엔 setup_check(wait_for_login=40) 로 부른다: ❌ 사이트가 있으면 크롬 창을 꺼내 두고 40초 동안 자동으로 다시 확인한다.
  ❌ 가 남으면 화면에 나타난 크롬 창에서 사용자가 직접 로그인하게 쉬운 말로 안내한다 (Flow · 타입캐스트 · Flow Music · AI 스튜디오 네 곳. AI 스튜디오는 무료 기본 음성용이라 ❌ 여도 다른 도구는 열림). 끝났다고 하면 다시 setup_check.
  사이트마다 다른 구글 계정을 쓰겠다고 하면 set_google_account(site, email) 로 저장한다 (flow | typecast | flowmusic).
- 크레딧 확인 방식을 정해야 하면 사용자에게 '만들 때마다 예상 크레딧을 보고 허용할지 / 묻지 말고 만든 뒤 알려 줄지' 묻고
  set_preferences 로 저장한다.
- 설정이 끝나면 하던 작업을 그대로 이어서 한다 (사용자에게 다시 요청하게 하지 않는다).
로그인·크롬 오류가 나면 setup_check 로 다시 점검한다. 비밀번호·인증번호는 절대 대신 입력하지 않는다.

[사전 확인 모드 confirm]
1. flow_quote / typecast_quote (여러 건이면 batch_quote) 로 견적을 받는다 (크레딧 0).
2. '○○ 만들게요 — 예상 N 크레딧' 한 줄을 쓰고 곧바로 flow_generate / typecast_generate / batch_generate 를 부른다
   (견적 id 와 금액 approved_credits 그대로). 이때 뜨는 Claude Code 허용 창이 사용자의 확인 버튼이므로 채팅으로 따로 묻지 않는다.
   사용자가 거부하면 만들지 않는다.
3. 상태가 price_changed 이거나 묶음에 보류(held) 항목이 있으면 실제 금액이 견적보다 비싸서 만들지 않은 것이다.
   새 금액을 한 줄로 알리고 추가제안 견적으로 다시 *_generate (허용 창이 다시 뜸).

[사후 보고 모드 report]
- 견적 없이 flow_create / typecast_create / batch_create 로 바로 만들고, 끝나면 한 줄로 결과와 쓴 크레딧만 알린다.
  하루 상한을 넘으면 도구가 멈추니 그때만 사용자에게 알린다.

공통
- 여러 건(예: 캐릭터 + 장면 여러 개 + 내레이션)은 묶음(batch_*)으로. ref_images 에 "item:<앞 항목 id>" 를 쓰면
  앞에서 만든 캐릭터 이미지를 장면 참조로 붙인다.
- 영상·음성은 오래 걸리므로 'running' 이면 다른 작업을 하다가 job_status / batch_status 로 확인한다.
- 대화가 끊겼거나 '이어서 해 줘'면 list_batches → batch_status 로 보고, 남은 항목만 batch_resume_quote(확인 모드) 또는
  batch_resume(보고 모드)로 이어 간다. 이미 만든 항목은 다시 만들지 않는다.
- 결과물 개수(outputs)를 늘리면 크레딧이 배로 든다. 사용자가 원할 때만 늘린다.
- [자동 재검토] 그림·영상이 만들어지면 결과에 붙은 미리보기를 반드시 직접 보고 찐빠(공중에 떠 보이는 침대·가구, 좌우·방향 반전, 손가락·얼굴 이상,
  요청과 다른 물체, 앞 컷과 다른 캐릭터)를 점검한다. 없으면 그대로 보고, 있으면 프롬프트의 원인 부분만 고쳐 다시 만든다
  (단건은 같은 도구에 redo_of=이전 파일 경로 + redo_round=N, 묶음은 batch_revise). 다시 만든 결과도 같은 식으로 점검하고 필요하면 더 고치되,
  사용자 승인 없이는 최대 2번까지. 2번을 넘기려면 먼저 이유(뭐가 아직 이상한지, 왜 계속 그런지, 어떻게 고칠지)와 크레딧이 더 든다는 것을
  적어 승인을 요청하고, 승인받으면 approved_extra=True 를 붙인다 (없으면 도구가 거부).
  사전 확인 모드에서는 다시 만들 때도 평소처럼 견적·허용 창을 거친다. 다시 만들 때마다 크레딧이 한 번 더 든다고 보고에 적는다.
- 더빙·내레이션·음성을 만들 때: 타입캐스트가 연결돼 있으면(setup_check 에서 ✅) 먼저 사용자에게 '타입캐스트가 연결되어 있습니다.
  타입캐스트로 목소리를 생성할까요?' 하고 묻는다. 사용자가 '아니'(또는 거절)면 '기본 모델로 생성하겠습니다'라고 알리고
  gemini_tts_create (구글 AI 스튜디오 제미나이 TTS 웹, 무료)로 만든다. 타입캐스트가 연결 안 돼 있으면 묻지 않고 바로 기본 모델.
  말하는 사람이 둘 이상이거나 '팟캐스트·대담·노트북LM 같은' 요청이면 gemini_dialogue_create: 먼저 Claude 가 구어체 대본(추임새·짧은 문장·티키타카)과
  화자별 목소리·성격을 정해서 넘긴다. 한 사람 내레이션도 문어체 원문은 구어체로 다듬어 읽힌다.
  기본은 AI 스튜디오 웹 화면(크롬)으로 만들어 API 키가 필요 없다. 로그인이 안 돼 있으면 도구가 크롬 창을 알아서 화면에 꺼내고 90초 기다린다: 그동안 그 창에서 구글 로그인하라고 쉬운 말로 안내한다.
  그래도 'AI 스튜디오에 로그인이 안 돼 있습니다' 가 나오면 로그인을 마치게 한 뒤 다시 부른다.
- 음악·노래·배경음악은 music_create (구글 Flow Music). 장르·분위기·악기·길이·보컬 유무를 프롬프트에 구체적으로 적는다 (되물음 방지).
  처음 한 번은 사용자가 자동화용 크롬의 flowmusic.app 에 직접 로그인해야 한다.
- 막히면 show_browser 로 크롬 창을 꺼내 사용자에게 화면을 확인하게 하고, diagnose_browser 로 진단 파일을 남긴다."""

CODE_ONLY_MSG = ("이 도구는 Claude Code 에서만 씁니다 (만든 파일을 PC 에서 바로 다루고 편집까지 이어 가야 해서). "
                 "Claude Code 를 열어 같은 요청을 다시 해 주세요. (지금 연결된 앱: {name})")

mcp = MCPServer("studio", instructions=INSTRUCTIONS)

if not config.MOCK:          # Claude 가 도구를 잊지 않게 전역 메모에 안내 (이미 있으면 그대로)
    try:
        from modules import cc_memory
        cc_memory.ensure()
    except Exception:
        pass
    try:                      # 저장소의 skills/ (opera-style·puppet-style)를 ~/.claude/skills 에 설치·갱신 (바뀐 게 없으면 그대로)
        from modules import skills_sync
        skills_sync.ensure()
    except Exception:
        pass


def _client_ok(ctx):
    """Claude Code 에서 온 요청인지. 앱 이름을 모르면 막지 않음. STUDIO_ALLOWED_CLIENTS 로 더 허용 가능 ('*' = 모두)."""
    import os
    try:
        name = ctx.session.client_params.client_info.name or ""
    except Exception:
        return True, ""
    allowed = [a.strip().lower() for a in os.environ.get("STUDIO_ALLOWED_CLIENTS", "").split(",") if a.strip()]
    low = name.lower()
    return ("claude-code" in low or "claude code" in low or "*" in allowed or low in allowed), name


def tool(fn):
    """도구 등록 + Claude Code 전용 확인 + 오류 글을 그대로 Claude 에게 보여 줌 (그냥 두면 'Error executing tool' 만 보임)."""
    import functools
    import inspect
    from mcp.server.mcpserver import Context
    sig = inspect.signature(fn)

    def check(ctx):
        ok, name = _client_ok(ctx)
        if not ok:
            raise ToolError(CODE_ONLY_MSG.format(name=name))

    if inspect.iscoroutinefunction(fn):
        async def wrapper(*a, ctx: Context = None, **k):
            check(ctx)
            try:
                return await fn(*a, **k)
            except ToolError:
                raise
            except Exception as e:
                raise ToolError(str(e)) from e
    else:
        def wrapper(*a, ctx: Context = None, **k):
            check(ctx)
            try:
                return fn(*a, **k)
            except ToolError:
                raise
            except Exception as e:
                raise ToolError(str(e)) from e
    wrapper.__name__, wrapper.__qualname__, wrapper.__doc__ = fn.__name__, fn.__qualname__, fn.__doc__
    wrapper.__signature__ = sig.replace(parameters=[*sig.parameters.values(),
                                                    inspect.Parameter("ctx", inspect.Parameter.KEYWORD_ONLY, annotation=Context, default=None)])
    wrapper.__annotations__ = {**fn.__annotations__, "ctx": Context}
    return mcp.tool(structured_output=False)(wrapper)


def add_doc(extra):
    """도구 설명 끝에 공통 인자 설명을 붙임 (등록 전에 붙여야 Claude 에게 보임)."""
    def deco(fn):
        fn.__doc__ = (fn.__doc__ or "").rstrip() + "\n    " + extra
        return fn
    return deco


def _need(mode=None):
    """처음 설정을 했는지, (mode 를 주면) 그 모드인지 확인."""
    from modules import prefs
    m = prefs.require()
    if mode and m != mode:
        if mode == "report":
            raise RuntimeError("지금은 '사전 확인' 모드입니다. *_quote 로 견적을 받고 사용자 확인 뒤 *_generate 를 쓰세요. "
                               "(사용자가 원하면 set_preferences 로 사후 보고 모드로 바꿀 수 있음)")
    return m


# ───────────────────────── 공통 ─────────────────────────
from modules.batch import driver as _driver  # noqa: E402


def _out_base(prefix):
    d = config.OUTPUT_DIR / time.strftime("%Y-%m-%d")
    d.mkdir(parents=True, exist_ok=True)
    return d / f"{prefix}_{time.strftime('%H%M%S')}"


def _thumb(path, max_side=768):
    """Claude 가 결과를 볼 수 있게 작은 jpg. 영상은 1초 지점 한 장."""
    from PIL import Image as PImage
    p = Path(path)
    try:
        if p.suffix.lower() == ".mp4":
            im = _video_sheet(p, PImage) or _video_frame(p, 1, PImage)
        else:
            im = PImage.open(p)
        im = im.convert("RGB")
        im.thumbnail((max_side, max_side))
        buf = io.BytesIO()
        im.save(buf, "JPEG", quality=80)
        return Image(data=buf.getvalue(), format="jpeg")
    except Exception:
        return None


def _video_frame(p, sec, PImage):
    r = subprocess.run(["ffmpeg", "-v", "error", "-ss", f"{sec:.2f}", "-i", str(p), "-frames:v", "1",
                        "-f", "image2pipe", "-vcodec", "png", "-"], capture_output=True, timeout=30)
    return PImage.open(io.BytesIO(r.stdout)) if r.stdout else None


def _video_sheet(p, PImage, n=4):
    """영상의 처음~끝 n장을 2x2 로 붙인 한 장 (움직임 중 생기는 찐빠를 보려고). 실패하면 None."""
    try:
        from modules import ffmpeg_util
        dur = ffmpeg_util.duration(p)
        frames = [_video_frame(p, max(0.0, dur * f - 0.05), PImage) for f in (0.05, 0.35, 0.65, 0.95)[:n]]
        if not all(frames):
            return None
        w, h = frames[0].size
        s = min(1.0, 384 / max(w, h))
        w, h = int(w * s), int(h * s)
        sheet = PImage.new("RGB", (w * 2, h * 2))
        for i, f in enumerate(frames):
            sheet.paste(f.convert("RGB").resize((w, h)), ((i % 2) * w, (i // 2) * h))
        return sheet
    except Exception:
        return None


# 만든 그림·영상을 사람이 보듯 한 번 점검하고 고치는 절차 (서버는 그림을 못 보므로 Claude 가 미리보기를 보고 판단)
REVIEW_CHECKS = ("① 구조·원근·접지: 침대·가구·사람이 공중에 떠 보이거나 바닥·벽에 닿지 않음, 카메라 각도와 물체 방향이 안 맞음, 크기 비율이 이상함  "
                 "② 방향·좌우: 보는 방향·움직이는 방향이 요청과 반대, 좌우 반전(글자·로고·오른손/왼손)  "
                 "③ 형태: 손가락·팔다리·얼굴 개수와 모양, 물체가 겹치거나 녹아 있음, 깨진 글자  "
                 "④ 요청과의 차이: 빠졌거나 늘어난 물체, 색·소품·배경이 다름  "
                 "⑤ 앞 컷과의 일관성: 같은 캐릭터인데 옷·머리·비율이 달라짐 (영상은 4장 모음이니 처음~끝에서 모양이 변하는지도)")
MAX_AUTO_REDO = 2          # 사용자 승인 없이 고쳐 다시 만들 수 있는 최대 횟수
REVIEW_STEPS = ("[자동 재검토] 미리보기를 직접 보고 위 항목을 점검하세요. 문제가 없으면 그대로 사용자에게 보고. "
                "문제가 있으면 무엇이 왜 그렇게 나왔는지 프롬프트에서 짚고, 그 부분만 구체적·긍정형으로 디렉팅을 고쳐 다시 만든다 "
                "(예: 'bed legs firmly on the floor, eye-level camera, soft contact shadow under the bed' 처럼 원하는 모습을 적음). "
                f"다시 만든 결과도 같은 방식으로 점검하고, 필요하면 더 고친다 — 승인 없이는 최대 {MAX_AUTO_REDO}번까지. "
                "다시 만들 때마다 크레딧이 한 번 더 든다 (이전 파일은 그대로 남음).")


def _redo_note(n, how, arg=""):
    """n 번째로 고쳐 다시 만든 결과에 붙일 안내. how = 다시 만드는 방법, arg = 덧붙일 인자 설명."""
    if n < MAX_AUTO_REDO:
        return (f"[재검토 {n}회째 결과] 고쳐졌는지 미리보기로 다시 점검하세요. 해결됐으면 그대로 보고하고, 아직 문제면 원인을 짚어 한 번 더 고쳐 "
                f"다시 만들 수 있습니다 ({how}{arg}).")
    return (f"[재검토 {n}회째 결과 — 자동 재생성 한도({MAX_AUTO_REDO}번) 도달] 더 고치려면 먼저 사용자에게 승인을 요청하세요: "
            "무엇이 아직 이상한지, 왜 계속 그렇게 나오는지(프롬프트·모델의 한계 추정), 어떻게 고칠 건지, 크레딧이 더 든다는 것을 적고 "
            "'한 번 더 고쳐서 다시 만들까요?' 라고 묻는다. 사용자가 승인하면 approved_extra=True 를 붙여 다시 만들고, 아니면 지금 결과와 "
            "남은 문제를 알린다. 승인 없이 재생성하면 도구가 거부합니다.")


def _quote_text(q):
    p = q["params"]
    if q["site"] == "flow":
        what = (f"Flow {'이미지' if q['kind'] == 'image' else '영상'} · {p['aspect']} · {p['outputs']}개"
                + (f" · {config.VIDEO_MODELS[p['model']]['label']} {p.get('resolution', '')}" if q["kind"] == "video" else "")
                + (f" · 참조 {len(p['ref_images'])}장" if p.get("ref_images") else ""))
        unit = f"개당 {q['per_item']:g}"
    else:
        what = f"타입캐스트 음성 · {q['units']}자 · 목소리 {p.get('voice') or '기본'}"
        unit = f"글자당 약 {q['per_item']:.3g}"
    basis = "화면에서 확인한 단가" if q["confirmed"] else "기록·설정 기준 추정 (생성 직전에 화면 금액을 다시 확인)"
    return (f"견적 {q['id']}: {what}\n예상 {q['credits']} 크레딧 ({unit}, {basis})"
            + (f"\n{q['note']}" if q.get("note") else "")
            + f"\n→ 사용자가 확인하면 {q['site']}_generate(quote_id='{q['id']}', approved_credits={q['credits']})")


def _job_result(job, with_thumbs=True):
    st = job["status"]
    lines = [f"작업 {job['id']} [{st}] {job['summary']}"]
    if st == "queued":
        lines.append(f"대기 순서 {jobs.queue_position(job['id'])}번째")
    if st in ("queued", "running"):
        lines.append(f"아직 진행 중입니다. job_status(job_id='{job['id']}') 로 다시 확인하세요.")
    if job["log"]:
        lines.append("최근 기록:\n  " + "\n  ".join(job["log"][-6:]))
    if job["files"]:
        lines.append("만든 파일:\n  " + "\n  ".join(job["files"]))
    if job["error"]:
        lines.append("오류: " + job["error"])
    if job.get("text"):
        return [job["text"]]
    if job.get("proposal"):
        q = job["proposal"]
        lines.append(("[추가제안] 실제 금액이 견적과 달라 생성하지 않았습니다. 사용자에게 다시 확인받으세요.\n"
                      if st == "price_changed" else "") + _quote_text(q))
    if with_thumbs and st == "done" and job["kind"] in ("flow_image", "flow_video") and job["files"]:
        how = f"같은 도구에 redo_of='{job['files'][0]}' 를 붙임"
        if job.get("redo"):
            lines.append(_redo_note(job["redo"], how, f", redo_round={job['redo'] + 1}"))
        else:
            lines.append("점검 항목: " + REVIEW_CHECKS + "\n" + REVIEW_STEPS
                         + f"\n다시 만들 때는 같은 도구에 redo_of='{job['files'][0]}' 와 redo_round=1 을 붙이세요.")
    out = ["\n".join(lines)]
    if with_thumbs and st == "done":
        out += [t for t in (_thumb(f) for f in job["files"][:4]) if t]
    return out


def _submitted(job, marks):
    return any(m in l for l in job["log"] for m in marks)


# ───────────────────────── Flow ─────────────────────────
FLOW_ARGS_DOC = """kind: image|video. aspect: 이미지 16:9 9:16 1:1 4:3 3:4 / 영상 16:9 9:16. outputs: 1~4 (개수만큼 크레딧 배).
    model(영상): omni_flash, omni11_flash, veo31_lite, veo31_fast, veo31_quality. resolution(영상): 720p|360p.
    ref_images: 참조 이미지 파일 경로(최대 3). prompt 는 Flow 에 그대로 들어감(영어 권장).
    save_dir: 결과를 이 폴더에도 복사 (예: 웹앱의 public/images 절대 경로, Claude 가 판단). 원본은 outputs 에 보관.
    redo_of: 만든 결과를 점검하고 디렉팅(prompt)을 고쳐 '다시 만드는' 경우에만, 고치기 전 결과 파일 경로. 처음 만들 때는 비워 둔다.
    redo_round: 이게 몇 번째로 고쳐 다시 만드는 것인지 (1, 2, …). 승인 없이는 {MAX_AUTO_REDO}번까지.
    approved_extra: 자동 한도를 넘겨 더 고치는 것을 사용자가 승인했을 때만 True (이유와 함께 먼저 승인을 받을 것)."""
FLOW_ARGS_DOC = FLOW_ARGS_DOC.replace("{MAX_AUTO_REDO}", "2")


def _flow_quote_obj(kind, prompt, aspect, outputs, model, resolution, ref_images, save_dir,
                    redo_of="", redo_round=1, approved_extra=False):
    from modules import flow
    from modules.batch import check_save_dir, flow_params
    params = flow_params(kind, prompt, aspect, outputs, model, resolution, ref_images)
    params["save_dir"] = check_save_dir(save_dir)
    if redo_of:
        n = max(1, int(redo_round or 1))
        if n > MAX_AUTO_REDO and not approved_extra:
            raise RuntimeError(f"자동으로 고쳐 다시 만드는 한도({MAX_AUTO_REDO}번)를 넘었습니다. 사용자에게 이유(무엇이 아직 이상한지, 왜 계속 그런지)와 "
                               "크레딧이 더 든다는 것을 적어 승인을 요청하세요. 승인하면 approved_extra=True 로 다시 부르세요.")
        params["redo_of"], params["redo_round"] = str(redo_of), n
    per, ok = flow.known_price(kind, params.get("model"), params.get("resolution"))
    return guard.new_quote("flow", kind, params, per, params["outputs"], ok)


def _used(drv, quoted):
    v = getattr(drv, "LAST_COST", None)
    return quoted if v is None else v


def _report_line(site, used, quoted):
    return (f"사용 {used} 크레딧" + (f" (예상 {quoted})" if used != quoted else "")
            + f" · 오늘 {site} 누적 {guard.spent_today(site)}")


def _start_flow(q, auto, wait_seconds):
    params, kind = q["params"], q["kind"]
    redo = int(params.get("redo_round", 1)) if params.get("redo_of") else 0

    def run(job, log, q=q):
        drv = _driver("flow")
        if hasattr(drv, "LAST_COST"):
            drv.LAST_COST = None
        fn = drv.generate_image if kind == "image" else drv.generate_video
        try:
            dparams = {k: v for k, v in params.items() if k not in ("redo_of", "redo_round")}     # 드라이버는 재검토 표시를 모름
            files = fn(dparams, _out_base(f"flow_{kind}"), float("inf") if auto else q["per_item"], log)
        except Exception as e:
            if type(e).__name__ == "PriceChanged":
                nq = guard.new_quote("flow", kind, params, e.actual_per_item, params["outputs"], True,
                                     note=f"추가제안: 견적 {q['id']}({q['credits']}) → 화면 금액으로 다시 계산", supersedes=q["id"])
                return {"status": "price_changed", "proposal": nq}
            if _submitted(job, ["생성 버튼 누름"]):
                guard.record("flow", _used(drv, q["credits"]), q["id"], job["id"], [], note="생성 버튼 뒤 실패 — 크레딧이 쓰였을 수 있음")
                raise RuntimeError(f"{e}\n(생성 버튼을 누른 뒤 실패: 크레딧이 쓰였을 수 있습니다. Flow 화면에 결과가 있으면 직접 받을 수 있어요 — show_browser)")
            raise
        from modules.batch import copy_out
        files = [str(f) for f in files] + copy_out(files, params.get("save_dir"), log)
        used = _used(drv, q["credits"])
        guard.record("flow", used, q["id"], job["id"], files)
        log(_report_line("flow", used, q["credits"]))
        return {"files": files}
    jid = jobs.submit(f"flow_{kind}", run, f"Flow {kind}: {params['prompt'][:50]}", q["id"], extra={"redo": redo})
    return jobs.wait(jid, max(0, min(int(wait_seconds), 55)))


@tool
@add_doc(FLOW_ARGS_DOC)
async def flow_quote(kind: Literal["image", "video"], prompt: str, aspect: str = "16:9", outputs: int = 1,
                     model: str = config.DEFAULT_VIDEO_MODEL, resolution: str = "720p",
                     ref_images: list[str] | None = None, check_screen: bool = False, save_dir: str = "",
                     redo_of: str = "", redo_round: int = 1, approved_extra: bool = False):
    """이미지·그림·일러스트·사진·배경 / 짧은 영상 클립 만들기 1단계 (구글 Flow, image & video generation).
    [사전 확인 모드] 견적만 냄 (크레딧 0, 생성 안 함). 이어서 flow_generate.
    check_screen=True 면 Flow 설정창에서 실제 금액을 읽어 옴(30초쯤, 생성 안 함). 기본은 기록된 단가로 바로 답함.
    """
    _need()
    q = _flow_quote_obj(kind, prompt, aspect, outputs, model, resolution, ref_images, save_dir, redo_of, redo_round, approved_extra)
    if not check_screen or config.MOCK:
        return [_quote_text(q)]
    from modules import flow
    params = q["params"]

    def run(job, log):
        got = flow.quote(kind, params, log)
        if got is None:
            log("화면에 금액 표시가 없어 기록·설정 단가를 씁니다")
        return {"proposal": guard.new_quote("flow", kind, params, q["per_item"] if got is None else got,
                                            params["outputs"], got is not None)}
    jid = jobs.submit("flow_quote", run, f"Flow {kind} 견적(화면 확인)")
    job = await asyncio.to_thread(jobs.wait, jid, 55)
    return _job_result(job, with_thumbs=False)



@tool
async def flow_generate(quote_id: str, approved_credits: int, wait_seconds: int = 50):
    """[사전 확인 모드] 견적대로 Flow 생성. 부르는 순간 뜨는 허용 창이 사용자의 확인. approved_credits = 견적 금액 그대로.
    생성 직전 Flow 화면 금액이 견적보다 비싸면 만들지 않고 추가제안(새 견적)을 돌려줌.
    wait_seconds 동안 기다려서 끝나면 결과(파일 경로·미리보기)를, 아니면 작업 id 를 돌려줌 → job_status."""
    _need()
    q = guard.take_quote(quote_id, "flow", approved_credits)
    return _job_result(await asyncio.to_thread(_start_flow, q, False, wait_seconds))


@tool
@add_doc(FLOW_ARGS_DOC)
async def flow_create(kind: Literal["image", "video"], prompt: str, aspect: str = "16:9", outputs: int = 1,
                      model: str = config.DEFAULT_VIDEO_MODEL, resolution: str = "720p",
                      ref_images: list[str] | None = None, save_dir: str = "", wait_seconds: int = 50,
                      redo_of: str = "", redo_round: int = 1, approved_extra: bool = False):
    """이미지·그림·일러스트·사진·배경 / 짧은 영상 클립 바로 만들기 (구글 Flow, image & video generation).
    [사후 보고 모드] 확인 없이 바로 생성. 끝나면 쓴 크레딧을 사용자에게 한 줄로 알릴 것.
    결과가 나오면 미리보기를 보고 구조·방향·형태 찐빠를 점검해, 있으면 디렉팅을 고쳐 다시 만든다 (승인 없이 최대 2번, 결과 안내를 따를 것).
    """
    _need("report")
    q = _flow_quote_obj(kind, prompt, aspect, outputs, model, resolution, ref_images, save_dir, redo_of, redo_round, approved_extra)
    q = guard.take_quote(q["id"], "flow", q["credits"])
    return _job_result(await asyncio.to_thread(_start_flow, q, True, wait_seconds))



@tool
async def set_google_account(site: Literal["flow", "typecast", "flowmusic"], email: str):
    """사이트별로 쓸 구글 계정 지정 (크레딧 0). 예: Flow 는 a@gmail.com, 타입캐스트는 b@gmail.com.
    email 이 빈 문자열이면 지정 해제(구글 계정 선택 화면의 맨 위 계정). 이 PC 의 settings.json 에만 저장됨.
    타입캐스트·Flow Music 은 지정 계정으로 자동 선택. Flow 는 계정 전환이 안 되므로 다르면 멈추고 사용자가 직접 바꿔야 함."""
    from modules import settings
    e = (email or "").strip().lower()
    if e and ("@" not in e or " " in e):
        raise ToolError("이메일 형식이 아닙니다 (예: name@gmail.com).")
    settings.set(f"google_account_{site}", e)
    settings.set("setup_done", False)             # 계정이 바뀌면 다음 설정 점검에서 다시 확인
    return f"{site} 계정: {e or '지정 안 함 (맨 위 계정)'} — setup_check 로 다시 점검해 주세요."


# ───────────────────────── Flow Music ─────────────────────────
@tool
async def music_create(prompt: str, format: Literal["mp3", "m4a", "wav"] = "mp3", save_dir: str = "", wait_seconds: int = 50):
    """음악·노래·배경음악 만들기 (구글 Flow Music: 'Producer' AI 에게 채팅으로 부탁해 곡 하나를 만들어 파일로 저장).
    prompt: 장르·분위기·악기·길이·보컬 유무를 처음부터 구체적으로 (영어 권장). 가사가 필요하면 직접 지은 오리지널 가사를 넣을 것.
      Producer 가 곡 대신 되물으면 곡이 안 올라와 시간 초과로 멈추고, 화면의 마지막 글을 오류에 담아 줌.
    format: mp3|m4a|wav. save_dir: 결과를 이 폴더에도 복사 (절대 경로). 원본은 outputs 에 보관.
    로그인은 사람이 한 번 (자동화용 크롬의 flowmusic.app). 크레딧 표시는 아직 화면에서 확인 못 해서 크레딧 보호는 안 걸려 있음.
    wait_seconds 안에 끝나면 결과 경로를, 아니면 작업 id 를 돌려줌 → job_status."""
    _need()
    if config.MOCK:
        raise RuntimeError("연습 모드에서는 음악 만들기를 지원하지 않습니다.")
    from modules.batch import check_save_dir, copy_out
    sd = check_save_dir(save_dir)

    def run(job, log):
        from modules import flowmusic
        files, title = flowmusic.generate(prompt, _out_base("music"), format, log)
        files = [str(f) for f in files] + copy_out(files, sd, log)
        log(f"곡 '{title}' 완료 (크레딧 표시는 확인 못 함)")
        return {"files": files}
    jid = jobs.submit("music", run, f"Flow Music: {prompt[:50]}")
    return _job_result(await asyncio.to_thread(jobs.wait, jid, max(0, min(int(wait_seconds), 55))), with_thumbs=False)


# ───────────────────────── 타입캐스트 ─────────────────────────
def _tc_quote_obj(text, voice, make_srt, save_dir):
    from modules import typecast
    from modules.batch import check_save_dir, typecast_per_char
    lines = typecast.split_lines(text)
    if not lines:
        raise ValueError("대본을 적어 주세요")
    params = {"lines": lines, "voice": voice, "make_srt": make_srt, "save_dir": check_save_dir(save_dir)}
    per, ok = typecast_per_char()
    return guard.new_quote("typecast", "voice", params, per, typecast.count_chars(lines), ok,
                           note="" if ok else "글자당 단가 기록이 없어 대략적인 추정입니다. 정확히 보려면 check_screen=True")


def _start_typecast(q, auto, wait_seconds):
    p = q["params"]

    def run(job, log, q=q):
        base = _out_base("typecast")
        mp3, srt = base.with_suffix(".mp3"), (base.with_suffix(".srt") if p["make_srt"] else None)
        drv = _driver("typecast")
        if hasattr(drv, "LAST_COST"):
            drv.LAST_COST = None
        gen = drv.typecast_generate if config.MOCK else drv.generate
        try:
            gen(p["lines"], mp3, srt, 10 ** 9 if auto else q["credits"], log=log, voice=p.get("voice"))
        except Exception as e:
            if type(e).__name__ == "PriceChanged":
                nq = guard.new_quote("typecast", "voice", p, e.actual / max(q["units"], 1), q["units"], True,
                                     note=f"추가제안: 견적 {q['id']}({q['credits']}) → 결제 창 금액 {e.actual}", supersedes=q["id"])
                return {"status": "price_changed", "proposal": nq}
            if _submitted(job, ["Download 누름"]):
                guard.record("typecast", _used(drv, q["credits"]), q["id"], job["id"], [], note="Download 뒤 실패 — 크레딧이 쓰였을 수 있음")
                raise RuntimeError(f"{e}\n(결제 창 Download 를 누른 뒤 실패: 크레딧이 쓰였을 수 있습니다. 타입캐스트 화면을 확인해 주세요 — show_browser)")
            raise
        from modules.batch import copy_out
        files = [mp3] + ([srt] if srt and srt.exists() else [])
        files = [str(f) for f in files] + copy_out(files, p.get("save_dir"), log)
        used = _used(drv, q["credits"])
        guard.record("typecast", used, q["id"], job["id"], files)
        log(_report_line("typecast", used, q["credits"]))
        return {"files": files}
    jid = jobs.submit("typecast", run, f"타입캐스트 {q['units']}자", q["id"])
    return jobs.wait(jid, max(0, min(int(wait_seconds), 55)))


TC_ARGS_DOC = """text: 읽을 대본(줄바꿈=문장 구분, 없으면 . ? ! 로 나눔). voice: 영문 목소리 이름(예: Jaejun, Piljae), 비우면 기본.
    make_srt: 문장별 자막(SRT)도 만들지. save_dir: 결과를 이 폴더에도 복사 (절대 경로)."""


@tool
@add_doc(TC_ARGS_DOC)
async def typecast_quote(text: str, voice: str | None = None, make_srt: bool = True, check_screen: bool = False,
                         save_dir: str = ""):
    """음성·내레이션·TTS(한국어 읽어 주기) 만들기 1단계 (타입캐스트, text-to-speech).
    [사전 확인 모드] 견적만 냄 (크레딧 0). 이어서 typecast_generate.
    check_screen=True 면 타입캐스트에 대본을 넣고 결제 창 금액만 읽은 뒤 취소(1분쯤, 크레딧 0).
    """
    _need()
    q = _tc_quote_obj(text, voice, make_srt, save_dir)
    if not check_screen or config.MOCK:
        return [_quote_text(q)]
    from modules import typecast
    params, chars = q["params"], q["units"]

    def run(job, log):
        cost = typecast.preview_cost(params["lines"], log=log, voice=voice)
        return {"proposal": guard.new_quote("typecast", "voice", params, cost / chars, chars, True)}
    jid = jobs.submit("typecast_quote", run, f"타입캐스트 견적(화면 확인) {chars}자")
    job = await asyncio.to_thread(jobs.wait, jid, 55)
    return _job_result(job, with_thumbs=False)



@tool
async def typecast_generate(quote_id: str, approved_credits: int, wait_seconds: int = 50):
    """[사전 확인 모드] 견적대로 타입캐스트 음성(mp3, 선택 시 SRT) 생성. 허용 창이 사용자의 확인. approved_credits = 견적 금액 그대로.
    결제 창 금액이 견적보다 크면 다운로드하지 않고 추가제안(새 견적)을 돌려줌."""
    _need()
    q = guard.take_quote(quote_id, "typecast", approved_credits)
    return _job_result(await asyncio.to_thread(_start_typecast, q, False, wait_seconds))


@tool
@add_doc(TC_ARGS_DOC)
async def typecast_create(text: str, voice: str | None = None, make_srt: bool = True, save_dir: str = "",
                          wait_seconds: int = 50):
    """음성·내레이션·TTS(한국어 읽어 주기) 바로 만들기 (타입캐스트, text-to-speech).
    [사후 보고 모드] 확인 없이 바로 생성. 끝나면 쓴 크레딧을 한 줄로 알릴 것.
    """
    _need("report")
    q = _tc_quote_obj(text, voice, make_srt, save_dir)
    q = guard.take_quote(q["id"], "typecast", q["credits"])
    return _job_result(await asyncio.to_thread(_start_typecast, q, True, wait_seconds))



@tool
async def gemini_tts_create(text: str, voice: str = "Charon", style: str = "", api_key: str = "", save_dir: str = ""):
    """기본 음성·내레이션·더빙 만들기 (구글 AI 스튜디오 제미나이 TTS, 크레딧 0). 타입캐스트 대신 쓰는 기본 모델.
    기본은 자동화용 크롬으로 aistudio.google.com '음성 생성' 웹 화면을 조작해 만든다 (로그인한 구글 계정의 웹 사용량, API 키 불필요).
    웹이 막히면 API 키가 있을 때만 API 로 대신 만든다.
    text: 읽을 대본 (한국어 가능). <laugh> <gasp> 같은 표정 태그를 넣을 수 있음. 길면 문단 단위로 나눠서.
      글 읽기가 아니라 '말하기'로 들리게 하려면 문어체 원문을 그대로 넣지 말고 구어체로 고쳐 쓴 뒤 넣는다 (짧은 문장, 추임새, 말줄임표 호흡).
      두 명 이상이 주고받는 대화는 gemini_dialogue_create 를 쓴다.
    voice: 목소리 이름 (Charon, Puck, Kore, Zephyr, Fenrir, Aoede … 2,000개 이상 검색 가능). style: 말투 지시 (예: '차분하고 따뜻하게 읽어 줘').
    api_key: (선택) aistudio.google.com/apikey 의 무료 키. 주면 이 PC 의 settings.json 에 저장되어 웹이 막힐 때 대체로 쓰임.
    save_dir: 결과 wav 를 이 폴더에도 복사 (절대 경로). 자막(SRT)은 만들지 않음."""
    from modules import settings
    from modules.batch import check_save_dir, copy_out
    if api_key.strip():
        settings.set("gemini_api_key", api_key.strip())
    sd = check_save_dir(save_dir)
    out = _out_base("gemini_tts").with_suffix(".wav")
    note = await _gemini_make(text, out, voice, style)
    return "만든 파일:\n  " + "\n  ".join([str(out)] + copy_out([out], sd)) + note


async def _gemini_make(text, out, voice, style):
    """한 번 말하기 = wav 한 개. 웹 먼저, 막히고 API 키가 있으면 API. 대체했으면 안내 글을 돌려줌."""
    from modules import gemini_tts, gemini_web
    try:
        await asyncio.to_thread(gemini_web.generate, text, out, voice, style)
    except Exception as e:
        if not gemini_tts.get_key():
            raise RuntimeError(f"AI 스튜디오 웹으로 만들지 못했습니다: {e}")
        await asyncio.to_thread(gemini_tts.generate, text, out, voice, style)
        return f"\n(웹 생성 실패 → API 키로 대신 만듦: {str(e)[:120]})"
    return ""


@tool
async def gemini_dialogue_create(script: str, speakers: str, scene: str = "", save_dir: str = ""):
    """여러 명이 주고받는 대화·팟캐스트·더빙 만들기 (제미나이 TTS, 크레딧 0). 노트북LM 오디오 오버뷰처럼 자연스럽게.
    줄마다 화자별 목소리·연기 지시로 따로 만들고, 말 사이 호흡(무음)을 조절해 하나의 wav 로 이어 붙인다.
    ※ 호출 전에 Claude 가 대본을 먼저 '구어체'로 써야 한다 (원문을 그대로 넣지 말 것): 짧은 문장, 추임새('어, 진짜요?' '음... 그러니까'),
      말줄임표(...)·쉼표로 호흡, 한 사람이 길게 말하지 않고 두세 줄씩 티키타카.
    script: 한 줄이 한 번 말하기. '이름: 대사' 형식. 앞에 '(놀라서)' 처럼 괄호로 그 줄만의 연기 지시, 대사 안에 <laugh> <gasp> 같은 표정 태그 가능.
      줄 끝이 '...' 면 길게 쉬고, '~' 나 '—' 면 바로 이어받음(말 끊기), 끝에 [쉼 0.8] 로 초 단위 직접 지정.
    speakers: JSON 글자. 예: {"민지": {"voice": "Kore", "style": "호기심 많고 리액션이 풍부한 톤"}, "준호": {"voice": "Charon", "style": "차분하고 설명을 잘하는 톤"}}
    scene: 전체 분위기 한 줄 (예: '친한 두 팟캐스트 진행자가 카페에서 편하게 수다 떠는 느낌'). 모든 줄의 말투 지시 앞에 붙는다.
    save_dir: 결과 wav 를 이 폴더에도 복사 (절대 경로). 줄 수만큼 웹 호출이 이어져 오래 걸린다 (줄당 수십 초) — 길면 나눠서.
    ※ 줄마다 따로 만들어서 줄 사이 억양 연결은 한 번에 만든 것보다 약하다. 자막(SRT)은 만들지 않음."""
    from modules import tts_direct
    from modules.batch import check_save_dir, copy_out
    sd = check_save_dir(save_dir)
    sp = tts_direct.parse_speakers(speakers)
    turns = tts_direct.parse_script(script, sp)
    base = _out_base("gemini_dialogue")
    parts, notes = [], set()
    for i, t in enumerate(turns, 1):
        p = sp[t["speaker"]]
        wav = base.parent / f"{base.name}_{i:03d}.wav"
        style = tts_direct.build_style(scene, p["style"], t["direction"])
        notes.add(await _gemini_make(t["text"], wav, p["voice"], style))
        parts.append(wav)
    out = base.with_suffix(".wav")
    tts_direct.stitch(parts, [t["pause"] for t in turns], out)
    for f in parts:
        f.unlink(missing_ok=True)
    notes.discard("")
    return f"{len(turns)}줄 대화 완성:\n  " + "\n  ".join([str(out)] + copy_out([out], sd)) + "".join(sorted(notes))



# ───────────────────────── 묶음 ─────────────────────────
BATCH_ITEMS_DOC = """items 의 각 항목 (적힌 순서대로 만들어짐):
      Flow: {"id": "char_bach", "kind": "image"|"video", "prompt": "...", "aspect": "16:9", "outputs": 1,
             "model": "omni_flash", "resolution": "720p", "ref_images": ["C:/a.png", "item:char_bach"]}
      타입캐스트: {"id": "narration", "kind": "voice", "text": "대본…" 또는 "lines": [...], "voice": "Piljae", "make_srt": true}
    id 는 파일 이름이 됨(예: scene01 → scene01_1.mp4). "item:<id>" 참조는 그 항목보다 앞에 있어야 함.
    save_dir: 결과를 이 폴더에도 복사 (절대 경로, Claude 가 판단)."""


def _batch_result(m, job):
    from modules import batch
    parts = []
    if job:
        st = job["status"]
        parts.append(f"작업 {job['id']} [{st}]" + (f" — 아직 진행 중. batch_status(batch_id='{m['id']}') 로 다시 확인" if st in ("queued", "running") else ""))
        if job["log"]:
            parts.append("최근 기록:\n  " + "\n  ".join(job["log"][-5:]))
        if job["error"]:
            parts.append("오류: " + job["error"])
    parts.append(batch.status_text(m))
    if job and job.get("proposal"):
        parts.append(batch.quote_text(m, job["proposal"]))
    return "\n".join(parts)


def _batch_job(bid):
    js = [j for j in jobs.all_jobs() if j.get("batch") == bid]
    return js[0] if js else None


def _batch_check(m, q):
    j = _batch_job(m["id"])
    if j and j["status"] in ("queued", "running"):
        raise RuntimeError("이 묶음은 이미 진행 중입니다. batch_status 로 확인하세요.")
    from modules import prefs
    by = {it["id"]: it for it in m["items"]}
    for site in ("flow", "typecast"):
        lim = prefs.daily_limit(site)
        need = sum(r["credits"] for r in q["params"]["items"] if by[r["id"]]["site"] == site)
        if lim is not None and guard.spent_today(site) + need > lim:
            raise RuntimeError(f"오늘 {site} 사용 상한({lim})을 넘습니다 (오늘 {guard.spent_today(site)} + 이번 예상 {need}).")


def _start_batch(m, q, auto, wait_seconds):
    from modules import batch

    def run(job, log, q=q, bid=m["id"]):
        res = batch.run(batch.load(bid), q, job, log, auto=auto)
        mm = batch.load(bid)
        log(f"이 묶음 사용 {sum(r.get('spent', 0) for r in mm['rounds'])} 크레딧 · 오늘 누적 Flow {guard.spent_today('flow')} · 타입캐스트 {guard.spent_today('typecast')}")
        return res
    jid = jobs.submit("batch", run, f"묶음 {m['id']} ({len(q['params']['items'])}건)", q["id"], extra={"batch": m["id"]})
    job = jobs.wait(jid, max(0, min(int(wait_seconds), 55)))
    mm = batch.load(m["id"])
    return [_batch_result(mm, job), *_batch_review(mm, job)]


def _batch_review(m, job):
    """끝난 묶음의 그림·영상을 점검하라는 안내와 미리보기 (최대 6장). 점검할 게 없으면 빈 목록."""
    if not job or job["status"] not in ("done", "partial"):
        return []
    its = [it for it in m["items"] if it["site"] == "flow" and it["status"] == "done" and it["files"]]
    n = m.get("review_round", 0)
    if n:
        its = [it for it in its if it.get("revised_round") == n]       # 방금 고친 항목만 다시 보여 줌
        if not its:
            return []
        txt = (_redo_note(n, "batch_revise 로 문제 항목만 다시 고침") + " 고친 항목: " + ", ".join(it["id"] for it in its)
               + ". 아래는 고친 항목 미리보기.")
    elif not its:
        return []
    else:
        txt = ("점검 항목: " + REVIEW_CHECKS + "\n" + REVIEW_STEPS
               + "\n문제 있는 항목만 batch_revise(batch_id='" + m["id"] + "', revisions={항목id: 고친 프롬프트}) 로 보내세요. "
               "고친 항목을 참조(item:)하는 뒤 장면은 그 결과를 기준으로 만들어졌으므로 함께 넣어 다시 만드세요. 미리보기 순서: "
               + ", ".join(it["id"] for it in its[:6]))
    return [txt] + [t for t in (_thumb(it["files"][0], 512) for it in its[:6]) if t]


@tool
@add_doc(BATCH_ITEMS_DOC)
def batch_quote(items: list[dict], name: str = "", save_dir: str = ""):
    """이미지·영상·음성 여러 건 만들기 1단계 (캐릭터+장면+내레이션 등).
    [사전 확인 모드] 여러 건을 묶어 한 번에 견적 (크레딧 0). 항목별·총액을 보여 주고 확인받은 뒤 batch_generate.
    """
    _need()
    from modules import batch
    m = batch.create(name, batch.normalize_items(items), batch.check_save_dir(save_dir))
    return batch.quote_text(m, batch.quote(m))



@tool
async def batch_generate(quote_id: str, approved_credits: int, wait_seconds: int = 20):
    """[사전 확인 모드] 묶음 견적대로 생성 시작. 허용 창이 사용자의 확인. approved_credits = 견적 총액 그대로.
    서버가 항목을 차례로 만들고, 비싸진 항목·실패한 항목은 보류한 뒤 끝나면 그것만 추가제안으로 돌려줌. batch_status 로 확인."""
    _need()
    from modules import batch
    q = guard.get_quote(quote_id)
    if q["site"] != "batch":
        raise ValueError("묶음 견적이 아닙니다. 한 건짜리는 flow_generate / typecast_generate 를 쓰세요.")
    m = batch.load(q["params"]["batch"])
    _batch_check(m, q)
    q = guard.take_quote(quote_id, "batch", approved_credits)
    return await asyncio.to_thread(_start_batch, m, q, False, wait_seconds)


@tool
@add_doc(BATCH_ITEMS_DOC)
async def batch_create(items: list[dict], name: str = "", save_dir: str = "", wait_seconds: int = 20):
    """이미지·영상·음성 여러 건 바로 만들기 (캐릭터+장면+내레이션 등).
    [사후 보고 모드] 여러 건을 확인 없이 바로 차례로 생성. 끝나면 쓴 크레딧을 한 줄로 알릴 것. batch_status 로 확인.
    """
    _need("report")
    from modules import batch
    m = batch.create(name, batch.normalize_items(items), batch.check_save_dir(save_dir))
    q = batch.quote(m)
    _batch_check(m, q)
    q = guard.take_quote(q["id"], "batch", q["credits"])
    return await asyncio.to_thread(_start_batch, m, q, True, wait_seconds)



@tool
def batch_resume_quote(batch_id: str):
    """[사전 확인 모드] 묶음에서 아직 완료되지 않은 항목(대기·보류)만 다시 견적. '이어서 해 줘'에 사용."""
    _need()
    from modules import batch
    m = batch.load(batch_id)
    j = _batch_job(batch_id)
    if j and j["status"] in ("queued", "running"):
        raise RuntimeError("이 묶음은 아직 진행 중입니다. batch_status 로 확인하세요.")
    return batch.quote_text(m, batch.quote(m, note="이어서 만들기: 완료되지 않은 항목만"))


@tool
async def batch_resume(batch_id: str, wait_seconds: int = 20):
    """[사후 보고 모드] 묶음에서 아직 완료되지 않은 항목만 바로 이어서 생성. 완료된 항목은 다시 만들지 않음."""
    _need("report")
    from modules import batch
    m = batch.load(batch_id)
    q = batch.quote(m, note="이어서 만들기")
    _batch_check(m, q)
    q = guard.take_quote(q["id"], "batch", q["credits"])
    return await asyncio.to_thread(_start_batch, m, q, True, wait_seconds)


@tool
async def batch_status(batch_id: str, wait_seconds: int = 30, previews: bool = False):
    """묶음 진행 상황: 항목별 상태·파일·보류 이유, 끝났으면 추가제안. previews=True 면 완료된 결과 미리보기(최대 6장)."""
    from modules import batch
    j = _batch_job(batch_id)
    if j:
        j = await asyncio.to_thread(jobs.wait, j["id"], max(0, min(int(wait_seconds), 55)))
    m = batch.load(batch_id)
    out = [_batch_result(m, j)]
    review = _batch_review(m, j)
    if review:                                      # 끝난 묶음은 미리보기와 재검토 안내를 함께 줌
        return out + review
    if previews:
        files = [it["files"][0] for it in m["items"] if it["status"] == "done" and it["files"]
                 and not it["files"][0].lower().endswith((".mp3", ".srt"))]
        out += [t for t in (_thumb(f, 512) for f in files[:6]) if t]
    return out


@tool
async def batch_revise(batch_id: str, revisions: dict[str, str], wait_seconds: int = 20, approved_extra: bool = False):
    """묶음 결과를 점검해 찐빠를 찾았을 때, 그 항목들만 디렉팅(프롬프트)을 고쳐 다시 만든다. 승인 없이는 묶음당 최대 2번.
    revisions: {"항목id": "고친 프롬프트", ...} — Flow 이미지·영상 항목만. 고친 항목을 item: 으로 참조하는 뒤 항목도 함께 넣을 것.
    approved_extra: 2번을 넘겨 더 고치는 것을 사용자가 승인했을 때만 True (이유와 함께 먼저 승인을 받을 것).
    고치기 전 파일은 묶음 폴더의 before_review/roundN 에 남는다.
    [사후 보고 모드] 바로 다시 만듦 (크레딧 한 번 더). [사전 확인 모드] 견적만 돌려줌 → 사용자 확인 뒤 batch_generate."""
    from modules import batch, prefs
    m = batch.load(batch_id)
    j = _batch_job(batch_id)
    if j and j["status"] in ("queued", "running"):
        raise RuntimeError("이 묶음은 아직 진행 중입니다. batch_status 로 확인하세요.")
    n = m.get("review_round", 0) + 1
    if n > MAX_AUTO_REDO and not approved_extra:
        raise RuntimeError(f"이 묶음은 이미 {MAX_AUTO_REDO}번 고쳐 다시 만들어 자동 한도에 도달했습니다. 사용자에게 이유(무엇이 아직 이상한지, 왜 계속 그런지, "
                           "어떻게 고칠 건지)와 크레딧이 더 든다는 것을 적어 승인을 요청하세요. 승인하면 approved_extra=True 로 다시 부르세요.")
    by = {it["id"]: it for it in m["items"]}
    if not revisions:
        raise ValueError("revisions 가 비었습니다 (문제 없으면 이 도구를 부르지 말고 그대로 보고하세요)")
    for iid, newp in revisions.items():
        it = by.get(iid)
        if not it or it["site"] != "flow":
            raise ValueError(f"'{iid}' 는 이 묶음의 Flow 이미지·영상 항목이 아닙니다")
        if not str(newp).strip():
            raise ValueError(f"'{iid}' 의 고친 프롬프트가 비었습니다")
    import shutil
    keep = Path(m["dir"]) / "before_review" / f"round{n}"
    keep.mkdir(parents=True, exist_ok=True)
    for iid, newp in revisions.items():
        it = by[iid]
        for f in it["files"]:
            if Path(f).exists():
                shutil.move(f, keep / Path(f).name)
        it["params"]["prompt"] = str(newp).strip()
        it.update(status="new", files=[], error=None, revised=True, revised_round=n,
                  note=f"재검토 {n}회째로 디렉팅을 고쳐 다시 만듦 (이전 파일: before_review/round{n})")
    m["review_round"] = n
    batch.save(m)
    later = [i["id"] for i in m["items"] if i["id"] not in revisions and i["status"] == "done"
             and any(r == f"item:{k}" for r in i["params"].get("ref_images", []) for k in revisions)]
    warn = (f"\n주의: {', '.join(later)} 은(는) 고치기 전 그림을 참조해 만들어져 어긋날 수 있습니다. "
            "어긋나 보이면 다음 재검토에 함께 넣어 고치세요." if later else "")
    q = batch.quote(m, only_ids=set(revisions), note="재검토로 고친 항목만 다시 만들기")
    if prefs.mode() != "report":
        return batch.quote_text(m, q) + warn
    _batch_check(m, q)
    q = guard.take_quote(q["id"], "batch", q["credits"])
    res = await asyncio.to_thread(_start_batch, m, q, True, wait_seconds)
    return res + [warn] if warn else res


@tool
def list_batches(limit: int = 10):
    """최근 묶음 목록 (대화가 끊겼을 때 이어서 하기용)."""
    from modules import batch
    rows = []
    for m in batch.list_all()[:limit]:
        cnt = {}
        for it in m["items"]:
            cnt[it["status"]] = cnt.get(it["status"], 0) + 1
        j = _batch_job(m["id"])
        rows.append(f"- {m['id']} ({m['name']}) " + ", ".join(f"{k} {v}" for k, v in cnt.items())
                    + (f" · 작업 {j['status']}" if j else ""))
    return "\n".join(rows) or "묶음이 없습니다."


# ───────────────────────── 설정 ─────────────────────────
@tool
def get_preferences():
    """지금 크레딧 확인 방식(사전 확인/사후 보고)과 하루 상한."""
    from modules import prefs
    return prefs.text() + ("" if prefs.mode() else "\n\n" + prefs.SETUP_MSG)


@tool
def set_preferences(approval_mode: Literal["confirm", "report"], daily_limit_flow: int | None = None,
                    daily_limit_typecast: int | None = None):
    """크레딧 확인 방식 저장 (처음 1회, 또는 사용자가 바꾸고 싶을 때). 반드시 사용자가 고른 대로만.
    approval_mode: confirm(사전 확인) | report(사후 보고).
    daily_limit_flow / daily_limit_typecast: 하루 상한 크레딧. 안 주면 지금 값 유지, -1 이면 상한 없앰."""
    from modules import prefs
    prefs.save(approval_mode, daily_limit_flow, daily_limit_typecast)
    tip = ""
    if not config.MOCK:
        from modules import cc_perms
        try:
            cc_perms.apply_mode(approval_mode)
            tip = ("\n(이제 묻지 않고 바로 만듭니다. 크레딧 안 드는 확인 도구도 허용 창 없이 돕니다.)" if approval_mode == "report" else
                   "\n(만들 때마다 예상 크레딧이 적힌 허용 창이 뜹니다. 크레딧 안 드는 확인 도구는 허용 창 없이 돕니다.)")
        except Exception as e:
            tip = f"\n(Claude Code 허용 목록은 바꾸지 못했습니다: {e})"
    return "저장했습니다.\n" + prefs.text() + tip


# ───────────────────────── 작업·기록 ─────────────────────────
@tool
async def job_status(job_id: str, wait_seconds: int = 30):
    """작업 진행 확인. wait_seconds(최대 55) 동안 끝나기를 기다렸다가 상태·로그·파일·미리보기를 돌려줌."""
    job = await asyncio.to_thread(jobs.wait, job_id, max(0, min(int(wait_seconds), 55)))
    return _job_result(job)


@tool
def cancel_job(job_id: str):
    """아직 시작 전(queued)인 작업 취소. 진행 중인 묶음은 지금 항목까지만 만들고 멈춤(남은 항목은 보류)."""
    return jobs.cancel(job_id)


@tool
def list_outputs(limit: int = 20):
    """최근 작업(이번 서버 실행 중)과 크레딧 사용 기록, 만든 파일 경로."""
    rows = []
    for j in jobs.all_jobs()[:limit]:
        rows.append(f"- {j['id']} [{j['status']}] {j['summary']}" + (f"\n    " + "\n    ".join(j["files"]) if j["files"] else ""))
    led = guard.ledger(limit)
    led_txt = "\n".join(f"- {r['time']} {r['site']} {r['credits']}크레딧 {r.get('note', '')}"
                        + (f"\n    " + "\n    ".join(r["files"]) if r["files"] else "") for r in reversed(led))
    return (f"[이번 실행 작업]\n{chr(10).join(rows) or '(없음)'}\n\n[크레딧 사용 기록 (최근)]\n{led_txt or '(없음)'}\n\n"
            f"결과 폴더: {config.OUTPUT_DIR}")


@tool
def credit_summary():
    """오늘 사용한 크레딧(이 도구로 쓴 것)과 하루 상한, 기록된 단가."""
    from modules import flow, prefs
    seen = flow.seen_credits()
    lines = [f"오늘 사용: Flow {guard.spent_today('flow')} · 타입캐스트 {guard.spent_today('typecast')}",
             prefs.text(),
             "화면에서 확인한 단가: " + (", ".join(f"{k}={v:g}" for k, v in seen.items()) or "(아직 없음)"),
             "모드: " + ("연습(가짜 파일, 크레딧 0)" if config.MOCK else "실제")]
    return "\n".join(lines)


@tool
def list_options():
    """고를 수 있는 Flow 모델·비율·화질과 타입캐스트 목소리."""
    from modules import flow
    ms = "\n".join(f"- {k}: {v['label']} (개당 {flow.known_price('video', k, '720p')[0]:g}"
                   f"{'' if flow.known_price('video', k, '720p')[1] else ' 추정'}){' · 720p 고정' if v.get('fixed_res') else ''}"
                   for k, v in config.VIDEO_MODELS.items())
    vs = "; ".join(f"{g}: " + ", ".join(f"{a}({b})" for a, b in lst) for g, lst in config.TYPECAST_VOICES.items())
    return (f"Flow 영상 모델:\n{ms}\n이미지 비율: {config.IMAGE_ASPECTS} / 영상 비율: {config.VIDEO_ASPECTS} / 화질: {config.RESOLUTIONS}\n"
            f"타입캐스트 목소리: {vs} (목록에 없는 목소리도 영문 이름으로 가능)")


# ───────────────────────── 브라우저 ─────────────────────────
@tool
async def start_browser(visible: bool = False):
    """자동화용 크롬 켜기. 기본은 화면 밖(백그라운드). 처음 한 번은 visible=True 로 켜서 Flow·타입캐스트에 로그인."""
    if config.MOCK:
        return "연습 모드라 크롬이 필요 없습니다."
    from modules import chrome
    return await asyncio.to_thread(chrome.start, visible)


@tool
async def show_browser(visible: bool = True):
    """자동화용 크롬 창을 화면에 꺼내기(visible=True) / 화면 밖으로 숨기기(False). 작업은 그대로 계속됨."""
    if config.MOCK:
        return "연습 모드라 크롬이 없습니다."
    from modules import chrome
    return await asyncio.to_thread(chrome.show, visible)


@tool
async def browser_status():
    """자동화용 크롬이 켜져 있는지, 화면 밖인지, Flow·타입캐스트 탭이 있는지."""
    if config.MOCK:
        return "연습 모드 (크롬 사용 안 함)"
    from modules import chrome
    return str(await asyncio.to_thread(chrome.status))


@tool
async def setup_check(wait_for_login: int = 0):
    """처음 설정 점검 (크레딧 0): ffmpeg · 자동화용 크롬 · Flow 로그인 · 타입캐스트 로그인 · 크레딧 확인 방식.
    로그인이 안 돼 있으면 크롬 창을 화면에 꺼내 두고 무엇을 하면 되는지 알려 줌. 다 되면 창을 다시 숨김.
    wait_for_login: 로그인 안 된 사이트가 있을 때 사용자가 로그인할 때까지 기다릴 초(최대 45). 처음 설정 때 40 정도로 부르면 왕복이 줄어듦."""
    from modules import setup_check as sc
    w = max(0, min(int(wait_for_login), 45))      # ❌ 인 사이트를 이 시간(초) 동안 5초마다 다시 확인 (그 사이 사용자가 로그인)
    jid = jobs.submit("setup", lambda job, log: job.update(text=sc.run(log, w)) or {}, "설정 점검")
    job = await asyncio.to_thread(jobs.wait, jid, 55)
    if job.get("error"):
        raise ToolError(f"설정 점검 실패: {job['error']}")
    return _job_result(job)


@tool
async def studio_version():
    """설치된 Studio MCP 버전과, 깃허브에 새 버전이 있는지 확인 (업데이트는 UPDATE.bat)."""
    from modules import updater
    return await asyncio.to_thread(updater.check_text)


@tool
async def diagnose_browser():
    """막혔을 때: Flow·타입캐스트 탭의 버튼 목록과 스크린샷을 diagnose/ 에 저장 (클릭 안 함, 크레딧 0)."""
    from modules import diagnose
    logs = []
    await asyncio.to_thread(diagnose.run, None, logs.append)
    return "\n".join(logs) or f"진단 파일을 {config.ROOT / 'diagnose'} 에 저장했습니다."


if __name__ == "__main__":
    mcp.run()
