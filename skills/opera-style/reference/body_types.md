# 원본 PPT 인형 분석·체형별 비율 (SKILL.md 에서 옮김)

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
- (영상용 확정 비율은 맨 아래 '확정 비율' 절을 따른다.)
- 공통 얼굴 문구(틀의 face construction 대신 써도 됨): `face: an egg-shaped oval slightly taller than wide; eyes are horizontal white ovals each 0.31 of the face width, centers 0.55 face-widths apart, placed at 61% down the face; a big dark iris filling 60% of each eye with a small white highlight dot; a very tiny mouth just above the chin; short thick dark brows; no blush.`

## 확정 비율 (라 트라비아타 캐릭터 재제작, 2026-12-21 사용자 승인)
**머리 크기는 모두 동일하다** (머리카락·수염 포함, 남자 키의 약 18%). 인물마다 머리를 달리 키우거나 줄이지 않고, **달라지는 것은 키 높이뿐**이다.
| 대상 | 머리 크기 | 전체 키 | 다리 | 메모 |
|---|---|---|---|---|
| 남자(알프레도·가스톤·제르몽) | 동일 (≈ 18%) | 머리 ≈ 5.5개 | ≈ 36% | 땅딸막·인형 같음, 아기 체형(chibi) 아님 |
| 여자(비올레타·플로라·안니나), 드레스 길이 포함 | 동일 | 남자보다 약 8% 작게(머리 약 5개) | 드레스에 가림 | 사용자: "여자들 키 조금만 줄여" |

(가스톤·제르몽은 머리카락·수염 때문에 머리가 커 보여 한 번 머리만 25% 줄인 그림을 썼다. 이는 '머리가 커 보이는 것'을 바로잡은 것일 뿐, 기준은 위의 동일한 머리 크기다. 사용자 지적: "머리 크기가 너무 커".)
**프롬프트 문구:** `compact and doll-like, the head is about 18 percent of the total height (total height about 5.5 head-heights, noticeably SHORTER than a normal figure but NOT a chibi), thin tube legs about 36 percent of the total height`.
**수정 방식 = 한 가지만 바꿔 다시 그리기:** 확정된 그림을 1번 참조로 걸고 `Redraw the SAME character ... keep face, hair, clothes ... ONE CHANGE ONLY: make the whole body about 8 percent shorter` / `make the HEAD about 25 percent smaller including hair`. 2번 참조는 `keys/types/*.png`(비율만 참고, 옷·머리 아님).

**겪은 실패 (재발 방지):**
1. 예전 문구 `5.3 head-heights + BIG head` 는 머리가 키의 1/4 이 되어 아기 같은 비율이 나왔다. 머리가 큰 인형이라는 말을 문구에 넣지 않는다.
2. 반대로 `head 1/6, 6.3 head-heights, legs 40%` 는 '원본보다 너무 길쭉'. 정답은 그 중간(위 표). **숫자는 `keys/types/_lineup.png` 와 직접 재서 맞춘 뒤 생성**하고, 결과를 '된 것 같다'고 말하지 말고 7명 키 정렬 비교표(바닥 정렬, 연두 배경 마스크 bbox 크롭)로 사용자에게 보여 준다.
3. 중간에 스킬이 바뀌면 캐릭터 간 키 비율이 어긋난다 → 비율을 바꿀 때는 **전체를 같은 날 같은 문구로 다시 뽑는다.**
4. 새 Flow 프로젝트가 필요하면(이전 프로젝트의 영향을 끊고 싶을 때) 도구에 옵션이 없으므로 자동화 크롬(CDP)으로 flow.google.com → 프로젝트 → 새 프로젝트를 눌러 만든다.
5. 아픈 인물의 입술: 색 있는 입술은 '생기 있어' 보인다 → `a thin faint grey-brown LINE mouth, no lips, no color, pale skin` (활짝 웃는 포즈에서도 선 + 아주 약한 곡선).
6. Flow 가 가끔 빈 결과를 돌려주면 도구가 600초 기다린 뒤 보류한다 → `flow_create` 단건으로 다시, 또는 새 견적으로 `batch_generate`.
7. 눈썹: 모두에게 가는 곡선 눈썹을 주지 않는다(성격·나이별). 머리카락이 눈썹을 덮는 인물(곱슬머리 가스톤)은 `eyebrows clearly visible ABOVE the hair line` 를 넣는다.
8. 입술(여자·남자 모두): 캐릭터 특성(화려함·요염 등)을 나타낼 때만 입술 모양을 살리고, 아니면 가는 선 입. 아픈 인물은 항상 선 입(위 5번). SKILL.md '사용자 선호' 참조.
