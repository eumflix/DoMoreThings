---
name: opera-style
description: 음플릭스 [10분오페라] 그림체(이현도 선생님 관절 종이인형 스타일)로 새 캐릭터·포즈 그림을 만들 때 사용. 구글 Flow 생성에 '키 이미지'(원본 인형 얼굴·전신)을 항상 자동으로 붙이고, 원본 인형에서 잰 비율 규칙을 프롬프트에 넣는다. 원본 PPT 인형에서 잰 체형별(여성·마른·보통·근육질·거구·노인·곱추·어린이) 비율과 체형 키 이미지도 들어 있다. '오페라 그림체', '내 그림체로', '10분오페라 캐릭터', '음플릭스 스타일' 요청에 쓴다. 투명 PNG 로 자르기·움직이기는 puppet-assets / puppet-show 스킬.
---

# 10분오페라 그림체로 그리기 (키 이미지 방식)

글 설명만으로는 Flow 가 눈을 자기 기본 귀염체(작은 점눈)로 바꿔 버린다 (2026-12-18 시험: 숫자로 '눈 크게'를 적어도 2번 연속 실패).
그래서 **원본 인형 그림 2장(키 이미지)을 모든 생성에 항상 붙인다.** 사용자가 참조를 따로 줄 필요 없다.

