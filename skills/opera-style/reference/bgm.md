# 오페라 BGM (아리아 + 분위기 음악, 자연스럽게 이어 붙이기)

퍼펫스타일은 곡 하나를 통째로 깔지만, 오페라는 **장면마다 음악이 다르다**: 그 장면의 유명 아리아가 있으면 그것을, 없으면 분위기 음악을 새로 만들어 깐다. 음악은 큐(cue) 단위로 계획하고 `scripts/bgm_build.py` 가 페이드·크로스페이드·음성 아래 낮춤을 모두 처리한다.

## 진행 순서
1. **대본 단계:** 장면마다 `music` 을 적는다(`script-shorts` 폼). 아리아가 있는 장면 `{"type":"aria","composer":"베르디","title":"축배의 노래"}` · 분위기 `{"type":"mood","mood":"조여 오는 긴장, 낮은 현악"}` · 음악 없음 `{"type":"none"}`. 없으면 감정선 표(3-1)에서 정한다. 같은 음악이 이어지는 장면은 한 큐로 합쳐진다.
2. **음성 다듬기 뒤:** `python scripts/bgm_build.py plan script.json timing.json` → `bgm_plan.json`(큐마다 영상 시각 구간). 대본이 없는 독백·단편은 이 파일을 직접 쓴다(스키마는 `bgm_build.py` 맨 위).
3. **아리아(type aria) 음원 찾기 — 저작권 없는 것만.**
   - 곡이 공개(작곡가 사후 70년 경과)여도 **연주 녹음에는 따로 권리**가 있다. 연주(녹음)가 CC0·공개(PD)·CC-BY 로 명시된 것만 쓴다. 후보 사이트: Wikimedia Commons, Musopen, Internet Archive. `WebSearch` 로 찾고 **음원 페이지에서 라이선스 문구를 직접 확인**한다(검색 결과 요약만 믿지 않는다).
   - 받기 전에 사용자에게 **파일 이름·출처·크기**를 알린다. 받은 뒤 `bgm_plan.json` 의 `file`·`license`·`source` 를 채운다(CC-BY 면 최종 보고·영상 설명에 쓸 출처 한 줄도 적는다).
   - 라이선스가 불분명하거나 NC(비영리)·ND 제한, 상업 음반, 연주자 허락 불명 → **쓰지 않는다.** 음질(32kHz/96kbps 미만)이 낮아도 쓰지 않는다. 이때 `bgm_build.py check` 가 만드는 **`bgm_request.md`**(곡명·작곡가·쓰이는 장면 시각·찾을 곳)를 사용자에게 보여 주고 파일을 요청한다. 사용자가 준 파일은 `license: "사용자제공"` 으로 적고 그대로 쓴다.
   - 아리아 장면은 보통 길이가 맞지 않는다: 음원이 길면 `from`(초)으로 시작 지점을 고르고, 짧으면 끝에서 부드럽게 사라진다(반복하지 않음).
4. **분위기 음악(type mood):** `music_create`(Flow Music)로 만든다. 프롬프트에 시대·악기·분위기·`instrumental only, no vocals` 를 넣는다(예: `19th-century Italian opera pit orchestra, low tense strings, slow pulse, instrumental only, no vocals`). 분위기별로 곡을 하나씩 만들어 **여러 장면에 다시 쓴다**(곡이 구간보다 짧으면 반복되며 이음새가 생기니 구간 길이 이상으로 만든다). 처음 한 번 Flow Music 로그인이 필요하다.
5. `python scripts/bgm_build.py check bgm_plan.json` — 파일·권리·음질 점검. 통과해야 다음.
6. `python scripts/bgm_build.py mix bgm_plan.json --voice voice.wav --voice-delay 0.9 --total <영상 길이> --out bgm_mix.wav` (traviata 는 `--voice-delay 0`, 음성 폴더 `audio/`). **쇼 폴더(또는 traviata 는 `audio/`)에 `bgm_mix.wav` 가 있으면** 예시 쇼 코드(`kit.run`/`kit.audio_args`)가 렌더 때 알아서 섞는다. 쇼츠로 자를 때는 가장자리에 0.6초/0.9초 페이드가 자동으로 붙는다.

## 이어 붙이는 규칙 (뚝뚝 끊기지 않게)
- 이웃 큐는 `xfade`(기본 3초) 동안 **겹쳐서** 앞 곡은 사라지고 다음 곡은 들어온다(곡선 qsin). 큐 사이를 일부러 비우면 음악이 완전히 사라졌다가 다시 들어온다(막간·정적 연출).
- 영상 처음 2초 페이드인, 마지막 3초 페이드아웃.
- 음성이 나오면 음악이 자동으로 내려간다(사이드체인: 분위기 음악은 강하게, 아리아는 약하게). 아리아를 **대사 없는 장면**에 두면 음악이 온전히 들린다 — 대본에서 아리아 장면은 대사를 적게 한다.
- 큐 경계는 장면 경계(음성의 무음 한가운데)라 대사 중간에 음악이 바뀌지 않는다.

## 점검·보고
- 믹스는 소리를 **들어 볼 수 없으므로** 보고에 '음량 곡선을 측정으로 확인했다 / 직접 들어 보지는 못했다'를 구분해 쓴다. 보낼 때 큐 표(구간·종류·곡·출처·라이선스)를 한 줄씩 붙인다.
- 스크린샷 점검표에 BGM 항목은 없다(소리라서). 대신 `check` 통과와 `bgm_plan.json` 의 큐 표가 근거다.

## 오래된 녹음의 잡음 (자동)
1900~1950년대 녹음(78회전·LP)은 치직거림·클릭·럼블이 있다. `bgm_plan.json` 큐의 `restore` 칸이 이를 줄인다.
- 기본 `auto`: 녹음 연도(`year`, 없으면 제목·license·source 에 적힌 연도)가 **1960년 이전인 aria 는 자동으로 `strong`**, 그 밖(mood·최근 녹음)은 `none`. 그래서 아리아 큐에는 `"year": 1914` 처럼 녹음 연도를 적어 둔다.
- `strong` = 80Hz↓ 럼블 제거 + 클릭 제거(adeclick) + 스펙트럼 잡음 12dB 감소(afftdn) + 6.5kHz↑ 차단. 소리가 먹먹하면 `"restore": "light"`(럼블·클릭 + 7kHz↑ 차단), 처리를 끄려면 `"none"`.
- 선택 근거: 사용자가 1914·1911년 녹음 원본/light/strong 을 비교해 듣고 strong 을 골랐다(2026-12). 잡음이 줄었는지는 측정으로, 소리가 좋아졌는지는 귀로만 알 수 있으므로 보고에 "귀로 듣지 못함"을 적는다.
