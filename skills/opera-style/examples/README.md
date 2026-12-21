# 예제 영상 코드 (실제로 만든 것)
- `last_leaf_make_show.py` + `last_leaf_prep_voice.py` : 두 사람 대화(마지막 잎새, 28.6초). 침대+인물+이불 레이어, 창문 안 잎 움직임, 비, 커튼.
- `rigoletto_make_show.py` + `rigoletto_prep_voice.py` : 한 사람 독백(리골레토 저주, 23.7초). 번개·붉은 맥박·떨림.

- `barber_felt_make_show.py` : 세비야의 이발사 도입 40초, **납작 펠트 컷아웃**(옵션 스타일, `reference/felt_style.md`). 말 없이 자막만, 가로 + 세로 쇼츠(`--aspect 9:16`), 장면별 BGM(`bgm_mix.wav`), 인물별 아바타 자르기. 에셋은 작품 폴더에 따로 만든다.
- `traviata_*.py` : 15분 긴 극(라 트라비아타). `story.py`(블록·무대 계획·수정 덧붙임), `assemble_audio.py`(나레이션+대사 조립, 나레이터 흉내 구간 덮어쓰기), `make_show.py`(병렬 렌더·시선·엑스트라·카메라·스포트라이트), `make_cards.py`(닫힌 커튼 설명 카드), `glance.py`. 자세한 설명은 `reference/long_play.md`. 경로가 `traviata` 폴더 기준이니 복사 후 바꿔 쓴다.

## 쓰는 법
1. `C:\...\DoMoreThings-main\assets\<새 작품>\` 폴더를 만들고 예제 두 파일을 `make_show.py`, `prep_voice.py` 로 복사한다.
2. 이 코드는 **작품 폴더 안에** `voice.wav`, `timing.json`, `v2/`(자른 PNG: grandpa·girl·bed·props 등)이 있다고 가정한다. 폴더 이름·번호는 자기 작품에 맞게 바꾼다.
3. 맨 위 `sys.path.insert(0, r"C:\Users\USER\.claude\skills\opera-style\scripts")` 줄로 `defringe`, `stage_curtain` 을 가져온다 (스킬 폴더 그대로 둘 것).
4. 바꿀 것: 에셋 경로·배율, `GIRL_POSES`/`GPA_POSES`(포즈 표), `SUBS`(자막), 배치 숫자(`BED_X`, `FLOOR_Y` 등), 배경 그림 경로.
5. `python make_show.py test` → `preview/grid_new.jpg` 확인(확대) → `python make_show.py render`(백그라운드).