## 키 이미지 (이 스킬 폴더 안, 바꾸지 말 것)
- `keys/face.png` — 원본 인형 얼굴 (퍼펫메이커 네모리노, 정면). 눈·눈썹·코·입 구성의 기준.
- `keys/body.png` — 원본 인형 전신 (양팔 벌린 정면). 머리 크기·팔다리 굵기·신발·흰 테두리의 기준.
- 출처: `eumflix/puppetmaker` 인형 공방(https://eumflix.github.io/puppetmaker/) 화면 캡처.
- Flow 참조는 최대 3장 → 키 이미지 2장 + 상황별 1장(앞에서 만든 이 캐릭터 시트 등)까지.
- 경로(절대): `C:\Users\USER\.claude\skills\opera-style\keys\face.png`, `...\keys\body.png`

## 원본 비율 (퍼펫메이커 관절 좌표에서 잼 — 5개 배역 모두 같은 기본 몸)
- 전체 키 = 머리(머리카락 포함) **5.3개**. (눈대중 '6~7등신'은 틀렸음)
- 눈 높이: 머리 꼭대기에서 **58%** 아래 (얼굴 아래쪽에 모임). 입: 84% 지점.
- 두 눈 중심 사이 = 머리 높이의 **45%**, 눈 사이 틈 ≈ 눈 하나 폭. 눈은 흰자 넓은 큰 아몬드형 + 큰 갈색 홍채, 시선 살짝 옆.
- 어깨 폭 ≈ 머리 1개, 몸통(턱~엉덩이) ≈ 1.8개, 다리(엉덩이~발바닥) ≈ 2.5개, 양팔 벌린 폭 ≈ 4개.
- 팔다리 = 가는 관 모양, 손 = 엄지 있는 벙어리장갑형, 신발 = 검은 둥근 덩어리.
- 색 = 매끈한 평면 벡터 + 아주 옅은 음영, 옷 가장자리에 얇은 흰 선. 볼터치 없음.

## 원본 PPT 인형 분석 (인형놀이1~4_(완).pptx, 2026-12-18)
사용자가 준 원본 PPT 4개(슬라이드 165장, 인형 그룹 630개, 중복 빼면 338개)를 도형 좌표로 직접 잼.
출처 파일: `C:\Users\USER\Desktop\인형놀이1_(완).pptx` ~ `인형놀이4_(완).pptx` (파츠별 분해 세트는 사용자가 나중에 준다고 함).

**만드는 방식:** 인형 하나 = 단순 도형 30~60개 묶음. 얼굴·눈 = 타원, 팔다리·몸통 = 둥근 사각형, 머리카락·옷자락 = 자유형, 목 = 작은 사각형. 평면 단색 칠(그라데이션 없음), 몸 외곽선 없음.

**얼굴 틀 — 체형과 상관없이 모든 인형이 같다** (얼굴 = 살색 타원, 수치는 얼굴 폭/높이 기준):
- 얼굴 타원 폭:높이 = **0.88** (살짝 세로로 긴 달걀형). 목 = 얼굴 높이의 0.5, 짧은 살색 사각형.
- 눈 = **가로로 긴 흰 타원**(높이/폭 0.81), 폭 = 얼굴 폭의 **0.31**. 두 눈 중심 거리 = 얼굴 폭의 **0.55**, 눈 사이 틈 ≈ 눈 폭의 0.8.
- 눈 높이 = 얼굴 위에서 **61%** 지점(얼굴 아래쪽). 눈동자 = 눈 폭의 **59%** 크기 진한 갈색·회색·파랑 원 + 작은 흰 하이라이트 점.
- 입 = 아주 작다(얼굴 폭의 0.15), 얼굴 위에서 **88%** 지점(턱 바로 위). 눈썹 = 짧고 굵은 검은 타원. 볼터치 없음.

**그림자 — 모든 인형에 같은 그룹 그림자:** 검정, 진하기 40%(투명도 60%), 크기 104%, 바로 아래로 3pt, 흐림 3~4pt (인형 키 약 450pt 기준 → 키의 약 0.7% 아래, 흐림 0.8%). 인형극 코드에서 인형 뒤 그림자를 넣을 때 이 값을 기준으로 한다.

**파츠 그림자 — 앞 파츠가 뒤 파츠에 그림자를 드리운다** (2026-12-18 사용자 지적 후 PPT 재확인):
- 원본 PPT 에서 큰 앞 파츠(곱추의 소매·두건, 노인의 부츠·조끼, 근육질의 흰 겉옷·팔 등)에 그룹 그림자와 같은 값의 그림자가 따로 걸려 있다(검정 40%, 아래 3pt, 흐림 4pt). 파일 2~4에서 인형 파츠의 약 4~5%에 걸림.
- 그래서 생성 그림도 '종이 조각을 겹쳐 붙인' 느낌이어야 한다: 모자·얼굴·깃·소매·손이 그 뒤 파츠(혹, 몸통, 다리)에 옅은 그림자를 드리운다. 그림자 없으면 평평한 스티커처럼 보인다.
- 프롬프트에 항상 넣을 문구: `LAYERED PAPER LOOK: the puppet is made of stacked paper pieces, and every piece that lies IN FRONT of another piece casts a soft grey drop shadow onto the piece behind it (about 40% black, slightly blurred, shifted a little downward): <예: the cap and the face cast a shadow onto the hump behind them, the collar onto the chest, the sleeves and hands onto the body, the tunic onto the legs>.` 배경에는 그림자를 넣지 않게 `no cast shadow on the background` 도 함께 쓴다(배경 그림자는 인형극 코드에서 넣음).
- 인형극 코드에서 따로 만든 레이어(인물 위 이불, 탁자 위 소품 등)를 겹칠 때도 앞 레이어에 같은 그림자(아래로 키의 약 0.7%, 흐림 약 0.8%, 진하기 40%)를 넣는다.

**체형별 비율** (키 = 얼굴 높이 몇 개, 폭·굵기 = 얼굴 폭 몇 개; 보통 남자 키는 머리카락 포함 머리로 5.3개 = 위 '원본 비율'과 같음):

| 체형 | 키(얼굴 높이) | 몸통 폭 | 팔 굵기 | 다리 굵기 / 다리 길이(키 대비) | 특징 |
|---|---|---|---|---|---|
| 여성 | 6.2~6.4 | 어깨 ≈1.3, 치마 끝 3.1~3.5 | 0.3~0.45 | 다리 안 보임 | 바닥까지 닿는 종 모양 드레스, 두 손 앞으로 모음, 긴 머리 |
| 마른 남자 | 5.7~6.1 | 1.2~1.3 | 0.3~0.5 | 0.45 / 36% | 가는 몸통, 아주 가는 긴 다리, 검은 부츠 |
| 보통 남자 | 5.9~6.1 | 1.3~1.4 | 0.3~0.5 | 0.5 / 35% | 튜닉·벨트, 검은 부츠 |
| 근육질 | 5.6~6.6 | **2.0 이상** | **0.6** | 0.6 / 47%(망토) | 넓은 어깨, 굵은 팔, 망토·수염, 사나운 눈썹 |
| 거구 | ≈6.6 | 2 이상 + 망토 | 0.6 | 굵음 | 덥수룩한 수염이 입을 가림, 망토로 몸을 크게 |
| 노인 | ≈6.3 | 1.5 + 부푼 소매 | 0.35 | 보통 | 대머리 + 옆머리 흰색, 긴 흰 수염(입 가림), 부푼 소매 |
| 곱추 | **≈4.5** (작다) | 1.2~1.6 | **0.7~0.9**(큰 소매·손) | 0.6 / 32%, 무릎 굽힘 | 혹·두건이 머리보다 높이 솟고 **얼굴이 가슴 앞 낮은 곳**에 |
| 어린이 | ≈5.4 | ≈1.0 | 0.3 | 0.35 / 42% | 전체가 작고 얼굴이 조금 더 둥글다(폭:높이 ≈1.0) |

**체형 키 이미지 (새로 추가):** `C:\Users\USER\.claude\skills\opera-style\keys\types\` — `woman.png`, `thin_man.png`, `man.png`, `muscular.png`, `big.png`, `old.png`, `hunchback.png`, `child.png` (원본 PPT 인형을 흰 배경으로 뽑은 것), `_lineup.png`(얼굴 높이 기준 크기를 맞춘 체형 한눈표).
- 새 캐릭터: 참조 3장 = **[face.png, body.png, types/<체형>.png]**. 체형 이미지가 몸 비율을, face 가 얼굴을 잡는다.
- 이미 기준 시트가 있는 캐릭터: **[face.png, types/<체형>.png, 그 캐릭터 시트]**.
- 체형 이미지의 옷·색이 따라오지 않게, 프롬프트에 'copy ONLY the body proportions from the third reference, not its clothing or colors' 를 넣는다.

**체형별 프롬프트 문구 (NEW CHARACTER 뒤에 붙임):**
- 여성: `BODY TYPE: slender woman, narrow shoulders, a long floor-length bell-shaped gown that hides the legs, hem about 3.3 face-widths wide, height about 6.3 face-heights, hands folded in front.`
- 마른 남자: `BODY TYPE: slim young man, narrow torso about 1.3 face-widths, very thin long tube legs about 36% of the height, height about 5.9 face-heights.`
- 보통 남자: `BODY TYPE: average man, torso about 1.35 face-widths, tube legs 35% of the height, height about 6 face-heights.`
- 근육질: `BODY TYPE: muscular man, very broad shoulders and chest about 2 face-widths, thick arms and legs (0.6 face-widths), a cape, fierce thick brows.`
- 거구: `BODY TYPE: huge heavy man, wide body more than 2 face-widths, a big cloak, a bushy beard covering the mouth.`
- 노인: `BODY TYPE: old man, bald crown with white side hair, long white beard covering the mouth, puffy wide sleeves, thin arms, height about 6.3 face-heights.`
- 곱추: `BODY TYPE: hunchback, a large hump/hood rising higher than the head so the face sits low in front of the chest, bent knees, short (about 4.5 face-heights), oversized sleeves and hands.`
- 어린이: `BODY TYPE: child, small overall (about 5.4 face-heights), slightly rounder face, narrow torso about 1 face-width, thin limbs.`
- 공통 얼굴 문구(틀의 face construction 대신 써도 됨): `face: an egg-shaped oval slightly taller than wide; eyes are horizontal white ovals each 0.31 of the face width, centers 0.55 face-widths apart, placed at 61% down the face; a big dark iris filling 60% of each eye with a small white highlight dot; a very tiny mouth just above the chin; short thick dark brows; no blush.`

## 프롬프트 틀 (영어, 그대로 쓰고 NEW CHARACTER 만 바꿈)
```
Draw a NEW character in exactly the same art style as the two reference images (they show the house style: a jointed paper cut-out puppet). Copy from the references: the face construction (large almond eyes with wide whites and big round brown irises looking slightly sideways, thick short slanted brows, tiny line nose, tiny coral mouth placed low), the head size, the smooth flat vector colors with soft subtle shading, the thin tube-shaped arms and legs, mitten hands, black rounded blob shoes, the white outline accents on clothing edges. Do NOT copy the reference clothing, hat or hair color. PROPORTIONS: total height 5.3 head-heights, a short visible neck, arms held out to both sides slightly downward and symmetric like the reference body, legs straight and slightly apart. NEW CHARACTER: <인물·머리·옷·소품을 구체적으로>. Front view, facing the viewer. Plain pure white background, no shadows, no ground, no text, one figure centered.
```
- 옷·모자·머리색을 반드시 NEW CHARACTER 에 적는다. 안 적으면 키 이미지의 갈색 재킷·베레모가 따라 나온다.
- 포즈 시트(퍼펫 에셋용)는 위 틀의 마지막 두 문장을 puppet-assets 스킬의 시트 규칙(격자, 넓은 간격, 같은 방향)으로 바꾼다. 키 이미지은 그대로 붙인다.
- 한 캐릭터의 기준 시트가 정해지면, 이후 그 캐릭터 그림에는 [face, body, 그 캐릭터 시트] 3장을 붙인다.

## 결과 점검 (Flow 결과마다)
1. 눈: 크고 흰자가 넓은가? 작은 점눈이면 실패 → 다시.
2. 키 ≈ 머리 5개 남짓, 머리가 크고 팔다리가 가는가?
3. 신발 검은 덩어리, 옷 가장자리 흰 선, 볼터치 없음.
4. 키 이미지의 옷·모자가 섞여 들어오지 않았나?
5. 목이 없어 머리가 어깨에 박혀 보이면 'a short visible neck' 를 강조해 다시.

## 단색 배경 생성 + 크로마키 누끼 (2026-12-18 시험, 사용자 제안)
흰 배경 대신 **순수 형광연두(#00FF00) 또는 자홍(#FF00FF) 단색 배경**에서 그리게 하면, 다리 사이·팔 사이 빈 공간까지 같은 색이라 저절로 투명이 된다 (흰 조각 문제가 구조적으로 사라짐).
- 프롬프트 끝에: `BACKGROUND: a perfectly uniform solid pure neon green color (#00FF00) filling the entire image edge to edge, including the space between the legs, no gradient, no vignette, no floor, no cast shadow on the background, no text.`
- 자르기: `python scripts/chroma_cut.py <그림> <출력폴더> green|magenta [최소면적]` (01.png… + 진한 배경 미리보기).
- **시험 결과 (협탁 1개, 존시 포즈 시트 6개를 자홍·연두로 각각 생성):** 8장 모두 배경이 번지지 않는 완전 단색으로 나왔고, 다리 사이·옷 사이가 깨끗이 투명. 가장자리 1~2px 에 배경색 선이 남아 안쪽 1px 깎기+번짐 제거를 넣었다. 이후 **연두는 얇은 올리브색 선(화면 크기에서 1px 미만), 자홍은 회색·어두운 테두리 느낌의 띠가 더 보임** → 인물·가구는 연두가 낫다.
- 주의: 초록 물체(담쟁이·잎·초록 앞치마)는 연두 배경과 같이 지워지니 자홍을 쓰고 자홍은 번짐 제거 값을 더 손봐야 한다 (미시험). 피부·갈색 머리·나무는 연두에서 문제 없었다.
- 아직 영상에 끼워 넣어 보지는 않았다 (누끼 품질만 확인).

## 참조 이미지 고르는 규칙 (2026-12-18 마지막 잎새 다시 그리기에서 배움)
- **예전 그림체로 만든 시트를 참조로 걸면 그 얼굴(작은 둥근 눈·눈 밑 그늘)이 키 이미지보다 강하게 따라온다.** 그림체를 바꿀 때는 예전 시트를 빼고 **[face.png, body.png, types/<체형>.png]** 로 처음부터(제로베이스) 만들고, 의상·머리는 글로 적는다.
- 눈 문구는 강하게: `THE EYES MUST BE COPIED EXACTLY FROM THE FIRST REFERENCE IMAGE: HORIZONTAL almond-shaped eyes clearly WIDER THAN TALL (height about 0.8 of the width), not round, very wide white area, each eye about one third of the face width, set close together and placed low; big very dark brown irises pushed toward the outer side so the character glances sideways, the iris touching the upper eyelid, small white highlight dot; NO eye bags, NO dark circles`. 안경 쓴 인물은 `small thin round glasses resting low on the nose that do NOT hide the eyes`.
- 대머리 노인 화가는 정수리가 그대로 보이지 않게 **베레모**를 씌운다 (사용자 요청): `a soft dark burgundy painter's beret ... fully covers the top of his head, so NO bald scalp is visible; tufts of white hair stick out below the beret`. 모자만 바꿀 땐 이미 확정된 그 인물 시트를 3번째 참조로 걸고 'same six poses ... ONE CHANGE: …' 로 쓰면 얼굴·포즈가 그대로 유지된다.
- 결과 점검 때 키 이미지 얼굴과 새 얼굴을 **나란히 붙여 확대**해서 눈 모양(가로로 긴지)·눈동자 위치(옆을 보는지)를 비교한다.
- 크기: 같은 장면 어른끼리는 머리 폭(머리카락 포함) 비율 약 0.9 (존시: 할아버지의 0.92배). 어린이만 0.75~0.85.

## 시험 기록
- 2026-12-18 곱추 리골레토(체형 키 이미지 첫 시험): 참조 [face, body, types/hunchback] + 체형 문구 + 공통 얼굴 문구 1회. 실루엣은 원본 곱추와 같게 나옴(혹이 머리보다 높고 얼굴이 가슴 앞 낮은 곳, 무릎 굽힘, 큰 소매, 검은 둥근 신발), 체형 이미지의 옷·색은 안 따라옴. 눈동자가 밝은 갈색으로 나옴 → 'dark brown-black irises'. 2회째(+ LAYERED PAPER LOOK 문구): 모자가 혹 위에, 얼굴·깃·소매가 몸통 위에 옅은 그림자를 드리워 종이를 겹친 느낌이 남. 성공.
  - **주의(사용자 정정):** 얼굴 주름선은 문제가 아니다. 노인·늙은 인물은 주름과 옆머리(흰·회색)를 넣는 게 맞다. 'no wrinkle' 같은 문구를 넣지 말 것. 3회째에 'gentle age wrinkle lines on the forehead, under the eyes and beside the nose, tufts of grey side hair sticking out from under the cap' 를 넣어 원하는 모습이 나옴 (`assets/rigoletto/rig_char.webp`). 이 그림을 참조로 포즈 시트 6종도 같은 얼굴로 나옴.
  - 이 리골레토로 저주 독백 인형극(23.7초) 제작: `assets/rigoletto/make_show.py`.
- 2026-12-18 그리스 남자: 글만(2회) → 비율·포즈 OK, 눈 실패. 키 이미지 2장 + 위 틀(1회) → 눈·신발·팔다리 원본과 같은 인상. 남은 차이: 목이 짧아 머리가 어깨에 붙음 → 틀에 'short visible neck' 추가함 (추가 후 미시험).


## 겹치는 물체는 레이어로 나눠서 생성 (2026-12-18 마지막 잎새 시험에서 배움)
인형극에서 서로 겹치는 물체(침대와 누운 인물, 의자와 앉은 인물, 탁자와 그 위 물건, 문과 열린 틈 등)를
**한 장 그림으로 한꺼번에 만들지 않는다.** 한 장으로 만들면 침대가 잘리고(다리·발치가 없음), 포즈를 바꿀 때마다 침대 모양까지 달라지고, 크기를 따로 맞출 수 없다.
- **뒤→앞 순서의 별도 이미지로 만든다.** 예) 침대: ① 빈 침대 틀(헤드보드·베개·매트리스·다리 전부, 이불 없음) → ② 인물 상체(허리에서 평평하게 자름, 침대·이불 없음) → ③ 이불(따로, 매트리스 폭과 같게).
- 프롬프트에 **'NO bed, NO blanket, nothing else around her; clean straight horizontal cut at the waist'** 처럼 빼야 할 것과 잘리는 선을 명시한다. 가려질 부분(허리 아래)은 그리지 않게 한다.
- 인물 포즈 시트는 모두 같은 크기·같은 잘림 선으로 요청하고, 기존 캐릭터 시트를 참조 이미지로 걸어 같은 얼굴을 유지한다.
- 코드에서 인물의 잘린 선 위로 앞 레이어(이불)를 **약 40px 겹쳐** 올려 틈이 안 보이게 한다. 앞 레이어는 세로 방향으로 눌러 맞춰도 된다.
- 흰 물체(흰 시트·잠옷)는 흰 배경에서 같이 지워질 수 있으니 자를 때 `noholes` 를 쓰고 미리보기를 직접 확인한다.

## 인물 크기·테두리 점검 (같은 시험에서 배움)
- **인물 간 비율:** 서로 다른 시트에서 나온 인물은 같은 배율로 올리면 크기가 맞지 않는다. 머리 폭(머리카락 포함)을 재서 맞춘다. 어른 대비 어린이는 머리 폭 약 0.75~0.85배.
- **흰 테두리 제거 스크립트(바로 쓰기):** `C:\Users\USER\.claude\skills\opera-style\scripts\defringe.py` — 투명 PNG 를 `python defringe.py <png 또는 폴더> --erode 3 [--white|--no-white]` 로 돌리면 `<이름>_clean.png` 가 나온다. 코드에서는 `from defringe import defringe` 후 `defringe(im, erode, white)`. 인물 erode 3 + white, 흰 옷 인물 erode 3 + no-white, 소품 erode 2, 침대·이불 같은 흰 물체 erode 1 + no-white. 사용 뒤에는 꼭 확대해서 확인한다.
- **안쪽 흰 틈(누끼) — 인물·소품 모두 항상 처리** (2026-12-18 리골레토·마지막 잎새에서 배움): 자르기 스크립트는 바깥 배경만 지워서, 팔을 내린 포즈의 팔과 몸 사이, 의자 다리 사이, 탁자 다리와 선반 사이처럼 **좁은 입구로 이어졌거나 사방이 막힌 흰 배경**(그 위에 드리운 회색 그림자 포함)이 그대로 남는다. 영상에 올리면 흰 조각이 보인다.
  - 인물: `defringe(im, 3, True, gaps=True)` / CLI `--gaps`. 위쪽 42%(흰 목깃·눈·흰머리)는 건드리지 않는다. 흰 깃·흰 앞치마가 더 아래까지 있으면 `gap_top` 을 키운다.
  - 소품: `defringe(im, 2, False, gaps="prop")` / CLI `--prop-gaps`. 바깥과 이어진 흰 틈 + 나무·천으로 둘러싸인 '무늬 없는 순백' 틈만 지우고, 창유리·캔버스·전등갓·액자 속 그림은 남긴다.
  - 흰 물체(침대·이불·흰 커튼)는 gaps 를 쓰지 말고 미리보기를 직접 본다. (실제로 침대에 `prop` 을 썼더니 흰 베개·매트리스가 통째로 지워졌음.) 흰 매트리스가 위에 있고 아래 나무 다리에 흰 테두리가 남으면 `defringe(im, 2, True, white_from=0.55)` 처럼 흰색 제거를 아래쪽에만 건다. 알록달록한 이불은 `erode 2 + white`.
  - **다리 달린 가구(협탁·의자·이젤·침대) — 2026-12-18 사용자 재지적:** 다리 사이·틀 아래에 흰 조각과 회색 그림자 띠가 남는다. 반드시 지운다.
    - `clear_below=<비율>`: 그 높이보다 아래에 있는 옅은 무채색(흰·회색, 채도<45)을 전부 지운다. 협탁 0.5, 의자 0.58, 이젤 0.62 (캔버스 흰 종이는 그 위라 남음). 램프 유리처럼 옅은 부분이 위에 있으면 `white=False` 로 둔다.
    - `rim=N, rim_from=f, rim_top=M`: 흰 물체(침대 베개·매트리스)가 있어 `white` 를 못 쓸 때, 바깥에서 N px 안의 밝은 무채색만 지운다. **N 은 원본 픽셀 기준**이라 화면에서는 배율만큼 줄어든다 (침대 배율 0.29 → N=24 가 화면 약 7px). 틀·다리가 있는 아래쪽(f 이후)은 크게(24), 베개·매트리스가 있는 위쪽은 작게(rim_top=9).
  - **검수:** 자른 뒤 진한 색(자홍·초록) 배경 위에 올려 확대해서 팔 사이·다리 사이·손잡이 안쪽에 흰 조각이 없는지 본다. 흰 배경·밝은 배경 위에서는 안 보이므로 꼭 진한 배경으로 본다.
- **흰 옷 입은 인물의 테두리:** `white="smart"` — 흰 테두리 바로 안쪽이 머리카락·피부처럼 색 있는 부분일 때만 지우고 흰 잠옷 가장자리는 남긴다 (존시 머리카락 바깥 흰 띠 해결).
- **종이 그림자 띠:** LAYERED PAPER LOOK 으로 만든 그림은 흰 배경 위에 옅은 회색·크림색 그림자 띠가 붙어 나온다. white 모드에서 가장자리 10~12px 안의 무채색·옅은 크림색을 함께 지우도록 스크립트에 넣었음 (잎사귀 바깥 흰 띠 해결).
- **무대 커튼:** `scripts/stage_curtain.py` 의 `Curtain(W, H).draw(c, open_frac, t)` 를 쓴다 (사용자 지정 2026-12-18). 위는 금색 술 달린 **물결 휘장만** (뒤 네모난 주름 커튼은 지움) 작게 줄여 화면 위에 약 26px 만 걸리게, 양옆은 다 열렸을 때 약 24px 만 보이게.
- **흰 테두리:** Flow 가 그린 흰 스티커 외곽선이 잘라낸 PNG 가장자리에 남아 화면에서 흰 여백으로 보인다. 로드할 때 가장자리 약 7px 안의 '거의 흰' 픽셀을 지우고 알파를 2~3px 깎은 뒤 살짝 블러한다. 단, 흰 옷(잠옷)은 같이 깎여 유령처럼 반투명해지므로 흰 옷 입은 인물에는 `white="smart"` 를 쓴다.
- **검수는 확대해서:** 미리보기 격자만 보고 통과시키지 않는다. 인물 주변·잘린 선·겹침 부분을 2배 이상 확대한 크롭으로 확인한다.


## 겹치는 레이어는 카메라 각도를 하나로 통일 (2026-12-18 침대 시험에서 배움)
레이어로 나눠 만들 때 **모든 레이어를 같은 카메라 각도로 생성**한다. 침대는 위에서 내려다본 각도, 인물과 이불은 정면 각도로 따로 그리면 합쳤을 때 매트리스가 떠 보이고 이질감이 난다.
- 기본 각도: **눈높이 정면 입면(strict flat 2D eye-level front elevation)**. 10분오페라 인형이 정면이므로 겹치는 소품도 같은 각도로 맞춘다.
- 프롬프트에 항상 넣을 문구: `strict flat 2D eye-level front elevation, exactly like the standing character in the reference image, camera at mattress height, no perspective, no top-down view, the top surface of the mattress/table/seat is NOT visible, nothing seen from above` (침대 대신 탁자·의자 등으로 바꿔 쓴다).
- 참조 이미지로 **이미 만든 인물 시트**를 함께 걸어 같은 각도를 따라 하게 한다.
- 결과 점검: 윗면(매트리스 위, 탁자 위)이 보이면 실패 → 다시. 소품 윗면이 보이면 정면 인물과 층이 어긋난다.
- **겹치는 소품은 한 장에 같이 만든다 (사용자 재지적 2026-12-18):** 침대와 이불을 따로따로 만들면 Flow 가 매번 다른 각도(침대는 3/4 원근, 이불은 정면)로 그린다. 반드시 **한 번의 생성에 두 물체를 나란히** 요청한다: `Two SEPARATE objects side by side ... both drawn from EXACTLY THE SAME CAMERA ANGLE: strict flat 2D eye-level side elevation ... LEFT OBJECT: bed (no blanket) ... RIGHT OBJECT: the matching quilt ALONE, the same width as the bed between the headboard and the footboard`. 예전 각도가 틀린 소품 그림은 참조로 걸지 않는다(각도가 따라옴). 참조는 인물 시트 + body.png.
- **침대 속 인물은 '완성 장면 먼저' (사용자 재지적 2026-12-18):** 소품끼리 각도만 맞추면 안 되고, 그 안에 들어가는 인물 자세까지 맞아야 한다. 매트리스 뒤에 똑바로 선 인물을 허리에서 자르면 '침대 뒤에 서 있는' 것처럼 보인다.
  1. 먼저 **인물이 침대에 들어간 완성 장면 한 장**을 만든다 (참조: 인물 시트 + 침대·이불 시트 + face.png): 머리판 쪽 베개에 기대 반쯤 앉고, 이불이 허리부터 덮고, 다리 모양대로 이불이 낮게 불룩. 인물 치마·옷이 매트리스 아래로 늘어지면 실패 → 'NOTHING of her nightgown hangs below the mattress'.
  2. 그 완성 장면 **하나만** 참조로 걸고 '같은 시점·같은 크기로 두 레이어로 나눠 그려라': 침대(인물·이불 없이) / 이불만(인물이 누운 모양 그대로 — 허리 쪽 솟음 + 다리 쪽 낮은 불룩).
  3. 코드: 인물은 이불 왼쪽 솟은 부분 위(이불 폭의 약 0.27 지점), 베개 쪽으로 −4° 기대게, 허리 잘린 선은 이불 꼭대기보다 약 45px 아래로 숨긴다.
- **(최종 결정, 사용자 확인 2026-12-18)** 침대 속 인물은 **베개에 기대 반쯤 앉은 자세**로 충분하다. 반듯이 눕히면(아래 시험) 과하다고 하셨다 — 수정은 한 단계씩, 극단적으로 바꾸지 말 것. 이 자세의 포즈 시트는 완성 장면과 같은 시점의 '앉은 상반신'(머리·어깨·팔·무릎 위 손, 아래는 수평으로 잘림) 6개로 만든다.
- **인물 모델링이 키 이미지에서 멀어졌을 때 (2026-12-18 사용자 지적 '그림체가 달라졌어'):** 포즈를 바꾸려고 이전 시트를 참조로 걸면 몸 각도는 유지되지만 **얼굴·질감이 사실적으로 변한다**(코 윤곽, 볼터치, 눈꺼풀·눈 밑 음영, 눈이 둥글어짐). 이때는 **[face.png(1번째), 몸 각도를 가진 시트(2번째), types/<체형>.png]** 로 걸고 `Redraw ... keep the pose/angle/hair/clothes exactly, change ONLY the face and modeling to match the FIRST reference` 라고 한다. 얼굴 문구: `simple round face in one flat skin tone, NO blush, NO nose shading, only a tiny line for the nose, tiny coral mouth low, thick short slanted solid eyebrows, HORIZONTAL almond eyes wider than tall with very wide whites, big dark irises pushed sideways touching the upper lid, one highlight dot, no eyelashes, no under-eye shading`. **'flat vector' 라고만 쓰면 검은 윤곽선이 생겨 종이 느낌이 사라진다** → `KEEP the layered cut-paper look with soft paper shadows and NO dark outlines anywhere` 를 꼭 같이 쓴다. (2번 만에 해결)
- **크기 비율은 머리 폭으로 맞춘다:** 같은 장면의 사람들은 머리 폭(머리카락·모자 포함)을 재서 맞춘다 (존시 = 할아버지의 0.95배). 그러고 나서 침대 폭은 완성 장면 그림의 비율대로 존시 머리 폭의 약 3.9배로 잡는다. 침대 폭을 눈대중으로 정하면 침대가 사람보다 커져 비율이 어긋난다 (처음엔 침대 폭 580px 로 잡아 존시와 할아버지가 안 맞았음 → 400px).
- 참고(시험 기록): **'누워 있다'는 정말 눕힌다 (사용자 재지적 2026-12-18, 앉은 자세로 만들었다가 지적받음):** 앉은 자세(베개에 기대 앉음)는 누운 게 아니다. 완성 장면 프롬프트에 `LYING FLAT ON HER BACK, head on the pillow, whole body horizontal, NOT sitting, NOT propped up` 를 넣고, 이불은 턱 밑까지 덮게 한다. 누운 인물은 **머리·목·어깨(·팔)만** 가로로 눕힌 포즈 시트(1 슬픈 얼굴, 2 옆을 봄, 3 팔 들어 가리킴, 4 고개 숙임, 5 눈 감고 가슴에 손, 6 힘없이 손 내밂)로 따로 만들고 오른쪽을 수직으로 자른다. 코드: 침대 → 인물(머리를 베개 위, 아래는 매트리스 윗선 +38px) → 이불(세로 1.5배, 왼쪽 끝을 인물 가슴 잘린 선 위로) 순서로 그린다. 인물의 잘린 면이 이불 위로 보이면 그 포즈만 미리 오른쪽을 약 64~72% 로 잘라 낸다. 이불 위로 올라오는 손·팔은 이불이 앞 레이어라 가려지므로, 손 동작이 꼭 필요하면 그 포즈만 이불 뒤가 아닌 앞에 그린다.
- 침대 방향은 긴 면이든 발치 쪽이든 상관없다 — 중요한 건 침대·이불·인물 세 겹이 한 장면에서 나온 같은 각도인지다.
- 겹침 비율은 코드에서 맞춘다: 앞 레이어(이불)는 세로로 눌러 매트리스·침대 틀 위에 맞추고, 인물의 잘린 선은 앞 레이어 아래로 약 35px 넣어 가린다.
