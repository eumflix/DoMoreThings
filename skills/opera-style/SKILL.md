---
name: opera-style
description: 음플릭스 [10분오페라] 그림체(이현도 선생님 관절 종이인형 스타일)로 캐릭터·소품·배경을 만들고, 투명 PNG 로 잘라 인형극 mp4(음성·자막·무대 커튼 포함)까지 이 스킬 하나로 만든다. 구글 Flow 생성에 '키 이미지'(원본 인형 얼굴·전신·체형별)를 항상 붙이고, 원본 PPT 에서 잰 비율·그림자 규칙, 누끼(흰 조각) 정리, 겹치는 레이어 규칙, 제미나이 TTS 음성, 영상 코드 틀이 모두 들어 있다. '오페라 그림체', '내 그림체로', '10분오페라 캐릭터', '음플릭스 스타일' 요청에 쓴다. 그림체 말 없이 '인형극 만들어줘'라고만 하면 이 스킬이 아니라 puppet-style 을 쓴다.
---

# 10분오페라 인형극 만들기 (오페라 스타일 하나로)

스킬 폴더: `C:\Users\USER\.claude\skills\opera-style\` (아래 경로는 모두 이 폴더 기준)

```
SKILL.md              이 문서 (작업 순서 + 꼭 지킬 규칙)
keys/                 키 이미지: face.png(노년 남성 얼굴), body.png, types/(체형 8종 + _lineup.png),
                      female/(여성 얼굴 예시 f1~f8), male/(젊은 남자 얼굴·표정 예시 m1~m7)
fonts/                자막 글꼴 나눔바른펜(OFL)
scripts/              extract.py(시트에서 자르기) chroma_cut.py(단색 배경 누끼) defringe.py(테두리·틈 정리)
                      stage_curtain.py + curtain.webp(무대 커튼)
examples/             실제로 만든 영상 코드: rigoletto_*(독백), last_leaf_*(대화) — 복사해서 숫자만 바꿔 쓴다
reference/            body_types.md(PPT 분석·체형표·체형 문구) show_pipeline.md(음성→영상 순서)
                      long_play.md(15분 긴 극 교훈: 정렬·자막·연출·카메라·대사 줄이기) lessons_log.md(시험·교훈 원문) SKILL_before_reorg.md(정리 전 원본)
