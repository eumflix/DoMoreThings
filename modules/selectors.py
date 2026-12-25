"""★ Flow·타입캐스트 화면 요소는 전부 여기에만 적습니다. ★
사이트 화면이 바뀌어서 멈추면 이 파일만 고치면 됩니다.

각 항목은 '후보 목록'입니다. 위에서부터 차례로 찾아보고 처음 보이는 것을 씁니다.
(한국어/영어 화면 둘 다 대비)

※ 알파 버전: 아래 값은 추정치입니다. PC에서 실제 화면을 보면서 한 번 맞춰야 합니다.
  맞추는 법: 크롬에서 요소 오른쪽 클릭 → 검사 → 보이는 글자나 aria-label 을 여기 적기
"""

FLOW = {
    # ── 첫 화면 (2026-12 '나노바나나 3' 개편: 홈은 입력창 + '빠른 흐름'/'프로젝트' 탭) ──
    # '새 프로젝트' 버튼은 홈의 '프로젝트' 탭 안에만 있음 → 먼저 이 탭을 눌러야 함
    "home_projects_tab": ["role=tab[name=/프로젝트|Projects/]"],
    "close_popup": ["role=button[name=/close|닫기/i]", "[aria-label*='close' i]", "[aria-label*='닫기']"],
    "new_project": ["role=button[name=/새 프로젝트|New project/i]", "text=/새 프로젝트|New project/i",
                    "role=button[name=/add_2|add/]"],

    # ── 작업 화면 ──
    "prompt_box": ["[role='textbox'][aria-label*='만들고 싶으신가요']", "[role='textbox'][aria-label*='목표를 설명']", ".ProseMirror[role='textbox']", "[role='textbox']", "textarea", "[contenteditable='true']"],
    "generate_btn": ["[aria-label='생성 시작']", "button[type='submit']", "role=button[name=/만들기|생성|Create|Generate|arrow_forward/i]",
                     "button[aria-label*='Create' i]", "button:has-text('arrow_forward')"],
    "add_ref_btn": ["[aria-label='프롬프트 상자에 소재 추가']", "role=button[name=/소재 추가|Add ingredient/i]"],
    "file_input": ["input[type='file']"],
    # 영상 결과 저장 (확인됨): 타일 열기 → 상단 download 아이콘 → 메뉴(270p GIF / 720p 원본 크기 / 1080p / 4K 업스케일·50크레딧) → '원본 크기'
    "media_download_btn": "button[aria-label='미디어 다운로드']",
    "original_size_label": "원본 크기",      # 크레딧 안 드는 항목 (2026-12 이미지 메뉴: '1K 원본 크기(1K)' / '2K 업스케일링됨' / '4K 업스케일링됨'). 업스케일은 절대 누르지 말 것
    "back_btn": "button[aria-label*='뒤로']",
    "clear_prompt": "[aria-label='프롬프트 지우기']",   # 프롬프트 상자의 ✕ (참조 이미지·글 전부 지움, 확인됨)
    "add_to_prompt": "프롬프트에 추가",   # 패널에서 파일을 고르면 나타나는 버튼 — 눌러야 입력칸에 붙고 패널이 닫힘 (확인됨)
    "upload_label": "미디어 업로드",    # '+' 를 누르면 뜨는 애셋 패널 안의 업로드 버튼 (확인됨)

    # ── 설정창 (스크린샷 기준: 아래 '동영상 · 720p · 8초 x2' 칩을 누르면 열림) ──
    "settings_chip": ["[aria-label='설정 트리거']", "role=button[name=/(동영상|이미지|Video|Image) ·/]",
                      "text=/(동영상|이미지|Video|Image) · /"],
    # 설정창 버튼 글자 (버튼 안 아이콘 글자는 자동으로 빼고 비교)
    "tab_video":  ["동영상", "Video"],
    "tab_image":  ["이미지", "Image"],
    "mode_frames": ["프레임", "Frames"],
    "mode_ingredients": ["소재", "Ingredients"],
    "ratio": ["{ratio}"],                   # 9:16
    # 이미지 탭의 비율은 라디오가 아니라 드롭다운 (aria-label '가로세로 비율: 16:9' → 메뉴 항목 '16:9 와이드스크린'). 영상 탭은 16:9/9:16 라디오 그대로.
    "aspect_trigger": "button.aspect-ratio-menu-trigger",
    "resolution": ["{res}"],                # 720p / 360p (Veo 3.1 Lite 는 화질 선택 없음)
    "outputs": ["x{n}"],                    # x1 ~ x4
    # '생성 시 48 크레딧이 사용됩니다' — 실제 화면은 숫자가 <a> 안에 들어 있어 text= 로는 못 잡음 → :has-text 사용
    # (2026-12 확인: <flow-credit-cost-label><span><span>생성 시 <a>0 크레딧</a>이 사용됩니다)
    "cost_text": "flow-credit-cost-label, span:has-text('크레딧이 사용'), span:has-text('credits will be used'), span:has-text('credit will be used')",

    # ── 결과물 ──
    "result_video": "video",
    "result_image": "img",          # 새로 생긴 큰 이미지(가로세로 200px 이상)만 결과로 봄
    "error_text": ["text=/실패|오류|Failed|couldn't|policy/i"],
    # Flow 가 잠깐 못 만든 것 (2026-12 확인: 채팅에 '문제가 발생했습니다. 다시 시도해 주세요.' + [다시 시도]). 같은 요청을 다시 보내면 됨
    "glitch_text": ["text=/문제가 발생했습니다|Something went wrong/i"],
}

