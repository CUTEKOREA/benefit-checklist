"""Deterministic eligibility matching. The model never decides a verdict; this does."""
from __future__ import annotations

import json
import re
from collections import Counter
from dataclasses import replace
from pathlib import Path
from dataclasses import dataclass, field
from typing import Literal

from .codes import (AGE_FROM, AGE_TO, BUSINESS_GROUPS, CONDITION_MAP, CORPORATE_CODES, GROUPS, IGNORED, NONE_CODES,
                    flagged)
from .profile import _SIDO_LOOKUP, SIDO, Profile, normalize_sido

FIELD_GROUP_LABEL = {"personal": "개인 해당 사항", "household": "가구 형태"}
Verdict = Literal["eligible", "eligible_with_checks", "unknown", "ineligible"]
VERDICT_ORDER = {"eligible": 0, "eligible_with_checks": 1, "unknown": 2, "ineligible": 3}
_EMPTY_TEXT = {"", "-", "없음", "해당없음", "해당 없음"}


@dataclass
class Judgement:
    service_id: str
    verdict: Verdict
    matched: list[str] = field(default_factory=list)
    missing_fields: list[str] = field(default_factory=list)
    failed: list[str] = field(default_factory=list)
    text_checks: list[str] = field(default_factory=list)


def _text(record: dict, key: str) -> str:
    for slot in ("detail", "list"):
        v = (record.get(slot) or {}).get(key)
        if v and str(v).strip() not in _EMPTY_TEXT:
            return str(v).strip()
    return ""


def _same_text(a: str, b: str) -> bool:
    na, nb = re.sub(r"\s+", "", a), re.sub(r"\s+", "", b)
    return na in nb or nb in na


def _int(v) -> int | None:
    try:
        return int(str(v).strip())
    except (TypeError, ValueError):
        return None


def _region_of(record: dict) -> tuple[str | None, str | None] | None:
    """(sido, sigungu) for a local-government service, None for a national one."""
    lst = record.get("list") or {}
    kind = str(lst.get("소관기관유형") or "")
    name = str(lst.get("소관기관명") or "").strip()
    if kind in ("중앙행정기관", "공공기관"):
        return None  # national bodies even when named after a city (서울대학교병원, 인천국제공항공사)
    name = _LEGAL_PREFIX.sub("", name)  # "(재)부산문화재단" -> "부산문화재단"
    if name in _AGENCY_OVERRIDE:
        return _AGENCY_OVERRIDE[name]
    tokens = name.split()
    sido = normalize_sido(tokens[0]) if tokens else None
    if sido is None:
        # A full sigungu name wins over a sido prefix: "부산진구장학회" is 부산진구, not all of 부산.
        full = [h for h in _sigungu_matches(name, full_only=True) if len(h[1]) == 1]
        if full:
            return (full[0][1][0], full[0][0])
    if sido is None:
        # Names like "서울특별시강남구" or "부산시" without the canonical form.
        for short, longs in SIDO.items():
            bare = () if short in _AMBIGUOUS_SHORT else (short,)
            for prefix in sorted(longs + (short + "시", short + "도") + bare, key=len, reverse=True):
                if name.startswith(prefix):
                    sido, tokens = short, [prefix, name[len(prefix):]] if name[len(prefix):] else [prefix]
                    break
            if sido:
                break
    if sido is None:
        placed = _by_sigungu(name)
        if placed:
            return placed
    if sido is None:
        # Only agencies we can tell are national count as nationwide; anything else is never shown
        # to a user in an unknown region (shortcut: verify kind values against the real snapshot).
        if any(w in kind for w in ("중앙", "행정기관", "공공기관")) and not any(w in kind for w in ("지방", "지자체")):
            return None
        sido = _sido_by_phone(lst.get("전화문의"))
        return (sido, PHONE_ONLY) if sido else (None, None)
    rest = "".join(tokens[1:])
    # Only a known sigungu of that sido counts; "부산교통공사" is sido-wide, not district "교통공사".
    return (sido, _sigungu_prefix(rest, sido) if rest else None)


