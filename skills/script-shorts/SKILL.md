---
name: script-shorts
description: 제목이나 한두 줄 줄거리만 받아 정해진 폼의 대본(script.json)을 써 주고, 그 대본을 쇼츠 여러 편으로 쪼갤 것을 전제로 시간을 배분한 뒤, 쇼츠(세로 9:16) 각각 + 종합편 롱폼(가로 16:9)을 투트랙으로 렌더링한다. '대본 써줘', '제목만 줄게 대본', '쇼츠로 나눠줘', '쇼츠 만들어줘', '롱폼이랑 쇼츠 같이', '10분오페라 대본', '인형극 대본' 요청에 쓴다. 그림(인형·배경)은 opera-style 또는 puppet-style 이 맡고, 이 스킬은 대본·시간 배분·쇼츠 분할·투트랙 렌더 진행을 맡는다.
---

# 대본 + 쇼츠 (롱폼과 쇼츠를 한 대본에서)

스킬 폴더: `C:\Users\USER\.claude\skills\script-shorts\` (아래 경로는 이 폴더 기준)

```
SKILL.md                    이 문서 (순서 + 지킬 규칙)
reference/script_form.md    대본 폼(script.json 칸 설명) + 쓰는 법
reference/shorts_rules.md   쇼츠 구성 규칙 (훅·길이·끝맺음·독립성)
scripts/script_plan.py      check(시간 배분 점검) · md(사용자에게 보여 줄 폼) · flat(대사 순서 목록)
scripts/shorts_split.py     실제 음성 길이(timing.json)로 쇼츠별 자르는 시각 → shorts_plan.json
scripts/render_dual.py      쇼츠 N편 + 롱폼 투트랙 렌더 (native / crop 모드)
examples/demo_script.json   쇼츠 3편짜리 완성 대본 예시 (달빛 우체통)
examples/demo_opera_script.json  프롤로그·본극·에필로그를 갖춘 오페라 대본 예시 (라 트라비아타 맛보기)
examples/mini_make_show.py  '렌더 계약'을 지키는 가장 작은 쇼 코드 (인형 없이 자막만, 시험·참고용)
```
Python 표준 라이브러리 + ffmpeg 만 쓴다. 그림·음성은 Studio MCP(`mcp__studio__*`)가 만든다 (SVG·코드로 인물을 그리지 않는다).
결과 보고는 한국어. 말은 항상 "키 이미지"(opera-style 용어).

## 진행 순서 (반드시 이 순서)
1. **입력 받기.** 사용자가 준 제목·한두 줄을 그대로 쓴다. 빠진 건 **묻지 말고 기본값**을 정하고 보고에 적는다:
   롱폼 목표 길이(기본: 쇼츠 4~8편 × 약 50초), 그림체(기본: 미정 → 렌더 때 opera-style / puppet-style 중 고름), 등장인물 수(2~4명).
2. **오페라(또는 `frame: opera`)면 틀부터 잡는다:** 막 열리기 전 해설(프롤로그: 작품 소개·작곡가·알아두면 좋은 것·관전 포인트)과 막 닫힌 뒤 해설(에필로그: 내용 마무리·작곡가의 일생·극과 이은 짧은 마무리)을 **반드시** 넣는다 → `reference/script_form.md` '오페라 틀'. 사실은 확실한 것만 쓰고 모르면 `WebSearch` 로 확인한다.
2-0. **오페라는 장면마다 `music`**(그 장면의 유명 아리아 또는 분위기)을 적는다. 아리아 음원은 저작권 없는 연주만 쓰고, 없으면 사용자에게 파일을 요청한다 → `opera-style/reference/bgm.md`.
2-1. **쇼츠 구성표.** 이야기를 쇼츠 단위(편)로 나눠 편마다 `title` · `hook`(첫 3초) · 끝맺음(`cliff` 또는 `resolve`) · `end_card` 를 정한다 → `reference/shorts_rules.md`.
3. **대본 쓰기 → `script.json`** (`reference/script_form.md`). 대사는 구어체(짧은 문장·추임새·`...` 호흡). 장면마다 `short`(몇 번 쇼츠), `beat`, `emotion` 을 적는다.
4. **점검:** `python scripts/script_plan.py check script.json` — ❌ 는 반드시 고치고, ⚠️ 는 고치거나 이유를 한 줄로 적는다. 시간은 **어림**(초당 5음절)이다.
5. **폼을 사용자에게 보여 주고 승인받기:** `python scripts/script_plan.py md script.json` 의 출력을 그대로 보여 준다(쇼츠별 구성·장면·대사·예상 초). 피드백은 한 번에 한 단계씩 반영하고 `check` 를 다시 돌린다. **승인 전에는 음성·이미지를 만들지 않는다**(크레딧·시간 낭비).
6. **그림·음성:** 선택한 그림체 스킬을 따른다 — `opera-style`(키 이미지·포즈 시트·누끼) 또는 `puppet-style`. 음성은 `python scripts/script_plan.py flat script.json` 의 순서대로 **인물별로** 만든다(opera-style `reference/show_pipeline.md` 1~2: 타입캐스트가 연결돼 있으면 먼저 묻고, 아니면 제미나이 TTS). 다듬기는 `opera-style/examples/*_prep_voice.py` 를 복사해 쓰되 **구간 수 = 대본 줄 수** 여야 한다(assert).
7. **쇼츠 분할:** `python scripts/shorts_split.py script.json timing.json --out shorts_plan.json` — **진짜 음성 길이**로 쇼츠별 시각을 정한다. ⚠️(59초 초과·20초 미만)가 나오면 대본으로 돌아가 대사를 줄이거나 장면을 옮기고 음성을 다시 맞춘다(새 녹음 없이 줄 잘라 쓰기 가능).
8. **미리보기:** 쇼 코드의 `test` 로 **스크린샷 약 10장**(쇼츠마다 시작 프레임과 끝 카드 포함, 가로·세로 양쪽)을 `SendUserFile` 로 보내고 승인받는다. **보내기 전에 `opera-style/reference/preview_checklist.md` 로 자체 점검**(`preview_audit.py sheet/init/verify`)해 자막 아바타·세로 배치 등 빠진 것을 먼저 잡는다. 승인 전에는 렌더링을 시작하지 않는다.
9. **투트랙 초안(저화질):** `python scripts/render_dual.py shorts_plan.json --show <make_show.py> --out out --draft` → 쇼츠 `out/shorts/*_short01.mp4 …` + 롱폼 `out/long/*_long.mp4`. 보내고 피드백을 받는다.
10. **고화질:** 사용자가 요청한 뒤에만 `--draft` 없이. 일부만 다시 뽑을 때는 `--only 2,5`(쇼츠), `--shorts-only` / `--long-only`.

## 렌더 두 갈래 (render_dual.py)
- **native (기본):** 쇼 코드가 '렌더 계약'을 지키면 쇼츠를 **세로 구도로 직접 다시 그린다** (인물·배경·자막을 9:16 에 맞게 재배치). 가장 보기 좋다.
- **crop:** 쇼 코드가 계약을 모를 때. 롱폼을 한 번만 렌더링하고 쇼츠는 ffmpeg 로 잘라 **흐린 확대 배경 위에 가로 영상을 얹은 9:16** 으로 만든다. 자막은 롱폼에 구워진 그대로라 작다. 임시·초안용으로 말하고, 최종은 native 를 권한다.
- 모드를 정할 때: 쇼 코드를 새로 만들거나 고칠 수 있으면 native, 이미 있는 영상 코드를 그대로 써야 하면 crop 으로 먼저 초안을 뽑는다.

### 렌더 계약 (쇼 코드 `make_show.py` 가 지킬 명령줄)
```
python make_show.py render [draft] --range T0 T1 --aspect 9:16|16:9 --out FILE [--part 1/8] [--title 문구] [--end-card 문구]
```
- `T0 T1` 은 **영상 시각**(초) = 음성 시각 + 0.9초(OFF). 롱폼은 `0 ~ (음성 길이 + 0.9 + 1.1)`. 음성은 `adelay` 로 OFF 만큼 늦추고 `atrim` 으로 범위를 자른다.
- `draft` 는 저화질(롱폼 640×360, 쇼츠 360×640). 정상 종료(0)하고 `FILE` 이 생겨야 성공.
- 쇼츠에는 `--part` 배지(예 `3/8편`)와 첫 화면 제목, 마지막 2초 `--end-card` 문구를 올린다.
- 9:16 에서는 가로 구도를 그대로 쓰지 않는다: 인물 키를 화면 높이의 약 35~45%로 키우고, 자막을 아래 1/3 에 큰 글자로, 배경은 세로로 다시 배치한다. 참고 구현은 `examples/mini_make_show.py`(자막만).
- **opera-style 예제 3개(`last_leaf`·`rigoletto`·`traviata`)는 이 계약을 이미 지킨다** — 공통 도구 `opera-style/scripts/shorts_kit.py` 가 가상 카메라(9:16 창이 말하는 인물을 따라감)와 세로용 큰 자막을 맡는다. 새 작품은 예제를 복사하면 된다. 자기 쇼 코드에 붙일 때는 `frame(t, subs=True)` 로 자막을 끌 수 있게 하고 `focus(t)`·`sub_for(t)` 를 정의한 뒤 `main()` 에서 `kit.run(...)` 을 부른다 (`last_leaf_make_show.py` 의 `main` 참고). 세로 미리보기: `python make_show.py test --aspect 9:16 [시각…]`.

## 사용자 선호 (opera-style 에서 이어받음)
- 초안은 저화질, 고화질은 요청 시에만. 스크린샷 → 초안 → 고화질 순서.
- 수정은 요청한 부분만, 한 단계씩. 한국어로 답한다.
- 파일 올리기(GitHub)는 요청할 때만.

## 아직 못 해 본 것 (정직하게)
- `script_plan.py`·`shorts_split.py`·`render_dual.py`·`mini_make_show.py` 는 데모 대본(쇼츠 3편)으로 시험했다 (native·crop 두 모드 모두 mp4 생성·길이·프레임 확인).
- **실제 인형·배경 에셋으로 세로 쇼츠를 뽑아 본 적은 아직 없다.** 예제 코드에는 `--range/--aspect` 를 붙였지만(문법 검사 + 공통 도구 시험), 에셋이 없는 PC 라 실행은 못 해 봤다. 처음엔 쇼츠 1편만 `test --aspect 9:16` 미리보기부터 보고 구도(인물이 창 밖으로 잘리지 않는지, 포즈 크기)를 확인한다.
- 세로 쇼츠는 가로 무대의 405x720 창을 키운 것이라 가로본보다 약간 부드럽다. 카드(오프닝·엔딩 그림)와 두 인물이 멀리 떨어진 장면은 창에 다 안 들어올 수 있다 — 그 구간은 `focus` 에서 줌/위치를 손으로 정한다.
- `traviata` 는 음성이 영상 0초부터 시작하고 `timeline.json` 을 쓴다(`timing.json` 아님). `shorts_split.py --off 0` 으로 시각 계산은 맞출 수 있지만, 쇼츠 계획에 쓸 대사 구간표(timing.json 모양)는 `timeline.json` 에서 따로 만들어야 한다.
- 초당 5음절은 어림이다. 실제 음성을 한 번 만든 뒤 `timing.json` 으로 보정해 다음 대본부터 `--sps` 를 맞춘다.
