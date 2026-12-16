"""Claude Code 전역 메모(~/.claude/CLAUDE.md)에 '이 PC 에는 이미지·영상·음성 생성 도구가 있다'는 안내를 넣음.
Claude Code 는 MCP 도구가 많으면 도구를 숨겨 두고(검색해야 보임) 필요할 때만 불러오는데,
그러면 Claude 가 도구가 있는 줄 모르고 '이미지 생성 도구가 없다'고 답할 수 있음. CLAUDE.md 는 항상 읽히므로 여기에 적어 둠."""
import re
from pathlib import Path

START, END = "<!-- studio-mcp:start -->", "<!-- studio-mcp:end -->"
BLOCK = f"""{START}
## 이미지·영상·음성 만들기 (Studio MCP)
이 PC 에는 Studio MCP(도구 이름 `mcp__studio__*`)가 설치돼 있어서, 구글 Flow 로 실사·일러스트 **이미지**와 짧은 **영상**을,
타입캐스트로 한국어 **음성**을 실제로 만들 수 있다.
- 사용자가 이미지·그림·사진·캐릭터·장면·영상·음성·내레이션을 만들어 달라고 하거나, 작업에 그런 파일이 필요하면
  '이미지 생성 도구가 없다'고 하거나 다른 서비스용 프롬프트만 주지 말고 이 도구로 직접 만든다.
- 도구 목록에 안 보이면 도구 검색(ToolSearch, 검색어: studio flow image)으로 `mcp__studio__` 도구를 불러온 뒤 쓴다.
- 쓰는 순서·크레딧 확인 방식은 studio 서버 안내를 따른다 (처음이면 setup_check 부터).
- SVG·코드로 그리는 건 아이콘·로고·도표, 또는 사용자가 콕 집어 원할 때만.
{END}"""


def path():
    return Path.home() / ".claude" / "CLAUDE.md"


def ensure():
    """안내 블록을 넣거나 최신 내용으로 바꿈. 바뀌었으면 True."""
    p = path()
    old = p.read_text(encoding="utf-8") if p.exists() else ""
    if START in old and END in old:
        new = re.sub(re.escape(START) + r".*?" + re.escape(END), lambda m: BLOCK, old, flags=re.S)
    else:
        new = (old.rstrip() + "\n\n" if old.strip() else "") + BLOCK + "\n"
    if new == old:
        return False
    p.parent.mkdir(parents=True, exist_ok=True)
    p.write_text(new, encoding="utf-8")
    return True


def remove():
    p = path()
    if p.exists():
        old = p.read_text(encoding="utf-8")
        p.write_text(re.sub(r"\n*" + re.escape(START) + r".*?" + re.escape(END) + r"\n?", "\n", old, flags=re.S).strip() + "\n",
                     encoding="utf-8")