```
모든 이미지·영상·음성은 Studio MCP(`mcp__studio__*`)로 만든다. SVG·코드로 인물을 그리지 않는다.
말은 항상 **"키 이미지"** 라고 한다 ('열쇠 그림' 아님). 결과 보고는 한국어, 크레딧은 사후 보고(지금까지 전부 0).

## 작업 순서 한눈에
1. **인물 정하기** — 체형 고르기 → `reference/body_types.md` (여성·마른·보통·근육질·거구·노인·곱추·어린이)
2. **캐릭터 생성** — 키 이미지 붙여 한 명씩 → "프롬프트 틀", "참조 이미지 규칙"
3. **결과 점검** — 눈·비율·섞임, 포즈 간 일관성 비교(이질감 시 재생성) → "결과 점검" 7번
3-1. **장면별 감정선 표 작성** — 포즈를 만들기 전에 → "3-1"
4. **포즈 시트 생성** — 6~14개를 한 장에, 단색 배경 → "시트 만들기"
5. **소품·침대 같은 겹치는 물체** — 레이어로 나눠서, 같은 각도 → "겹치는 물체"
6. **자르기** — `extract.py`(흰 배경) 또는 `chroma_cut.py`(연두·자홍 배경) → "자르기와 누끼 정리"
7. **누끼 정리** — `defringe.py` 옵션 고르기, 진한 배경 위에서 확대 검수
8. **음성** — 제미나이 TTS → 다듬기 → `reference/show_pipeline.md` 1~2
9. **영상** — `examples/` 복사 → test 프레임 확대 확인 → **스크린샷 약 10장 → 초안(저화질) 렌더 → 고화질 렌더** 순서로 진행(아래 8-1) → `SendUserFile`

## 1. 키 이미지와 참조 규칙
글 설명만으로는 Flow 가 눈을 자기 기본 귀염체(작은 점눈)로 바꾼다 (숫자로 '눈 크게'를 적어도 실패). 그래서 **모든 생성에 키 이미지를 붙인다.** 사용자가 참조를 따로 줄 필요 없다.
- `keys/face.png` 원본 인형 얼굴(눈·눈썹·코·입의 기준), `keys/body.png` 전신(머리 크기·팔다리·신발·흰 테두리), `keys/types/<체형>.png` 체형별 전신 8종(`_lineup.png` 는 크기 비교표).
- 출처: 퍼펫메이커 인형 공방 캡처(`eumflix/puppetmaker`)와 원본 PPT 인형.
- Flow 참조는 **최대 3장.**
  - 새 캐릭터(제로베이스): `[face.png, body.png, types/<체형>.png]` + 의상·머리는 글로. **여성은 face.png 대신 `keys/female/f8.png`(+f2.png)를 얼굴 기준으로** (아래 '여성 캐릭터' 항목).
  - 이미 확정된 캐릭터의 다른 포즈: `[얼굴 기준(여성 f8.png / 젊은 남자 m2.png / 노인 face.png), types/<체형>.png, 그 캐릭터의 확정 그림]`.
  - **예전 그림체로 만든 시트를 참조로 걸면 그 얼굴이 키 이미지보다 강하게 따라온다.** 그림체를 바꿀 때는 예전 시트를 빼고 제로베이스로.
  - 몸 각도는 두고 얼굴·모델링만 바로잡을 때: `[얼굴 기준(여성 f8.png / 젊은 남자 m2.png / 노인 face.png)(1번째), 각도를 가진 시트(2번째), types/<체형>.png]` + `Redraw ... keep the pose/angle/hair/clothes exactly, change ONLY the face and modeling to match the FIRST reference`.
- 체형 이미지의 옷·색이 따라오지 않게 `copy ONLY the body proportions from the third reference, not its clothing or colors`.

## 2. 프롬프트 틀 (영어. NEW CHARACTER 만 바꿈)
```
Draw a NEW character in exactly the same art style as the reference images (a jointed paper cut-out puppet). Copy from the references: the face construction (large almond eyes with wide whites and big round brown irises looking slightly sideways, eyebrows chosen PER CHARACTER from its personality and age (see the eyebrow rule below; there is no default), tiny line nose, tiny coral mouth placed low), the head size, the smooth flat vector colors with soft subtle shading, the thin tube-shaped arms and legs, mitten hands, black rounded blob shoes, the white outline accents on clothing edges. Do NOT copy the reference clothing, hat or hair color. PROPORTIONS (영상용 확정값은 아래 '확정 비율' 절 — 5.3 + 큰 머리는 머리가 키의 1/4 이 돼 아기처럼 나왔다): total height 5.5 head-heights, head about 18 percent of the total height, legs about 36 percent, a short visible neck, arms held out to both sides slightly downward and symmetric like the reference body, legs straight and slightly apart. NEW CHARACTER: <인물·머리·옷·소품을 구체적으로>. Front view, facing the viewer. <BACKGROUND 문구> no shadows, no ground, no text, one figure centered.
```
- 옷·모자·머리색을 반드시 적는다. 안 적으면 키 이미지의 갈색 재킷·베레모가 따라 나온다.
- **종이 겹침 문구(항상):** `LAYERED PAPER LOOK: the puppet is made of stacked paper pieces, and every piece that lies IN FRONT of another piece casts a soft grey drop shadow onto the piece behind it (about 40% black, slightly blurred, shifted a little downward)`. 배경 그림자는 `no cast shadow on the background`.
- **눈 문구(강하게):** `THE EYES MUST BE COPIED EXACTLY FROM THE FIRST REFERENCE IMAGE: HORIZONTAL almond-shaped eyes clearly WIDER THAN TALL, very wide white area, each eye about one third of the face width, close together and placed low; big very dark brown irises pushed toward the outer side so the character glances sideways, the iris touching the upper eyelid, small white highlight dot; NO eye bags`. 안경은 `small thin round glasses resting low on the nose that do NOT hide the eyes`.
- 얼굴 단순화 문구(그림이 사실적으로 변했을 때): `simple round face in one flat skin tone, NO blush, NO nose shading, only a tiny line for the nose, tiny coral mouth low (a thin smile line), eyebrows per the face rules below, no eyelashes, no under-eye shading`. **'flat vector' 만 쓰면 검은 윤곽선이 생기니** `KEEP the layered cut-paper look with soft paper shadows and NO dark outlines anywhere` 를 꼭 같이.
- **여성 캐릭터의 얼굴은 `keys/female/` 예시를 기준으로 한다 (2026-12-21 사용자 정정, 이전 규칙을 대체).** `face.png` 는 굵은 눈썹의 남성형 얼굴이라 여성에게 걸면 남성적으로 나온다(비올레타가 그랬다). 시도한 것: 여성시안(`types/woman.png`)을 얼굴 기준으로 → 만화풍 속눈썹·입술이 생김, `face.png`+눈썹만 곡선으로 → 속눈썹 생김, **`keys/female/f8.png`(예시 얼굴)를 얼굴 기준으로 → 예시와 가장 같게 나옴(채택).**
  - **대안(사용자도 "예쁘다"고 함):** `[face.png, types/woman.png, body.png]` + `THIN SOFTLY CURVED arched eyebrows with rounded ends, delicate youthful face` 로 만들면 속눈썹·작은 입술이 있는 더 화려한 얼굴이 나온다(비올레타 B). 예시보다 만화풍이므로 **주연 여성 한 명에게만** 쓰고 나머지 인물과 얼굴 결이 갈리지 않게 주의한다. 기본은 아래 예시 얼굴.
  - 여성 얼굴 특징(사용자 예시 8장 `keys/female/f1~f8.png`): 눈썹은 (예시 인물의 경우) 아주 얇고 짧은 검은 호(끝이 둥근 곡선), 눈은 크고 흰자 넓고 갈색 홍채가 옆을 봄(속눈썹 없음), 코는 작은 곡선, 입은 **작은 미소 곡선**(입술 덩어리·볼터치 없음), 피부는 한 톤 살구색, 옆머리 구불(링렛)·앞머리. 화난 표정에서만 눈썹이 꺾인다.
  - 참조는 `[keys/female/f8.png, keys/female/f2.png]`(+ 필요하면 types/woman.png) + 프롬프트 `Copy the face from the references precisely: <EYEBROWS per this character's personality, e.g. thin gentle arcs / medium straight / thick slanted>, big round-oval eyes with wide whites and big brown irises glancing sideways, NO eyelashes, tiny curved coral line nose, tiny coral smile curve mouth, NO blush, NO lip color blocks`. 의상·머리는 글로.
  - 만든 뒤 **예시 얼굴·같은 극 남자 인물과 얼굴만 잘라 나란히** 비교(눈썹 굵기·속눈썹·입술). 같은 인물의 다른 옷 시트는 `[f8.png, 확정된 그 인물 그림]` + `ONE CHANGE: <옷>`.
  - **눈썹은 인물마다 다르게 — 모두를 얇은 곡선으로 만들지 않는다 (사용자 지적 2026-12-21, '너무 강박적').** 예시(f1~f8, m1~m7)의 얇은 호는 *그 예시 인물들* 의 눈썹이지 모든 인물의 기본값이 아니다. 인물 설정표에 인물마다 눈썹을 적고 프롬프트에 그대로 쓴다: 굵기(얇음/보통/굵음), 모양(호·일자·비스듬·처짐), 색. 예: 부드럽고 젊은 인물=가는 호, 씩씩·억척·호탕=보통~굵은 일자/살짝 비스듬, 엄격한 노인=굵고 짙고 비스듬, 근심 많은 인물=끝이 처진 눈썹. 같은 극의 인물끼리 눈썹이 **서로 달라 보이는지**도 검수한다. 정한 이유는 보고에 한 줄. 눈 크기·작은 입·속눈썹 없음·볼터치 없음만 공통으로 유지한다.
  - 남성: 늙은 인물은 `face.png`. **젊은 남자는 `keys/male/m1~m7.png`(사용자 예시: 금발 청년)를 얼굴 기준으로** — 눈썹은 가는 짧은 선(화날 때만 앞머리 아래로 비스듬히 꺾임), 눈 크고 흰자 넓음, 작은 곡선 코, 작은 선 입, 볼터치 없음. m3·m5·m6·m7 은 표정 어휘(웃음·눈물 감은 눈·불꽃 눈 분노·놀람)의 예시라 포즈 시트 표정 문구를 쓸 때 참고한다.
