[한국어](README.ko.md)

![benefit-checklist: Korean government benefits to a checklist you can print](docs/img/social-preview.png)

# benefit-checklist

Find Korean government benefits and turn them into a printable checklist and deadline calendar. No API key needed.

[![test](https://github.com/CUTEKOREA/benefit-checklist/actions/workflows/test.yml/badge.svg)](https://github.com/CUTEKOREA/benefit-checklist/actions/workflows/test.yml) ![License: MIT](https://img.shields.io/badge/license-MIT-green) ![Python 3.11+](https://img.shields.io/badge/python-3.11%2B-blue) ![No dependencies](https://img.shields.io/badge/dependencies-none-lightgrey)

![Printable benefits checklist](docs/img/checklist.png)

> **You:** I’m a single, 29-year-old woman in 서울 관악구 with no home. Which benefits should I check?
>
> **Skill:** What is your income band relative to 기준중위소득, and are you employed or looking for work?
>
> **Result, using the example profile’s answers:** Income at 51–75% of 기준중위소득; job seeker. **134 eligible_with_checks**, **297 unknown**, **10,459 ineligible**. Top items include 국민내일배움카드, 국민취업지원제도, and 버팀목전세자금대출.

Try it without installing anything into an agent:

```sh
git clone https://github.com/CUTEKOREA/benefit-checklist && cd benefit-checklist
python3 -m engine.cli checklist --profile examples/profile.json --out out/
open out/checklist.html   # Linux: xdg-open
```

The bundled example is `examples/profile.json`; its output is committed in `examples/`. Its recorded run time was **0.28 s** with `python3` on an M-series Mac.

## Baseline: korea-benefits-mcp

This project inherits the baseline’s approach: code-based verdicts, asking instead of guessing, and local privacy.

The comparison below uses the README of [RosieOh/korea-benefits-mcp](https://github.com/RosieOh/korea-benefits-mcp) as of 2026-12-10. “Not documented” means the feature was not described there.

| Area | korea-benefits-mcp | benefit-checklist |
|---|---|---|
| Interface | MCP server | Agent skill and direct CLI |
| Data | Same public-service benefits data | Bundled snapshot; users need no API key |
| User API key | Own data.go.kr key required | Not required |
| Verdicts | Code: `eligible` / `needs_info` / `ineligible` | Code: `eligible` / `eligible_with_checks` / `unknown` / `ineligible` |
| Missing information | Follow-up questions | Engine ranks questions by verdict impact; skill asks at most 2–3 |
| Region handling | Agency names, 227-district index, no guessing for shared names; handles 전남광주 | Agency names, full district names before province prefixes, no guessing for shared names; handles 전남광주 |
| Local data | SQLite | `data/snapshot.json.gz` |
| Deadlines | Upcoming-deadlines tool | `deadlines.ics` for parsed end dates |
| Printable checklist / calendar file | Not documented | `checklist.html` / `deadlines.ics` |

## Install

Requires **Python 3.11+**. Uses only the standard library; no dependencies.

### Claude Code

```sh
git clone https://github.com/CUTEKOREA/benefit-checklist ~/.claude/skills/benefit-checklist
```

### Codex

Clone the repository into `~/.codex/skills/benefit-checklist`.

### Direct CLI

Run from the repository directory with a profile in `p.json`:

```sh
python3 -m engine.cli candidates --profile p.json --limit 10
python3 -m engine.cli checklist --profile p.json --out out/
```

## How it works

**The model does not decide eligibility.** Code in `engine/` assigns the verdict.

| Verdict | Meaning |
|---|---|
| `eligible` | Matches the coded conditions |
| `eligible_with_checks` | Matches the coded conditions, with additional checks |
| `unknown` | Available information does not settle the verdict |
| `ineligible` | Does not match the coded conditions |

Text from 지원대상 and 선정기준 always accompanies the result as **추가 확인 (extra check)** lines. The code never upgrades or downgrades a verdict based on that prose.

Condition groups are OR lists. `JA0322` and `JA0410` (“해당사항없음”) mean a service also admits people with none of that group’s categories. Age bounds of `0` and `120` are open. Services limited to 법인/시설/단체 are excluded for individuals.

### Businesses

Set `"applicant": "business"` to judge for a company, or `"both"` to judge a person and their business together. The checklist then has two sections (개인·가구용 and 법인·사업자용); the calendar stays one file.

- A service is ruled out only by who may apply (individuals only, 소상공인 only) and by the business location.
- gov24's company size and industry codes are loose: **385** of the **603** services tagged 중소기업 mention neither 중소 nor 소상공인 in their target or criteria text. A code mismatch therefore adds a 「규모·형태 확인」 or 「업종 확인」 check and leaves the service `unknown` instead of rejecting it.
- gov24 has no code for mid-size or large firms (`large`). A service tagged only 중소기업 whose text mentions neither becomes `eligible_with_checks` with a 「규모 확인」 check.
- `keywords` narrows the search to a field. See `examples/profile.business.json` (deep-sea fishing and seafood, business in Seoul).

Age ranges are supported: “40대” becomes `[40,49]`. If a range crosses an eligibility limit, the engine asks for clarification. For missing information, it returns the questions that would change the most verdicts; the skill asks at most **2–3**.

### Region placement

The data has no region code. Each service is placed using its agency name:

- **7,162** district-level services, **2,076** province-level services, **1,645** national services, **7** placed by phone area code, **0** unplaced.
- Full district names take priority over province prefixes: 부산진구장학회 is placed in 부산 부산진구, not across 부산.
- Shared names such as 중구 and 동구 are not guessed.
- Central agencies and public institutions are national even when named after a city, such as 서울대학교병원.
- As a last resort, landline area codes in the contact field are used only when all codes agree: `02` → 서울. The province is then known but not the district, so these services come back as `unknown` with a region check line.
- 광주광역시 and 전라남도 appear only as 전남광주통합특별시 in the data and are treated as the single region 전남광주.

### Checklist and deadlines

`checklist.html` is printable on A4 and contains:

- An overview table.
- Up to **30** detailed cards with documents, extra checks, how to apply, and a link.
- Up to **50** one-line “worth a look” items.
- Up to **20** closed items for reference.

Deadline text is free-form. Only text containing **two dates with exactly one range marker** produces a due date; otherwise the deadline remains unknown.

`deadlines.ics` includes only services with a parsed end date, adds a **7-day** reminder, and uses RFC 5545 line folding.

If `crisis` is `true`, the first line points to **보건복지상담센터 129** and the local **행정복지센터** for emergency welfare.

## Profile keys

A missing key means **unknown**. `[]` means **none**.

| Key | Input |
|---|---|
| `age` | Age |
| `age_range` | Age range, such as `[40,49]` |
| `gender` | Gender |
| `sido` | Province-level region: `서울`, `경기`, `부산` … (long names accepted; 광주·전남 → `전남광주`) |
| `sigungu` | District-level region |
| `income_band` | `0-50` / `51-75` / `76-100` / `101-200` / `200+`, relative to 기준중위소득 |
| `household` | `single`, `multi_child`, `single_parent`, `multicultural`, `defector`, `no_home`, `new_resident`, `extended` |
| `children_stages` | `elementary`, `middle`, `high`, `university` — self or child |
| `work` | `employee`, `jobseeker`, `self_employed`, `pre_startup`, `closing` |
| `business_type` | Business type |
| `special` | `pre_parent`, `pregnant`, `birth_adoption`, `disabled`, `veteran`, `ill`, `farmer`, `fisher`, `livestock`, `forestry` |
| `crisis` | `true` triggers emergency-welfare guidance |
| `applicant` | `person` (default) / `business` / `both` |
| `org_type` | `sme`, `large`, `agency`, `welfare` |
| `industry` | `manufacturing`, `agri_fish`, `ict`, `other` |
| `business_sido`, `business_sigungu` | Business location; falls back to `sido`/`sigungu` |
| `keywords` | Field words; keeps only services whose name or target text contains one |

## Privacy

The profile file is temporary and deleted afterward. Output contains only a coarse summary, such as “서울 거주 20대.”

No 주민번호 (resident registration number), address, or name is requested.

The conversation itself goes to the AI provider you use.

## Limits

- Conditions found only in prose, such as a veterans-only car subsidy, can appear as `eligible_with_checks`. The prose line is the guard.
- 인천광역시남제물포구도시관리공단 is placed Incheon-wide, although its contact line says 남동구. This is a data oddity.
- The 전남광주 merge is inferred from agency labels in the data, not an official source.
- Amounts are not computed.
- Applications are not submitted on your behalf.
- The snapshot is refreshed weekly, so it can be up to a week old. If it is more than **14 days** old, the output warns and points to 보조금24.

## Data & license

Source: **행정안전부_대한민국 공공서비스(혜택) 정보** (Ministry of the Interior and Safety, Korea Public Service Benefits), [data.go.kr dataset 15113968](https://www.data.go.kr/data/15113968/openapi.do).

The portal lists the data as **이용허락범위 제한 없음** (no restrictions on permitted use) and **무료** (free).

- API base: `https://api.odcloud.kr/api/gov24/v3/`
- Endpoints: `serviceList`, `serviceDetail`, `supportConditions`
- Bundled snapshot: `data/snapshot.json.gz`, **2.6 MB gzip**
- Fetched: **2026-12-10**
- Services: **10,890**; all **10,890** have condition codes

Repository license: **MIT**. Copyright **CUTEKOREA**. The source data’s portal terms are stated above.

## Development

Run the **97 tests**:

```sh
python3 -m unittest discover -s tests -t .
```

CI runs on Python **3.11 / 3.12 / 3.13**.

GitHub Actions refreshes the snapshot weekly. Set the repository secret `GOV24_SERVICE_KEY` to enable refresh; the job skips refresh when the secret is absent. Users of the bundled snapshot need no API key.