FLOWMUSIC = {
    # 2026-12 실제 화면 확인 (www.flowmusic.app): 곡은 'Producer' AI 와 채팅으로 만듦. 홈 → /session/<id> 채팅 화면.
    "chat_box": ["[aria-label='Chat message']", "[role='textbox'][aria-label*='Message' i]"],
    "send_btn": "button[aria-label='Send message']",
    # 채팅에 올라오는 곡 카드의 ⋯ 버튼. aria-label 이 'More options for <곡 제목>' (카드 맨 아래 플레이어에도 숨은 사본이 있어서 보이는 것만 씀)
    "song_more": "button[aria-label^='More options for ']",
    "song_more_prefix": "More options for ",
    # ⋯ 메뉴: Remix / Open in editor / New side chat / Edit details / Share / Publish / Download ▸ / Add to playlist / … / Delete
    "download_item": "Download",
    # Download ▸ 하위 메뉴: M4A · MP3 · WAV · As stems  (글자 그대로 눌러야 함. 'Delete' 와 가깝게 붙어 있으니 반드시 정확히 일치로)
    "formats": {"mp3": "MP3", "m4a": "M4A", "wav": "WAV"},
    # 로그인 전 첫 화면: '로그인' / '가입하기' 버튼, '시작하기' → 'Google로 계속하기'
    "logged_out_labels": ["로그인", "가입하기", "Log in", "Sign up"],
}

TYPECAST = {
    # 글자로 찾는 버튼들 (보이는 글자 그대로, 대소문자 무시)
    "cookie_labels": ["DECLINE ALL", "ACCEPT", "모두 거부", "동의"],
    "tooltip_close": ["Close", "닫기"],
    # 대시보드 → Create new → 메뉴에서 New Project (스크린샷 확인)
    "create_new_labels": ["Create new", "새로 만들기"],
    "new_project_labels": ["New Project", "새 프로젝트"],
    # 에디터: 문단 입력칸 (확인 필요 → 진단 파일로 맞출 예정)
    "editor": [".ProseMirror", "[contenteditable='true']"],   # 확인됨: ProseMirror
    # 목소리 변경 (확인됨): 머리말 이름 → 드롭다운 → ⋮ → Change → Character Casting(검색·카드·Change)
    "voice_name": ".actor-color-name .actor-name",
    "voice_dropdown": ".actor-color-name",
    "voice_more": ".actors button:has(.IconMore)",
    # 다운로드: 아이콘 → 'Download format' 창 (Audio / Video) ← 확인됨. 이후 단계는 미확인
    # 좁은 창(모바일 레이아웃, 코드가 이 크기로 고정함): button.mobile-download-button. 넓은 창(PC)은 상단 'Download' 버튼 → 'Audio file'
    "download_btn": ["button.mobile-download-button", "button.t-button:has-text('Download')"],
    "download_labels": ["Download", "다운로드"],
    "download_audio_labels": ["Audio", "Audio file", "MP3", "오디오 파일"],
    "download_srt_labels": ["Subtitle", "SRT", "자막"],
    "download_confirm_labels": ["Download", "다운로드", "확인", "OK"],
}