_LEGAL_PREFIX = re.compile(r"^(?:\((?:재|주|사)\)|재단법인|사단법인|농업회사법인)\s*")
# sigungu -> sido(s), taken from 시군구 agencies in the 2026-12-10 snapshot.
# shortcut: static table, regenerate if districts are reorganised.
_SIGUNGU: dict[str, list[str]] = json.loads((Path(__file__).with_name("sigungu.json")).read_text(encoding="utf-8"))
# Bare short names that are also common proper nouns (세종문화회관 is in 서울).
_AMBIGUOUS_SHORT = {"세종"}
_SIDO_SHORT = set(_SIDO_LOOKUP)
# Names that read as another region; checked against the agency's own contact line.
_AGENCY_OVERRIDE = {"광주도시관리공사": ("경기", "광주시")}  # 경기 광주시 ("광주시 희망콜팀"), not 광주광역시
PHONE_ONLY = ""  # sigungu marker: sido known from the phone only, district scope unknown
_AREA_CODE = {"02": "서울", "031": "경기", "032": "인천", "033": "강원", "041": "충남", "042": "대전",
              "043": "충북", "044": "세종", "051": "부산", "052": "울산", "053": "대구", "054": "경북",
              "055": "경남", "061": "전남광주", "062": "전남광주", "063": "전북", "064": "제주"}


def _sido_by_phone(phone) -> str | None:
    """Last resort for agencies the name can't place: the sido of their landline area codes, if all agree."""
    sidos = {_AREA_CODE[c] for c in re.findall(r"(?<!\d)(02|0[3-6]\d)-?\d{3,4}-?\d{4}(?!\d)", str(phone or ""))
             if c in _AREA_CODE}
    return sidos.pop() if len(sidos) == 1 else None  # a stem equal to any sido name (e.g. 광주) is ambiguous


def _sigungu_matches(name: str, sido: str | None = None, full_only: bool = False) -> list[tuple[str, list[str]]]:
    """Sigungu (or its stem, e.g. 고양 for 고양시) that `name` starts with, longest first."""
    hits = []
    for sg, sidos in _SIGUNGU.items():
        if sido and sido not in sidos:
            continue
        stem = sg[:-1]
        if name.startswith(sg) or (not full_only and len(stem) >= 2 and stem not in _SIDO_SHORT
                                   and name.startswith(stem)):
            hits.append((sg, sidos))
    return sorted(hits, key=lambda h: -len(h[0]))


def _sigungu_prefix(rest: str, sido: str) -> str | None:
    hits = _sigungu_matches(rest, sido)
    return hits[0][0] if hits else None


def _by_sigungu(name: str) -> tuple[str, str] | None:
    """Place agencies like "용산구시설관리공단" or "고양산업진흥원" by a unique sigungu."""
    hits = _sigungu_matches(name)
    if not hits or len(hits[0][1]) != 1:
        return None  # 중구·동구 etc. exist in several sido
    return (hits[0][1][0], hits[0][0])


def in_region(record: dict, profile: Profile) -> bool | None:
    """True/False, or None when the profile has no sido yet and the service is local."""
    region = _region_of(record)
    if region is None:
        return True
    sido, sigungu = region
    if sido is None:
        return False  # can't place it; never show another region's service
    if profile.sido is None:
        return None
    if sido != profile.sido:
        return False
    if not sigungu:  # sido-wide, or PHONE_ONLY (judge flags that one)
        return True
    if profile.sigungu is None:
        return False  # spec: without sigungu, only the sido's own services
    return sigungu.replace(" ", "") == profile.sigungu.replace(" ", "")


def _group_status(gname: str, codes: dict[str, tuple[str, str]], cond: dict, profile: Profile):
    """Returns (status, field_names, labels) for one OR-group, or None if the group doesn't constrain."""
    hits = [(c, f, v) for c, (f, v) in codes.items() if flagged(cond.get(c))]
    none_code = NONE_CODES.get(gname)
    none_ok = bool(none_code) and flagged(cond.get(none_code))
    if not hits and not none_ok:
        return None
    if len(hits) == len(codes) and (none_code is None or none_ok):
        return None  # every category (and "none of these") flagged: open to everyone
    labels = [c for c, _, _ in hits]
    if any(_has(profile, f, v) for _, f, v in hits):
        return "match", [], labels
    # Fields that decide the outcome: the flagged ones, plus every field when "none of these" is allowed.
    relevant = {f for f, _ in codes.values()} if none_ok else {f for _, f, _ in hits}
    unknown = sorted(f for f in relevant if getattr(profile, f) is None)
    if unknown:
        return "unknown", unknown, labels
    if none_ok and not any(_has(profile, f, v) for f, v in codes.values()):
        return "match", [], labels + [none_code]
    if none_ok:
        return "mixed", [], labels  # has only unflagged categories; "해당사항없음" may or may not cover that
    return "fail", [], labels