- 체형 문구·얼굴 비율 수치·체형표는 `reference/body_types.md`.
- **늙은 인물은 주름·옆머리(흰·회색)를 넣는 게 맞다.** 'no wrinkle' 을 쓰지 않는다 (사용자 정정).
- 대머리 인물은 정수리가 보이지 않게 모자(예: 베레모)를 씌운다: `fully covers the top of his head, so NO bald scalp is visible; tufts of white hair stick out below`. 모자만 바꿀 때는 확정된 시트를 참조로 걸고 `same six poses ... ONE CHANGE:` 로.

## 2-1. 펠트 스타일 (옵션 — 사용자가 "펠트"를 말했을 때만)
기본 그림체가 아니다. 사용자가 펠트·양모 인형·펠트 배지 느낌을 원하면 키 이미지(얼굴·체형)는 그대로 쓰고 **프롬프트에 납작 펠트 컷아웃 STYLE 줄과 질감 참조 `keys/felt/felt_ref.png` 만 더한다.** 3D 플러시는 거절된 방향. 프롬프트 틀·점검·누끼·아바타 주의·시험 기록은 `reference/felt_style.md`, 완성 코드 예는 `examples/barber_felt_make_show.py`.

## 3. 결과 점검 (Flow 결과마다)
1. 눈이 가로로 넓고 흰자가 넓은가, 옆을 보는가 → **키 이미지 얼굴과 나란히 붙여 확대해서** 비교. 작은 점눈·둥근 눈이면 실패.
2. 키 ≈ 머리 5개 남짓, 머리가 크고 팔다리가 가는가? 3. 신발 검은 덩어리·옷 흰 선·볼터치 없음.
4. 키 이미지의 옷·모자가 섞여 들어오지 않았나? 5. 목이 없으면 `a short visible neck`.
6. Flow 자동 재검토: 찐빠가 있으면 프롬프트 원인만 고쳐 다시(승인 없이 최대 2번, 넘기려면 이유·크레딧을 말하고 승인).
7. **포즈 간 일관성 검수 (필수, 2026-12-21 사용자 요청).** Flow 가 만든 시트를 그냥 믿고 쓰지 않는다. 한 캐릭터의 시트를 자른 뒤(또는 자르기 전 시트 전체를), **Claude 가 직접 모든 포즈를 한 장에 나란히 놓고(`_preview.jpg`, 필요하면 2배 확대·번호 표시) 비교한다.** 같은 캐릭터 안에서 아래가 포즈마다 다르면 이질감이다.
   - 얼굴: 눈 크기·모양·홍채 위치, 눈썹 굵기, 코·입 크기와 위치, 피부색, 볼터치·윤곽선 유무
   - 머리·옷: 머리 모양·색, 장식, 옷 색·무늬·길이, 소품 유무
   - 몸: 머리 크기 대비 키(포즈 간 ±10% 이내), 팔다리 굵기, 신발, 그림 질감(종이 그림자·윤곽선·사실적 음영)
   - 포즈별 머리 폭·키를 실제로 재서 표로 적고(스프라이트 bbox), 중앙값에서 크게 벗어난 포즈를 찾는다.
   - **다른 캐릭터와도 비교한다:** 같은 장면에 나올 캐릭터끼리 그림체(눈·질감)가 같은지, 키 이미지 얼굴과도 나란히 본다.
   - 이질감이 있는 포즈는 **그 포즈만** 다시 생성한다: 참조 `[얼굴 기준(여성 f8.png / 젊은 남자 m2.png / 노인 face.png), 같은 캐릭터의 가장 잘 나온 포즈(또는 시트), types/<체형>.png]` + `Redraw ONLY this pose; keep face, hair, clothes, proportions and rendering EXACTLY as the second reference`. 그래도 안 맞으면 시트 전체를 다시. 재생성 후 같은 검수를 반복한다(승인 없이 최대 2번, Studio 규칙).
   - **한 포즈가 2번 넘게 계속 문제면 포즈 묘사 자체가 Flow 와 안 맞는 것일 수 있다.** 바로 포기하지 말고, 같은 감정·역할을 하는 **대체 포즈**(예: 손으로 가리키기 → 손바닥 내밀기, 두 팔 번쩍 → 한 팔 번쩍, 기침 → 입에 손 대기)로 묘사를 바꿔 **최대 2번 더** 생성해 같은 검수를 한다. 대체 포즈가 통과하면 포즈 표에 "원래 N번 → 대체 포즈"로 적고 장면 연출에 맞춰 쓴다. 그래도 안 되면 그때 이유(어떤 부분이 계속 안 맞는지)와 크레딧을 말하고 승인을 요청한다.
   - 검수 결과(통과/재생성한 포즈 번호와 이유)를 사용자에게 한두 줄로 보고한다. 확신이 서지 않는 포즈는 눈감아 쓰지 않는다.
