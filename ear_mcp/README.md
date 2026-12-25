# 귀 MCP
클로드가 소리 파일을 분석하게 해 주는 도구. PC 안에서만 처리하고 크레딧이 들지 않습니다. 원본 파일은 읽기만 합니다.

- 기능: listen(훑어 듣기) moments(격한 순간) beats(박자) pitch(음높이·음정) compare(연주 비교) transcribe(받아쓰기·자막) ear_status(긴 작업 확인)
- 유튜브: 파일 대신 영상 주소를 줘도 됩니다. 소리만 `yt_tmp/` 에 임시로 받고, 하루 지난 것은 다음에 쓸 때 지웁니다. 비공개·로그인 필요 영상, 재생목록, 2시간 넘는 영상은 안 됩니다. 갑자기 안 되면 앱을 끄고 `UPDATE.bat` 실행.
- 설치: 저장소 맨 위 폴더의 `INSTALL_EAR.bat` 더블클릭 (인터넷 필요, 약 2.2GB, Studio MCP 를 먼저 설치). 끝나면 앱 재시작. 새 코드는 Studio MCP 업데이트 때 함께 들어옵니다.
- 결과 파일: `out/` (지워도 됩니다)
- 구성: `server.py` 서버, `ear/` 분석 코드, `models/` 음성 인식 모델, `.venv`·`python` 전용 파이썬 3.12
- 시험: `.venv\Scripts\python tests\t_music.py` (t_inst, t_pitch, t_speech2, t_server, t_youtube 도 있음)
- 폴더를 옮기면 등록이 끊깁니다. 등록 해제: `claude mcp remove ear -s user`
- 한계: pitch 는 한 번에 한 음인 소리용. 빠르기가 자유로운 노래는 박자를 믿기 어려움. 배경음악 위의 말은 시각이 덜 정확함.
