<!-- 이 문서는 opera-style/reference/felt_style.md 와 puppet-style/felt/felt_style.md 에 같은 내용으로 둔다. 고칠 때 두 곳을 같이 고칠 것. -->
# 펠트 스타일 (옵션)

기본 그림체가 아니다. 사용자가 **"펠트", "양모 인형", "펠트 배지 느낌"** 처럼 요청할 때만 쓴다. 어떤 스킬 흐름(키 이미지 → 시트 → 누끼 → 영상 코드)이든 **그림 생성 프롬프트만 바뀐다.**
(opera-style 은 `keys/` 의 얼굴·체형 키 이미지를 그대로 쓰고 거기에 펠트 질감만 입힌다. puppet-style 은 첫 캐릭터가 곧 스타일 기준이다.)

## 무엇을 만들까 — '납작 컷아웃' (채택)
- **납작한 펠트 컷아웃**: 펠트 천을 오려 겹쳐 붙인 배지·스티커 느낌. 입체감·솜 부풀림 없음, 가장자리에 손바느질 땀이 은은하게, 조각 사이에 얇은 회색 그림자.
- 3D 플러시(봉제 인형처럼 볼록) 시안은 **사용자가 거절했다**("납작한 펠트 말야"). 실밥(스티치)을 아주 진하게 넣은 시안보다 '약간 보이는' 쪽이 낫다는 반응이었다.
- 기준 이미지 `keys/felt/felt_ref.png`(opera) / `felt/felt_ref.png`(puppet): 납작 컷아웃 + 은은한 스티치 샘플 1장. **질감 참조용이며, 인물·구도는 따라 하지 않게 프롬프트에 적는다.**

## 프롬프트 틀 (영어)
참조 이미지는 호출당 최대 3장. 역할을 글로 못 박는다.
- opera-style: ① 얼굴 키(`face.png`, 여성은 `female/f8.png`) = 얼굴 그대로 ② 체형 키(`types/<체형>.png`) = 몸 비율 ③ `felt_ref.png` = **펠트 공예 질감만**.
- puppet-style: ① 캐릭터 기준 그림 ② (있으면) 체형·소품 참조 ③ `felt_ref.png` = 질감만.

```
STYLE (모든 프롬프트에 그대로): flat 2D felt cut-out craft, completely FLAT, NO 3D volume, NO plush, NO stuffing,
fuzzy matte wool-felt grain, pieces layered like felt badges, subtle hand-sewn blanket stitches along the edges,
very soft thin grey drop shadow between layered pieces only, no photographic lighting, no glossy highlights.
Reference roles: image 1 = copy this face exactly (eyes, nose, mouth); image 2 = body proportions only;
image 3 = felt craft look only (texture, stitching) — do NOT copy its character, pose or colors.
NEW CHARACTER: <인물·의상·머리·눈썹 모양 — 인물마다 눈썹을 따로 적는다>.
SHEET: 3 poses (…), each fully separated, on a flat pure green #00FF00 background, no shadows on the green, no overlap.
```
- 배경·소품도 같은 STYLE 줄을 쓴다(예: `a felt-craft night street with felt stars and a stitched crescent moon`; 소품은 초록 배경 시트로 따로 → 문, 발코니 등).
- 둘째 인물부터는 **앞서 잘 나온 시트를 세 번째 참조로 함께** 붙이면 렌더링이 일관된다(질감 참조 `felt_ref.png` 와 합쳐 3장을 넘지 않게 고른다).

## 점검 (결과마다 눈으로)
- 볼록·광택·솜 부풀림이 있나 → 있으면 `NO 3D volume` 를 앞쪽으로 옮기고 다시. (시험: 첫 인물이 현실 사진처럼 입체로 나와 한 번 다시 만들었다.)
- 얼굴이 키 이미지와 같나, 눈썹 모양이 인물 설정대로인가, 몸이 키 이미지 비율인가.
- 인물 사이 입체감 차이(시험에서 백작·피가로가 로지나보다 약간 더 입체적) — 눈에 띄면 가장 납작한 시트를 참조로 다시.

## 누끼·영상 코드
- 연두(`#00FF00`) 시트는 `scripts/chroma_cut.py <img> <outdir> green 20000` 으로 자른다. 자른 순서는 시트 순서가 아니라 **위치 순서**일 수 있으니 파일마다 확인. 점검은 어두운 보라 배경 위에서.
- 합성할 때 펠트가 떠 보이지 않도록 인물 발 밑에 **납작한 접지 그림자**(타원, 옅게)와 스프라이트 뒤의 **아주 얇은 회색 그림자**를 넣는다.
- 자막 아바타는 스프라이트 윗부분을 잘라 만든다. **인물별로 자르는 높이를 따로 둔다**(시험: 머리 장식이 있는 여성 인물은 같은 비율이면 입 아래에서 잘렸다). 아바타 이미지를 직접 열어 본다.
- 세로 쇼츠에서는 카드(제목·맺음말) 글자를 좁은 창에 맞게 줄바꿈하고 글자 크기를 줄인다.
- 완성 코드 예: opera-style `examples/barber_felt_make_show.py` (세비야의 이발사 40초, 납작 컷아웃, 말 없이 자막만, 가로·세로 쇼츠, 장면별 BGM).

## 시험 기록 (2026-12, 세비야의 이발사 도입 40초)
- 인물 3명(백작·피가로·로지나) 시트 각 3포즈 + 소품(문·발코니) + 배경 1장 → 40초 영상, 가로·세로 쇼츠 렌더 확인.
- 한계: 입이 움직이지 않음(포즈 교체만), 발코니 난간이 사진처럼 보임, 인물 간 입체감 차이, Flow 크레딧은 시험 때 읽을 수 없었음.