- **수정은 한 단계씩.** 사용자가 "수정이 자꾸 극단적"이라고 했다. 요청한 부분만 고친다.

## 3-1. 장면별 감정선 표 (포즈 시트 만들기 전에 반드시, 2026-12-21 사용자 요청)
포즈를 만들기 전에 **장면(블록)별로 인물의 주요 감정선을 요약해 표로 명시**한다. 이 표가 ① Flow 에 어떤 포즈를 만들지 정하는 기준이고 ② Claude 가 장면에 포즈를 배치할 때의 기준이다. (감정과 안 맞는 포즈 때문에 지적이 가장 많았다: 슬픈 거짓말에 미소, 병든 인물 곁에서 웃는 표정 등.)
- 형식 (파일 `emotions.md` 또는 `story.py` 주석, 사용자에게도 보여 준다):

  | 장면(블록) | 인물 | 시작 감정 → 끝 감정 | 주요 감정선(한 줄) | 필요한 포즈·표정 | 피할 것 |
  |---|---|---|---|---|---|
  | D10 | 비올레타 | 사랑 → 슬픔 | 알프레도를 위해 슬픈 거짓말로 이별을 말함 | 걱정·고개 숙임·손 모음 | 활짝 웃는 포즈 |
  | D10 | 알프레도 | 당황 → 분노 | 배신당했다고 오해해 화남 | 화남(가리킴·주먹) | 미소 |

- **Flow 에 시트를 요청할 때:** 그 인물에게 필요한 감정 포즈를 표에서 뽑아 시트 목록에 넣는다(예: 기쁨 2, 걱정 1, 슬픔 1, 분노 1, 놀람 1, 아픔 1). 프롬프트에 포즈마다 `expression: sorrowful, brows slanted up in the middle, eyes lowered` 처럼 **표정과 몸짓을 구체적으로** 쓴다. 표에 있는 감정인데 시트에 없으면 시트를 추가로 만든다(기본 미소 포즈로 때우지 않는다).
- **배치할 때(Claude):** 각 대사의 포즈는 표의 그 구간 감정선에서 고른다. 말하지 않는 인물(듣는 쪽)의 포즈도 표를 따른다(블록·인물별 기본 포즈 `BLOCK_DEF`). 감정이 바뀌는 지점(대사 번호)에 포즈 전환을 적는다.
- 완성 후 점검: 포즈 표(번호→감정)와 감정선 표를 대조해 어긋난 구간이 없는지 훑고, 피드백이 오면 표부터 고친 뒤 코드에 반영한다.

