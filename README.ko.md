[English](README.md)

![benefit-checklist: 한국 정부 혜택을 인쇄용 체크리스트로](docs/img/social-preview.png)

# benefit-checklist

한국 정부 혜택을 찾아 인쇄용 체크리스트와 마감 캘린더로 정리합니다. API 키 없이 바로 씁니다.

[![test](https://github.com/CUTEKOREA/benefit-checklist/actions/workflows/test.yml/badge.svg)](https://github.com/CUTEKOREA/benefit-checklist/actions/workflows/test.yml) ![License: MIT](https://img.shields.io/badge/license-MIT-green) ![Python 3.11+](https://img.shields.io/badge/python-3.11%2B-blue) ![No dependencies](https://img.shields.io/badge/dependencies-none-lightgrey)

![인쇄용 혜택 체크리스트](docs/img/checklist.png)

> **이용자:** 서울 관악구에 사는 29세 여성이고, 미혼·무주택입니다. 어떤 혜택을 확인하면 될까요?
>
> **스킬:** 기준중위소득 대비 소득 구간은 어디인가요? 현재 일하고 있나요, 구직 중인가요?
>
> **예제 프로필의 답변을 적용한 결과:** 기준중위소득 51–75%, 구직 중. **추가 확인 대상 134건**, **정보 부족 297건**, **조건 불일치 10,459건**입니다. 상위 항목은 국민내일배움카드, 국민취업지원제도, 버팀목전세자금대출입니다.

에이전트에 설치하지 않고 바로 돌려 볼 수 있습니다.

```sh
git clone https://github.com/CUTEKOREA/benefit-checklist && cd benefit-checklist
python3 -m engine.cli checklist --profile examples/profile.json --out out/
open out/checklist.html   # 리눅스: xdg-open
```

포함된 예제는 `examples/profile.json`이고 결과물도 `examples/`에 있습니다. 기록된 실행 시간은 M-series Mac의 `python3` 기준 **0.28초**입니다.

## 비교 대상: korea-benefits-mcp

이 프로젝트는 baseline의 접근을 계승합니다. 코드로 판정하고, 추측 대신 되묻고, 개인정보를 로컬에서 처리합니다.

아래 비교는 **2026-12-10** 기준 [RosieOh/korea-benefits-mcp](https://github.com/RosieOh/korea-benefits-mcp)의 README를 근거로 합니다. ‘기재 없음’은 해당 README에 기능 설명이 없다는 뜻입니다.

| 항목 | korea-benefits-mcp | benefit-checklist |
|---|---|---|
| 인터페이스 | MCP 서버 | 에이전트 스킬과 직접 실행 CLI |
| 데이터 | 같은 공공서비스 혜택 데이터 | 스냅샷 포함, 이용자 API 키 불필요 |
| 이용자 API 키 | 본인의 data.go.kr 키 필요 | 불필요 |
| 판정 | 코드: `eligible` / `needs_info` / `ineligible` | 코드: `eligible` / `eligible_with_checks` / `unknown` / `ineligible` |
| 정보 부족 | 후속 질문 | 엔진이 판정에 미치는 영향으로 질문 정렬, 스킬은 최대 2–3개 질문 |
| 지역 처리 | 기관명, 227개 시·군·구 인덱스, 동명 지역 추측 금지, 전남광주 처리 | 기관명, 시·도 접두어보다 전체 시·군·구명 우선, 동명 지역 추측 금지, 전남광주 처리 |
| 로컬 데이터 | SQLite | `data/snapshot.json.gz` |
| 마감 | 다가오는 마감 조회 도구 | 종료일을 파싱한 항목의 `deadlines.ics` |
| 인쇄용 체크리스트 / 캘린더 파일 | 기재 없음 | `checklist.html` / `deadlines.ics` |

## 설치

**Python 3.11+**가 필요합니다. 표준 라이브러리만 사용하며 따로 설치할 의존성은 없습니다.

### Claude Code

```sh
git clone https://github.com/CUTEKOREA/benefit-checklist ~/.claude/skills/benefit-checklist
```

### Codex

저장소를 `~/.codex/skills/benefit-checklist`에 복제합니다.

### CLI 직접 실행

저장소 디렉터리에서 `p.json` 프로필로 실행합니다.

```sh
python3 -m engine.cli candidates --profile p.json --limit 10
python3 -m engine.cli checklist --profile p.json --out out/
```

## 동작 방식

**모델은 판정하지 않습니다.** `engine/`의 코드가 판정을 내립니다.

| 판정 | 의미 |
|---|---|
| `eligible` | 코드화된 조건 충족 |
| `eligible_with_checks` | 코드화된 조건 충족, 추가 확인 필요 |
| `unknown` | 주어진 정보로 판정 확정 불가 |
| `ineligible` | 코드화된 조건과 불일치 |

지원대상·선정기준의 서술문은 항상 **추가 확인** 문구로 결과에 붙습니다. 코드는 이 서술문을 근거로 판정을 올리거나 내리지 않습니다.

조건 그룹은 OR 목록입니다. `JA0322`와 `JA0410`의 “해당사항없음”은 해당 그룹의 범주에 속하지 않는 사람도 받는다는 뜻입니다. 연령 경계값 `0`과 `120`은 열린 경계로 봅니다. 법인/시설/단체만을 위한 서비스는 개인 대상에서 제외합니다.

### 법인·사업자

프로필에 `"applicant": "business"`를 넣으면 법인·사업자 기준으로, `"both"`를 넣으면 개인과 법인을 함께 판정합니다. 체크리스트는 「개인·가구용」과 「법인·사업자용」 두 절로 나뉘고, 마감 달력은 한 파일로 합칩니다.

- 탈락 근거는 사용자구분(개인 전용, 소상공인 전용)과 사업장 지역뿐입니다.
- 정부24의 기업 규모·업종 코드는 느슨합니다. 「중소기업」 코드가 붙은 **603건** 중 **385건**은 지원대상·선정기준에 ‘중소’도 ‘소상공인’도 나오지 않습니다. 그래서 코드가 어긋나면 탈락시키지 않고 「규모·형태 확인」·「업종 확인」 줄을 붙여 `unknown`으로 둡니다.
- 중견·대기업(`large`)은 정부24에 별도 코드가 없습니다. 「중소기업」 코드만 있고 본문에 중소·소상공인 언급이 없으면 `eligible_with_checks`와 「규모 확인」 줄로 둡니다.
- `keywords`로 관심 분야를 좁힐 수 있습니다. 예제는 `examples/profile.business.json`(원양·수산, 서울 사업장)입니다.

연령 범위도 받습니다. “40대”는 `[40,49]`로 처리하며, 범위가 자격 경계를 가로지르면 되묻습니다. 정보가 부족하면 엔진이 가장 많은 판정을 바꿀 질문을 반환하고, 스킬은 최대 **2–3개**를 묻습니다.

### 지역 배치

데이터에 지역 코드가 없어 기관명으로 서비스를 배치합니다.

- 시·군·구 **7,162건**, 시·도 **2,076건**, 전국 **1,645건**, 전화 지역번호로 배치 **7건**, 미배치 **0건**입니다.
- 시·도 접두어보다 전체 시·군·구명을 우선합니다. 부산진구장학회는 부산 전체가 아닌 부산 부산진구에 배치합니다.
- 중구·동구처럼 여러 시·도에 있는 이름은 추측하지 않습니다.
- 중앙기관과 공공기관은 서울대학교병원처럼 도시명이 들어가도 전국에 배치합니다.
- 마지막 수단으로 연락처의 유선전화 지역번호를 사용합니다. 모든 번호가 일치할 때만 적용합니다. `02` → 서울. 이때는 시·도만 알고 시·군·구는 모르므로 `unknown`으로 두고 「지역 확인」 줄을 붙입니다.
- 데이터에서 광주광역시와 전라남도는 전남광주통합특별시로만 나타나므로, 하나의 지역인 전남광주로 묶습니다.

### 체크리스트와 마감

`checklist.html`은 A4 인쇄용이며 다음 내용이 들어갑니다.

- 전체 개요 표.
- 서류·추가 확인·신청 방법·링크가 있는 상세 카드 최대 **30개**.
- 한 줄로 정리한 ‘살펴볼 항목’ 최대 **50개**.
- 참고용 마감 항목 최대 **20개**.

마감 문구는 자유 형식입니다. **날짜 두 개와 범위 표시 하나**가 있을 때만 종료일을 만듭니다. 그 외에는 마감을 미확인으로 남깁니다.

`deadlines.ics`에는 종료일을 파싱한 서비스만 넣습니다. **7일 전** 알림과 RFC 5545 줄 접기를 적용합니다.

`crisis`가 `true`이면 첫 줄에서 **보건복지상담센터 129**와 지역 **행정복지센터**의 긴급복지를 안내합니다.

## 프로필 키

키가 없으면 **미확인**, `[]`이면 **해당 없음**입니다.

| 키 | 입력 |
|---|---|
| `age` | 나이 |
| `age_range` | 연령 범위. 예: `[40,49]` |
| `gender` | 성별 |
| `sido` | 시·도: `서울`, `경기`, `부산` … (긴 이름도 됨. 광주·전남은 `전남광주`) |
| `sigungu` | 시·군·구 |
| `income_band` | 기준중위소득 대비 `0-50` / `51-75` / `76-100` / `101-200` / `200+` |
| `household` | `single`, `multi_child`, `single_parent`, `multicultural`, `defector`, `no_home`, `new_resident`, `extended` |
| `children_stages` | `elementary`, `middle`, `high`, `university` — 본인 또는 자녀 |
| `work` | `employee`, `jobseeker`, `self_employed`, `pre_startup`, `closing` |
| `business_type` | 사업 유형 |
| `special` | `pre_parent`, `pregnant`, `birth_adoption`, `disabled`, `veteran`, `ill`, `farmer`, `fisher`, `livestock`, `forestry` |
| `crisis` | `true`이면 긴급복지 안내 |
| `applicant` | `person`(기본) / `business` / `both` |
| `org_type` | `sme`, `large`, `agency`, `welfare` |
| `industry` | `manufacturing`, `agri_fish`, `ict`, `other` |
| `business_sido`, `business_sigungu` | 사업장 소재지. 없으면 `sido`·`sigungu` 사용 |
| `keywords` | 관심 분야 단어 목록. 제도 이름·지원대상에 하나라도 있는 것만 남김 |

## 개인정보

프로필 파일은 임시로 만들고 사용 후 삭제합니다. 출력에는 “서울 거주 20대”처럼 대략적인 요약만 담습니다.

주민번호·주소·이름은 묻지 않습니다.

대화 자체는 이용자가 사용하는 AI 제공업체로 전송됩니다.

## 한계

- 보훈 대상자 전용 자동차 지원처럼 서술문에만 있는 조건은 `eligible_with_checks`로 표시될 수 있습니다. 서술문이 확인 장치입니다.
- 인천광역시남제물포구도시관리공단은 인천 전체에 배치됩니다. 연락처에는 남동구로 나오는 데이터 이상이 있습니다.
- 전남광주 통합 처리는 데이터의 기관명에서 추론한 것이며 공식 출처에 근거하지 않습니다.
- 금액을 계산하지 않습니다.
- 이용자를 대신해 신청하지 않습니다.
- 스냅샷은 매주 갱신하므로 최대 일주일 전 자료일 수 있습니다. **14일**이 넘으면 결과에 경고를 띄우고 보조금24 확인을 안내합니다.

## 데이터와 라이선스

출처: **행정안전부_대한민국 공공서비스(혜택) 정보** (Ministry of the Interior and Safety, Korea Public Service Benefits), [data.go.kr 데이터셋 15113968](https://www.data.go.kr/data/15113968/openapi.do).

포털에는 **이용허락범위 제한 없음**, **무료**로 표시되어 있습니다.

- API 기본 주소: `https://api.odcloud.kr/api/gov24/v3/`
- 엔드포인트: `serviceList`, `serviceDetail`, `supportConditions`
- 포함된 스냅샷: `data/snapshot.json.gz`, **2.6 MB gzip**
- 수집일: **2026-12-10**
- 서비스 **10,890건**, 전부 조건 코드 보유

저장소 라이선스는 **MIT**, 저작권자는 **CUTEKOREA**입니다. 원천 데이터의 포털 이용조건은 위에 따로 표시했습니다.

## 개발

테스트 **97개**를 실행합니다.

```sh
python3 -m unittest discover -s tests -t .
```

CI는 Python **3.11 / 3.12 / 3.13**에서 실행합니다.

GitHub Actions가 매주 스냅샷을 갱신합니다. 저장소 시크릿 `GOV24_SERVICE_KEY`를 설정해야 갱신하며, 없으면 건너뜁니다. 포함된 스냅샷을 쓰는 이용자는 API 키가 필요하지 않습니다.