def _has(profile: Profile, f: str, v: str) -> bool:
    pv = getattr(profile, f)
    return pv is not None and ((v in pv) if isinstance(pv, set) else (pv == v))


def judge(record: dict, profile: Profile) -> Judgement:
    lst = record.get("list") or {}
    j = Judgement(service_id=str(lst.get("서비스ID") or ""), verdict="unknown")
    criteria = _text(record, "선정기준")

    if str(lst.get("사용자구분") or "").strip() == "법인/시설/단체":
        j.verdict, j.failed = "ineligible", ["법인·시설·단체 전용"]  # 702 services in the 12-10 snapshot
        return j

    region = in_region(record, profile)
    if region is False:
        j.verdict, j.failed = "ineligible", ["지역"]
        return j
    if region is None:
        j.missing_fields.append("sido")
    placed = _region_of(record)
    region_unsure = bool(placed) and placed[1] == PHONE_ONLY
    if region_unsure:
        j.text_checks.append(f"지역 확인: 기관 소재지({placed[0]})만 확인됨, 시·군·구 한정 사업일 수 있음")

    cond = record.get("conditions")
    used = 0
    unresolved = False
    if cond:
        lo, hi = _int(cond.get(AGE_FROM)), _int(cond.get(AGE_TO))
        if lo == 0 and hi == 0:
            lo = hi = None
        if hi in (0, 120):
            hi = None  # 120 is the API's "no upper limit"
        if lo == 0:
            lo = None
        if lo is not None or hi is not None:
            used += 1
            label = f"나이 {lo if lo is not None else ''}~{hi if hi is not None else ''}세"
            a_lo, a_hi = ((profile.age, profile.age) if profile.age is not None
                          else profile.age_range if profile.age_range else (None, None))
            if a_lo is None:
                j.missing_fields.append("age")
            elif (lo is not None and a_hi < lo) or (hi is not None and a_lo > hi):
                j.failed.append(label)
            elif (lo is None or a_lo >= lo) and (hi is None or a_hi <= hi):
                j.matched.append(label)
            else:
                j.missing_fields.append("age")  # age band straddles the limit
        for gname, codes in GROUPS.items():
            res = _group_status(gname, codes, cond, profile)
            if res is None:
                continue
            used += 1
            status, missing, labels = res
            if status == "match":
                j.matched.append(gname)
            elif status == "fail":
                j.failed.append(gname)
            elif status == "mixed":
                unresolved = True
                j.text_checks.append(f"대상 확인: {FIELD_GROUP_LABEL.get(gname, gname)} 중 해당 범주가 제도 대상에 없음")
            else:
                j.missing_fields.extend(missing)
        known = set(CONDITION_MAP) | set(CORPORATE_CODES) | IGNORED | {AGE_FROM, AGE_TO}
        unmapped = sorted(k for k, v in cond.items() if k.startswith("JA") and k not in known and flagged(v))
        if unmapped:
            unresolved = True
            j.text_checks.append("해석하지 못한 조건 코드: " + ", ".join(unmapped))
        corp = [name for c, name in CORPORATE_CODES.items() if flagged(cond.get(c))]
        if corp:
            j.text_checks.append("법인·단체 대상 조건: " + ", ".join(corp))

    j.missing_fields = sorted(set(j.missing_fields))
    # Prose conditions always travel with the result as checks; codes never cover them.
    prose = [t for t in (_text(record, "지원대상"), criteria) if t]
    if len(prose) == 2 and _same_text(*prose):
        prose = [max(prose, key=lambda t: len(re.sub(r"\s+", "", t)))]  # many services repeat 지원대상 in 선정기준
    if j.failed:
        j.verdict = "ineligible"
        return j
    j.text_checks.extend(prose)
    if used == 0 or j.missing_fields or unresolved or region_unsure or any(t.startswith("법인·단체") for t in j.text_checks):
        j.verdict = "unknown"  # no coded basis, or something coded is still open
    elif prose:
        j.verdict = "eligible_with_checks"
    else:
        j.verdict = "eligible"
    return j