## 4. 시트 만들기 (한 시트에 6~14개)
- **해상도 주의:** 16:9 한 장에 6포즈를 넣으면 인물 키가 약 390px 로 영상에서 흐려진다. 화질이 중요하면 한 시트 3포즈(가로 3×1) 이하로, 또는 시트를 나눈다 (`reference/long_play.md` 12).
- 문구: `[스타일] + character pose sheet for a paper cut-out puppet show + 포즈 목록(번호)`, `arranged in a 3 by 2 grid with wide empty gaps so nothing touches or overlaps`, `no numbers, no text`.
- 캐릭터 포즈는 전부 같은 방향·같은 크기. 반대 방향은 코드에서 `flip`. 장면에 실제로 쓸 포즈만(서기, 가리키기, 손 내밀기, 고개 숙임, 두 팔 번쩍, 앉기…).
- 몸이 가려질 포즈(침대 속)는 상반신만, 같은 높이에서 수평으로 자른 것을 따로 요청.
- 배경은 **단색 연두/자홍(권장)** 또는 순백. 아래 5·6번.
- **단색 배경 + 크로마키(2026-12-18 시험):** 문구 `BACKGROUND: a perfectly uniform solid pure neon green color (#00FF00) filling the entire image edge to edge, including the space between the legs, no gradient, no vignette, no floor, no cast shadow on the background`. 다리 사이·팔 사이 빈 공간이 같은 색이라 흰 조각이 구조적으로 안 생긴다. 시험 결과 연두·자홍 모두 완전 단색으로 나왔고, 가장자리 번짐은 **연두가 더 얇고(화면에서 1px 미만) 자홍은 회색 띠가 더 보여** 인물·가구는 연두를 권한다. 초록 물체(담쟁이·잎·초록 옷)는 연두와 같이 지워지니 자홍(번짐 제거 값 미조정, 미시험). **아직 실제 영상에는 써 보지 않았다.**

## 5. 겹치는 물체 (침대+인물+이불 등)
- 한 장 그림으로 한꺼번에 만들지 않고 **뒤→앞 레이어로 나눈다.** 빼야 할 것을 프롬프트에 명시(`NO bed, NO blanket... clean straight horizontal cut at the waist`).
- **같은 카메라 각도:** 모든 레이어를 `strict flat 2D eye-level side/front elevation, no perspective, no top-down view, the top surface of the mattress/table is NOT visible` 로. 따로따로 만들면 Flow 가 매번 다른 각도(3/4 원근 vs 정면)로 그려 이질감이 난다.
- **겹치는 소품은 한 번의 생성에 나란히**: `Two SEPARATE objects side by side ... both from EXACTLY THE SAME CAMERA ANGLE: LEFT bed (no blanket), RIGHT the matching quilt ALONE`. 각도가 틀린 예전 소품 그림은 참조로 걸지 않는다(각도가 따라온다).
- **그 안에 들어가는 인물은 '완성 장면 먼저':** ① 인물이 침대에 들어간 완성 장면 한 장 → ② 그 장면 하나만 참조로 걸고 침대(인물·이불 없이) / 이불만 / 인물 상반신 시트를 같은 시점·크기로 나눠 그린다.
- 침대 속 인물은 **베개에 기대 반쯤 앉은 자세**로 확정(사용자 확인). 반듯이 눕히면 과하다. 상세: `reference/lessons_log.md`.
- 코드 순서: 침대 → 인물(허리 아래는 이불 속) → 이불. 인물 잘린 선은 이불 꼭대기보다 약 18~45px 아래로 숨긴다.

## 6. 자르기와 누끼 정리
**자르기**
- 흰 배경: `python scripts/extract.py <시트> <출력폴더> <최소면적> [noholes]` → `01.png…` + `_preview.jpg`(연두 위). 최소면적: 캐릭터 시트 20000, 소품 2500~3000, 하트·별 1500. 흰 물체(구름·창문·흰 옷)는 `noholes`. 번호↔의미 표를 만든다.
- 단색 배경: `python scripts/chroma_cut.py <그림> <출력폴더> green|magenta [최소면적]` (안쪽 1px 깎기+번짐 제거 포함, 진한 배경 미리보기).
- 오브젝트가 서로 닿으면 하나로 붙어 잘린다 → 간격을 더 넓게 해서 재생성.

**테두리·흰 틈 정리 — `scripts/defringe.py`** (코드: `from defringe import defringe`; `defringe(im, erode, white, gaps, gap_top, white_from, clear_below, rim, rim_from, rim_top)`)

| 대상 | 설정 |
|---|---|
| 일반 인물 | `erode=3, white=True, gaps=True` (위 42%는 건드리지 않음, 흰 깃이 더 아래면 `gap_top`↑) |
| 흰 옷 인물(잠옷) | `erode=3, white="smart"` (머리카락·피부 쪽 흰 띠만 지우고 흰 옷은 남김) |
| 일반 소품 | `erode=2, gaps="prop"` (+ 어두운 물체는 `white=True`) |
| 다리 달린 가구(협탁·의자·이젤) | `gaps="prop", clear_below=0.5/0.58/0.62` — 다리 사이 흰·회색 조각 전부 지움 |
| 침대·이불(흰 베개·매트리스) | `white=False, rim=24, rim_from=0.45, rim_top=9`(침대) / `rim=16`(이불). rim 은 **원본 픽셀 기준** — 화면 배율을 곱해 생각 |
| 잎·열매 | `erode=2, white=True` (종이 그림자 띠까지 지움) |
- 흰 물체에 `gaps="prop"` 을 쓰면 흰 베개·매트리스가 통째로 지워진다. 쓰지 않는다.
- **검수는 반드시 진한 배경(자홍·진한 보라) 위에 올려 2배 이상 확대해서.** 흰 배경에서는 안 보인다. 팔 사이·다리 사이·손잡이 안쪽·침대 틀 아래 그림자 띠·잎 둘레를 본다.

