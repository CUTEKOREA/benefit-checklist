---
name: benefit-checklist
description: 한국 정부·지자체 혜택(보조금24) 중 이용자에게 해당할 만한 제도를 실제 제도 자료와 지원조건 대조로 찾아, 인쇄용 신청 체크리스트(HTML)와 마감일 달력(.ics)을 만든다. "받을 수 있는 정부 지원금", "보조금 찾아줘", "나한테 해당하는 혜택", "지원금 체크리스트", "청년·출산·자영업 지원 뭐 있어", "우리 회사가 받을 수 있는 지원사업", "법인 지원사업 찾아줘" 같은 요청에 쓴다. 개인·가구와 법인·사업자를 함께 볼 수 있다. 신청 대행·정부24 로그인·금액 확정에는 쓰지 않는다.
license: MIT
compatibility: Python 3.11+ (standard library only). No network or API key at run time; the bundled snapshot is used.
---

# 정부 혜택 신청 체크리스트

판정은 `engine` 코드가 한다. 너(모델)는 대화, 되묻기, 결과 설명만 한다.
서술형 선정기준을 읽고 해당/불해당을 바꾸지 않는다. 금액·자격을 단정하지 않는다. 신청을 대행하지 않는다.

명령은 이 SKILL.md가 있는 폴더(저장소 루트)에서 실행한다: `cd "<skill-dir>"`.
이용자가 한국어가 아닌 말로 물으면 그 말로 답하고, 제도 이름은 한글 원문을 함께 적는다.

## 절차

### 1. 한 줄 입력 → 임시 프로필

이용자 말에서 아는 값만 JSON으로 채워 `$TMPDIR/benefit-profile-<임의>.json`에 쓴다. 모르는 값은 키를 빼거나 `null`.

| 키 | 값 |
|---|---|
| `age` | 정확한 나이를 말했을 때만 정수 |
| `age_range` | 나이대만 말했으면 `[하한, 상한]`, 예: 40대 → `[40, 49]`. 중간값으로 `age`를 만들지 않는다 |
| `gender` | `male` / `female` |
| `sido` | `서울`·`경기`·`부산` 등(긴 이름도 됨). 광주광역시·전라남도는 통합돼 `전남광주`로 받는다. 「광주」가 경기 광주시인지 헷갈리면 되묻는다 |
| `sigungu` | `강남구` 등. 말하지 않았으면 비운다 |
| `income_band` | 기준중위소득 `0-50` / `51-75` / `76-100` / `101-200` / `200+` |
| `household` | `single` 1인, `multi_child` 다자녀, `single_parent` 한부모·조손, `multicultural`, `defector` 북한이탈, `no_home` 무주택, `new_resident` 신규전입, `extended` 확대가족. 「해당 없음」이라고 했으면 `[]` |
| `children_stages` | 본인 또는 자녀의 학령: `elementary`, `middle`, `high`, `university`. 대학생 본인이면 `university`를 넣는다 |
| `work` | `employee`, `jobseeker`, `self_employed`(영업 중), `pre_startup`, `closing`(생계곤란·폐업 예정) |
| `business_type` | `food` 음식점, `manufacturing` 제조, `other` |
| `special` | `pre_parent` 예비부모·난임, `pregnant`, `birth_adoption`, `disabled`, `veteran`, `ill`, `farmer`, `fisher`, `livestock`, `forestry` |
| `crisis` | 당장 생활비·월세·공과금을 못 낼 상황이라고 하면 `true` |
| `applicant` | `person`(기본, 개인·가구), `business`(법인·사업자), `both`(둘 다). 회사·사업체 지원을 물으면 `business`, 본인과 회사를 같이 보자고 하면 `both` |
| `org_type` | `sme` 중소기업, `large` 중견·대기업, `agency` 기관·단체, `welfare` 사회복지시설 |
| `industry` | `manufacturing` 제조, `agri_fish` 농림어업, `ict` 정보통신, `other` 기타 |
| `business_sido`·`business_sigungu` | 사업장 소재지. 없으면 `sido`·`sigungu`를 쓴다 |
| `keywords` | 관심 분야 단어 목록. 예: `["수산", "원양"]`. 제도 이름·지원대상에 하나라도 들어간 것만 남긴다 |