def _prose(record: dict) -> list[str]:
    prose = [t for t in (_text(record, "지원대상"), _text(record, "선정기준")) if t]
    if len(prose) == 2 and _same_text(*prose):
        prose = [max(prose, key=lambda t: len(re.sub(r"\s+", "", t)))]
    return prose


def judge_business(record: dict, profile: Profile) -> Judgement:
    """Same verdicts as judge(), for a business applicant: who may apply (사용자구분), where the
    business is, and the corporate codes. Personal codes (age, income, household) are not used."""
    lst = record.get("list") or {}
    j = Judgement(service_id=str(lst.get("서비스ID") or ""), verdict="unknown")
    users = str(lst.get("사용자구분") or "")
    small = "소상공인" in users and "법인/시설/단체" not in users
    if "법인/시설/단체" not in users and not small:
        j.verdict, j.failed = "ineligible", ["개인·가구 대상"]
        return j
    if small:
        if profile.org_type in ("large", "welfare", "agency"):
            j.verdict, j.failed = "ineligible", ["소상공인 대상"]
            return j
        j.text_checks.append("소상공인 대상: 업종별 상시근로자 수·매출 기준 확인")
    # Any business location given replaces the residence district; only the sido falls back.
    own_site = profile.business_sido or profile.business_sigungu
    site = replace(profile, sido=profile.business_sido or profile.sido,
                   sigungu=profile.business_sigungu if own_site else profile.sigungu)
    region = in_region(record, site)
    if region is False:
        j.verdict, j.failed = "ineligible", ["지역"]
        return j
    if region is None:
        j.missing_fields.append("business_sido")
    placed = _region_of(record)
    if placed and placed[1] == PHONE_ONLY:
        j.text_checks.append(f"지역 확인: 기관 소재지({placed[0]})만 확인됨, 시·군·구 한정 사업일 수 있음")
    used, soft = 0, False
    cond = record.get("conditions") or {}
    prose = _prose(record)
    for gname, codes in BUSINESS_GROUPS.items():
        res = _group_status(gname, codes, cond, profile)
        if res is None:
            continue
        used += 1
        status, missing, labels = res
        if status == "match":
            j.matched.append(gname)
        elif status == "unknown":
            j.missing_fields.extend(missing)
        elif gname == "org_type" and profile.org_type == "large" and "JA2101" in labels:
            # gov24 tags most company programmes 중소기업: 385 of 603 never say 중소 in their text (12-09).
            j.text_checks.append("규모 확인: 정부24 분류는 「중소기업」, 중견·대기업 신청 가능 여부는 공고 확인")
            soft = soft or any(w in " ".join(prose) for w in ("중소", "소상공인"))
        else:
            # Corporate tags are loose (수산식품 수출 바우처 is tagged 기관/단체 only, 합작수산물 관세 감면
            # 기타업종), so a mismatch is a check to make, never a rejection.
            kind = "업종" if gname == "industry" else "규모·형태"
            j.text_checks.append(f"{kind} 확인: 정부24 분류는 " + ", ".join(CORPORATE_CODES[c] for c in labels))
            soft = True
    j.missing_fields = sorted(set(j.missing_fields))
    if j.failed:
        j.verdict = "ineligible"
        return j
    j.text_checks.extend(prose)
    if used == 0 or j.missing_fields or soft or small or (placed and placed[1] == PHONE_ONLY):
        j.verdict = "unknown"
    elif j.text_checks:  # prose or a 규모 확인 line still to check
        j.verdict = "eligible_with_checks"
    else:
        j.verdict = "eligible"
    return j


def rank_questions(judgements: list[Judgement], limit: int = 3) -> list[str]:
    """Fields that would settle the most 'unknown' verdicts, most frequent first."""
    c = Counter(f for j in judgements if j.verdict == "unknown" for f in j.missing_fields)
    return [f for f, _ in sorted(c.items(), key=lambda kv: (-kv[1], kv[0]))[:limit]]