## 7. 크기·비율·무대
- **같은 장면 인물은 머리 폭(머리카락·모자 포함)을 재서 맞춘다.** 시트마다 배율이 다르므로 눈대중·같은 배율 금지. 어른끼리 ≈0.9~1.0, 어린이 0.75~0.85. 가구는 인물에서 환산(침대 폭 ≈ 존시 머리 폭의 3.9배, 눈대중으로 580px 잡았다가 비율이 깨졌음).
- 원본 비율: 키 = 머리 5.3개, 눈 높이 58%, 입 84%(`reference/body_types.md`에 PPT 수치).
- **확정 비율 (2026-12-21 사용자 승인, 라 트라비아타):** **머리 크기는 모두 동일(머리카락 포함 ≈ 남자 키의 18%)**, 달라지는 건 **키 높이뿐**: 남자 ≈ 머리 5.5개, **여자(드레스 길이 포함) ≈ 남자보다 약 8% 작게(머리 약 5개)**. 다리 ≈ 키의 36%. 수치는 참조 이미지(`keys/types/_lineup.png`)와 **측정해서 맞춘 뒤** 생성하고, 결과도 7명 키 정렬 비교표로 확인한다. 자세한 문구·교훈: `reference/body_types.md` 맨 아래 '확정 비율'.
- 그림자: 인형 뒤 그룹 그림자(검정 40%, 아래로 키의 ~0.7%, 흐림 ~0.8%), 앞 파츠·앞 레이어는 같은 값으로 뒤 파츠에 그림자.
- **무대 커튼:** `from stage_curtain import Curtain; Curtain(W, H).draw(c, open_frac, t)`. 위는 금색 술 달린 **물결 휘장만**(뒤 네모 주름 커튼 없음) 화면 위에 약 26px, 양옆은 다 열렸을 때 약 24px 만 보이게.

## 8. 음성·영상 (자세한 순서: `reference/show_pipeline.md`)
- 음성: 타입캐스트 연결 시 먼저 "타입캐스트로 할까요?" 묻고, 아니면 제미나이 TTS(`gemini_tts_create` 독백 / `gemini_dialogue_create` 대화). 구어체 대본. 다듬기(무음 줄이기·atempo)와 `timing.json` 은 `examples/*_prep_voice.py`.
- 영상: `examples/last_leaf_make_show.py`(대화) 또는 `rigoletto_make_show.py`(독백)를 새 폴더로 복사 → 에셋 번호·포즈 표·대사·배치 숫자만 교체 → `python make_show.py test` → 확대 확인 → `render` 백그라운드 → `SendUserFile`.
- 처음부터 끝까지 재생해 본 게 아니면 "미리보기 프레임으로 확인했다"고 말한다.

### 8-000. BGM (아리아 + 분위기 음악)
오페라는 장면별로 음악이 다르다: 유명 아리아가 있으면 **저작권 없는 연주**를 깔고(못 찾거나 음질·권리가 나쁘면 곡명만 명시하고 사용자에게 파일 요청), 그 밖의 긴장·슬픔 등은 `music_create` 로 만들어 깐다. 큐끼리는 겹쳐서 페이드로 이어지고 음성이 나오면 자동으로 낮아진다. 순서·규칙은 `reference/bgm.md`, 도구는 `scripts/bgm_build.py plan|check|mix`. 1960년 이전 녹음 아리아는 잡음 정리(`restore: strong`)가 자동으로 걸린다.

### 8-00. 스크린샷 자체 점검 (보내기 전 필수)
스크린샷을 사용자에게 보내기 전에 `reference/preview_checklist.md` 의 항목을 **프레임을 열어 보며** 스스로 점검한다(자막 아바타 누락 같은 빠뜨림 방지). `python scripts/preview_audit.py sheet|init|verify <preview폴더>` — `verify` 가 통과해야 보낸다. ❌ 는 고쳐서 다시 찍고(승인 없이 최대 2번), 보고에 '자체 점검 N항목, 고친 것 M' 한 줄을 붙인다. 사용자가 새로 지적한 것은 체크리스트 '과거 지적' 표에 추가한다.