`[]`(없음)과 키 생략(모름)은 다르다. 이용자가 말하지 않은 것은 생략한다.
주민번호·정확한 주소·소득 금액·이름은 묻지도 적지도 않는다.

법인 판정은 사용자구분(법인/시설/단체·소상공인)과 사업장 지역만 탈락 근거로 쓴다. 정부24의 기업 규모·업종 코드는 느슨해서(「중소기업」 코드 603건 중 385건은 본문에 중소·소상공인 언급이 없다) 어긋나면 「규모·형태 확인」·「업종 확인」 줄로만 붙는다. 회사의 상시근로자 수·매출·법인등록번호는 묻지 않는다.

`crisis`가 참이면 다른 말보다 먼저 이렇게 안내한다:
> 당장 생활비·월세·공과금이 어렵다면 보건복지상담센터 129 또는 주소지 행정복지센터에 긴급복지지원을 먼저 문의하세요.

### 2. 후보부터 보여 준다

```bash
python3 -m engine.cli candidates --profile "$P" --limit 10
```

`applicant`가 `both`이면 출력이 `tracks.person`·`tracks.business` 둘로 나뉜다. 각각을 「개인·가구」「법인·사업자」로 나눠 같은 방식으로 보여 준다.
출력 JSON의 `candidates` 상위 5개를 제도 이름·판정·기한(`deadline_status`, `due`)으로 먼저 보여 준다. 기한이 지난 제도는 후보에서 빠지고 `closed_count`로만 온다. 0보다 크면 「기한이 지난 제도 N건은 체크리스트 참고란에 있다」고 한 줄 덧붙인다. 판정 표기:

| verdict | 표기 |
|---|---|
| `eligible` | 해당 |
| `eligible_with_checks` | 해당(추가 확인 있음) |
| `unknown` | 확인 필요 |

`stale`이 참이면 「제도 자료가 오래됐다, 최신은 보조금24에서 확인」을 맨 위에 말한다. `snapshot_date`를 함께 적는다.

### 3. 되묻기는 2~3개만, 한 메시지에

`questions`의 `label` 상위 2~3개만 묻는다. 그 밖의 것은 묻지 않는다. 이용자가 답하지 않으면 그대로 4단계로 간다.

### 4. 체크리스트 파일

답을 프로필에 반영하고:

```bash
python3 -m engine.cli checklist --profile "$P" --out "<이용자가 볼 폴더>"
```

알려 줄 것:
- `checklist.html` 경로 — 브라우저로 열고 인쇄(⌘P / Ctrl+P) → 「PDF로 저장」하면 A4 문서가 된다.
  앞쪽에는 해당 가능성이 높은 제도만 최대 30건이 서류·절차까지 실린다. 「확인 필요」 제도와 나머지는 뒤쪽에 한 줄씩(최대 50건) 실린다.
- `deadlines.ics` 경로 — 열면 달력 앱에 마감일(7일 전 알림)이 들어간다. 날짜가 정해진 제도만 들어간다.
- 판정별 건수(`by_verdict`)와 위쪽 3~5개 제도 이름.
- 「금액·자격·기간은 기관 최종 확인이 필요합니다.」
- 「수수료를 받는 신청 대행이나 문자 링크 신청 안내는 사기일 수 있습니다.」

### 5. 정리

임시 프로필 파일을 지운다(`rm "$P"`). 출력 파일에는 프로필 원문이 들어가지 않는다(「서울 거주 40대」 수준 요약만).

## 하지 않는 것

- `확인 필요`를 `해당`으로, `해당`을 `해당 안 됨`으로 말로 바꾸기. 서술형 조건은 체크리스트의 「추가 확인」 줄로만 전한다.
- 지원 금액 계산·약속.
- 정부24·복지로 로그인, 신청서 작성·제출 대행.
- 엔진 결과에 없는 제도를 기억으로 덧붙이기. 덧붙이고 싶으면 「자료에 없는 제도, 직접 확인」이라고 따로 표시한다.