### 8-0. 세로 쇼츠·구간 렌더 (script-shorts 스킬이 부름)
`scripts/shorts_kit.py` 가 예제 영상 코드(`last_leaf`·`rigoletto`·`traviata`)에 붙어 있다. `python make_show.py render [draft] --range T0 T1 --aspect 9:16 --out FILE [--part 1/8] [--title 문구] [--end-card 문구]` 로 **세로 쇼츠 한 편**을 뽑고, `test --aspect 9:16 [시각…]` 으로 세로 미리보기(`preview/grid_v.jpg`)를 본다. 가로 무대를 9:16 가상 카메라로 비추며 말하는 인물을 따라가고, 자막은 세로용으로 따로 크게 올린다. 새 영상 코드는 `frame(t, subs=True)` + `focus(t)` + `sub_for(t)` 를 같은 식으로 만들어 쓴다. 대본·쇼츠 분할·투트랙 진행은 `script-shorts` 스킬.
- **화자 전환 버벅임 방지 (2026-12 사용자 지적, 투란도트 마무리편):** ① 카메라는 `kit.smooth` 가 아니라 `kit.ease_focus(t, [(말 시작 영상 시각, cx), …])` 로 — 말하기 1초 전부터 1.3초에 걸쳐 S자로 옮긴다(계단식 목표를 `smooth` 로 따르면 순간 1800px/s 로 튀었고, `ease_focus` 는 280px/s). ② 포즈·좌우 방향이 바뀔 때 한 프레임에 끊지 말고 **0.2초 동안 새 모습을 앞 모습 위로 겹쳐 올린다**(앞 모습 alpha 1 → 그 위에 새 모습 alpha 0→1, 방향 전환도 같은 상태표 `(포즈, flip)` 로). ③ 인물이 화면에 들어올 땐 화면 밖(x+500 이상)에서 걸어 들어오게 한다(가장자리에서 갑자기 나타나지 않게). ④ 점검: 렌더한 mp4 의 프레임 간 평균 차이(`cv2.absdiff`)가 장면 전환·커튼 말고는 중앙값의 약 20배를 넘지 않는지 본다.
- 세로 자막 띠가 인물 몸통을 가리면 쇼 코드에서 `kit.SUB_Y = 0.74` 로 내린다(기본 0.66).

### 8-1. 진행 순서: 스크린샷 → 초안 → 고화질 (반드시 이 순서)
1. **스크린샷 약 10장 먼저.** `python make_show.py test <시각들>` 로 전체 흐름을 덮는 프레임 **10장 내외**(도입·핵심 장면·감정 전환·결말 포함, 한 구간에 몰리지 않게)를 뽑아 격자 1~2장 또는 개별 이미지로 `SendUserFile` 한다. 배치·비율·가림·포즈·자막을 직접 열어 확인한 뒤 보고한다. 피드백은 한 번에 한 단계씩 반영하고 스크린샷을 다시 보여 준다. **승인 전에는 렌더링을 시작하지 않는다.**
2. **초안 렌더링(저화질).** 승인 후 `python make_show.py render draft` (640×360, 영상 190kbps, 음성 모노 40k, 약 25MB). 보내고 피드백(타이밍·자막·포즈)을 받아 필요하면 초안을 다시 만든다. 긴 극은 `Pool(14)` 병렬로 약 30분 → 백그라운드.
3. **고화질 렌더링.** 사용자가 고화질을 요청한 뒤에만 `python make_show.py render` (1280×720). 폰용 압축 사본은 요청 시. 
- 초안 단계에서 고화질을 먼저 만들지 않는다(시간·용량 낭비).
- **음성 인물 고정:** **대사는 장면별이 아니라 인물별로 먼저 만들고(인물 한 명의 전 대사를 한 번에) 장면별로 다시 배치한다** — 목소리 일관성·한도 문제 모두에 유리. 장면별로 만들 때는 인물별 voice·성격 문구를 모든 블록에 똑같이 쓰고, 블록당 화자 2~3명, 짧은 단독 대사는 붙여 쓴다. 자세한 규칙은 `reference/show_pipeline.md` 1번.
- **긴 극(여러 인물·장면)을 만들 때 (2026-12-19 라 트라비아타, 사용자 지적):**
  - 화면이 대사만 쭉 이어지면 지루하다 → **엑스트라(손님·왈츠 커플·구경꾼)를 시트로 만들어 배경에 깔고**(소품과 같은 크기 기준, 뒤쪽 줄은 작게·살짝 어둡게), 색종이·음표 같은 분위기 효과와 군중을 훑는 카메라 이동을 넣는다. 둘만 이야기하는 장면에서는 엑스트라를 빼서 분위기를 가라앉힌다.
  - **시선:** 말하는 사람은 **대본에서 직전에 말한 상대**를 향하고 듣는 사람은 말하는 사람을 향한다. '가장 가까운 사람'으로 정하지 않는다(알프레도가 옆의 가스통을 보고 말하는 문제가 났다). 정면 포즈도 눈동자가 한쪽을 보고 있으니 **포즈마다 눈동자 방향을 재서**(흰자 중심 대비 홍채 위치, `glance.py`) 상대 쪽으로 좌우 반전한다.
  - **귓속말·소곤소곤은 대상 옆으로 걸어가서** 한다(대상이 아닌 사람에게 하는 것처럼 보이지 않게).
  - **감정 포즈:** 웃는 포즈는 진지한 대사에 쓰지 않는다. 포즈마다 감정(웃음·걱정·분노·슬픔)을 표로 적어 두고 대사 감정에 맞춘다.
  - **아픈 인물은 '아픈 모델'을 따로 만든다**(창백한 피부, 헝클어진 머리, 잠옷+숄, 구부정·기침·늘어진 머리·약하게 뻗은 손·뒤로 기댐·누운 자세 시트). 건강한 인물을 회전시켜 쓰러뜨리지 않는다. 쓰러질 때는 **다른 인물 앞에 그려지게(그리기 순서)** 하고 쓰러질 방향에 공간을 둔다.
  - **표정은 대사 감정이 기준:** 슬픈 거짓말·이별·병·죽음 장면에 기본 미소 포즈 금지, 쓰러져 누운 상태도 아픈 포즈. 아픈 주인공 곁의 인물은 주인공 안색과 상관없이 계속 슬픈 포즈. 포즈 표(번호→감정)를 미리 보고 적어 둔다.
  - **소품·연출 지속시간:** 던진 돈뭉치·카드 같은 소품은 몇 초 뒤 페이드아웃, 퇴장한 인물은 무대에서 뺀다. 연출 변주는 한두 곳(화면 흔들림, 스포트라이트 등)만.
  - **닫힌 커튼 앞 설명 카드는 AI 그림 대신** 극 중 장면 캡처·인물 얼굴 크롭·핵심 낱말 큰 글자로 코드로 만든다(사용자가 AI 그림은 싫다고 했다).
  - **나레이터가 대사를 흉내 내는 구간**은 해당 인물 Gemini 음성으로 덮어쓴다.
  - 새로 만든 인물 모델의 비율이 기존과 다르면 이질감 → 머리 폭 비교, 크면 롤백. 병이 낫는 장면은 옷(숄)을 이어서.
  - **자막:** 나눔바른펜 글꼴, 대사 자막 왼쪽에 인물 얼굴 아바타(원형), 처음부터 자막 싱크를 RMS 말구간과 대조해 점검한다 → 
reference/long_play.md 10~11.
  - 15분짜리 전 과정(나레이션 정렬·음성 조립·병렬 렌더·피드백 대응)은 `reference/long_play.md`, 코드는 `examples/traviata_*.py`.
- **카메라 기본은 넓게(와이드, 인물 키 화면의 45~65%, 거의 고정, 클로즈업은 강조할 때만)** — 참고 영상이 그랬고 좁으면 답답하다는 지적이 있었다. 수치는 `reference/long_play.md` 13.
- **닫힌 커튼 오프닝에는 화면 흔들림·깜빡임을 넣지 않는다**(사용자: 정신사납다). 카드는 기울기·상하 흔들림 없이 고정.
- **지루하면 대사를 줄인다:** 되묻기·메아리 대사, 앞 줄과 같은 말, 상황 설명뿐인 줄부터 삭제하고 긴 줄은 남길 부분의 소리만 잘라 쓴다(새 녹음 없이). `reference/long_play.md` 14.
- **초안 렌더링은 저화질(640×360, 영상 190kbps·음성 모노 40k, 약 25MB)로 만들어 보낸다** (사용자가 허용). `python make_show.py render draft`. 최종본만 고화질. 긴 극은 `Pool(14)` 병렬로 약 30분 걸리니 백그라운드로.

## 사용자 선호 (지금까지 확인된 것)
- **입술 (여자·남자 모두 적용):** 입술 모양(색·윤곽)은 **'캐릭터의 특성을 나타내는 경우'에만** 살린다(예: 화려한 사교계 여주인공, 요염·화려한 인물, 입술이 특징인 인물). 그렇지 않으면 **입은 그냥 가는 선으로만** 처리한다(아픈 인물·하녀·평범한 시골 처녀·보통 청년 등). 남자도 빨간 입술을 그리지 않는다(어부 청년 시험에서 빨간 입이 나왔음 → 선으로). 프롬프트: 입술 있음 `small coral lips`, 선 처리 `the mouth is only a thin faint grey-brown LINE, no lips, no lip color` (웃는 포즈도 선 + 약한 곡선). 판단이 애매하면 Claude 가 정하고 이유를 한 줄로 말한다.
- 용어는 "키 이미지". 한국어로 답한다.
- 수정은 요청한 부분만, 한 단계씩.
- 흰 조각·흰 테두리가 눈에 띄면 안 된다 (캐릭터뿐 아니라 소품·다리 사이·침대 아래까지).
- 겹치는 소품·인물은 각도와 크기를 처음부터 맞춘다. 나중에 맞추려 하지 않는다.
- 대머리는 모자로 가린다. 늙은 인물의 주름·옆머리는 OK.
- 파일 올리기(GitHub)는 요청할 때만, `eumflix/DoMoreThings` 에만.
- 사용자가 만들어 준 분해된 파츠 세트(예시)를 나중에 줄 예정 — 받으면 이 스킬에 반영.

## 시험·교훈 기록
날짜순 원문은 `reference/lessons_log.md`. 대표 사례: 곱추 리골레토(체형 키 이미지 첫 시험, 독백 23.7초), 그리스 남자 독백, 마지막 잎새 3회 재제작(28.6초: 제로베이스 인물·소품 레이어·침대 각도·크기 비율·크로마키 시험).

