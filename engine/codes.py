"""gov24 supportConditions code table (docs/gov24-oas.json) -> Profile fields. The only place codes live.

Within a group, flagged codes list the eligible categories (OR); "해당사항없음" (NONE_CODES) adds
people with none of them, and a group with every code flagged has no constraint. Checked on the
2026-12-10 snapshot: 9,054 of 10,890 services flag both genders, 7,723 all five income bands.
Codes not listed here are ignored. Corporate codes (JA21xx/JA22xx) are a text check for a person
and the BUSINESS_GROUPS conditions for a business applicant.
"""

AGE_FROM = "JA0110"
AGE_TO = "JA0111"

# group name -> {code: (profile field, value)}
GROUPS: dict[str, dict[str, tuple[str, str]]] = {
    "gender": {"JA0101": ("gender", "male"), "JA0102": ("gender", "female")},
    "income": {
        "JA0201": ("income_band", "0-50"),
        "JA0202": ("income_band", "51-75"),
        "JA0203": ("income_band", "76-100"),
        "JA0204": ("income_band", "101-200"),
        "JA0205": ("income_band", "200+"),
    },
    "personal": {
        "JA0301": ("special", "pre_parent"),
        "JA0302": ("special", "pregnant"),
        "JA0303": ("special", "birth_adoption"),
        "JA0313": ("special", "farmer"),
        "JA0314": ("special", "fisher"),
        "JA0315": ("special", "livestock"),
        "JA0316": ("special", "forestry"),
        "JA0317": ("children_stages", "elementary"),
        "JA0318": ("children_stages", "middle"),
        "JA0319": ("children_stages", "high"),
        "JA0320": ("children_stages", "university"),
        "JA0326": ("work", "employee"),
        "JA0327": ("work", "jobseeker"),
        "JA0328": ("special", "disabled"),
        "JA0329": ("special", "veteran"),
        "JA0330": ("special", "ill"),
    },
    "household": {
        "JA0401": ("household", "multicultural"),
        "JA0402": ("household", "defector"),
        "JA0403": ("household", "single_parent"),
        "JA0404": ("household", "single"),
        "JA0411": ("household", "multi_child"),
        "JA0412": ("household", "no_home"),
        "JA0413": ("household", "new_resident"),
        "JA0414": ("household", "extended"),
    },
    "business": {
        "JA1101": ("work", "pre_startup"),
        "JA1102": ("work", "self_employed"),
        "JA1103": ("work", "closing"),
    },
    "business_type": {
        "JA1201": ("business_type", "food"),
        "JA1202": ("business_type", "manufacturing"),
        "JA1299": ("business_type", "other"),
    },
}

CORPORATE_CODES = {"JA2101": "중소기업", "JA2102": "사회복지시설", "JA2103": "기관/단체",
                   "JA2201": "제조업", "JA2202": "농업,임업 및 어업", "JA2203": "정보통신업", "JA2299": "기타업종"}

# Business applicant (profile applicant "business"/"both"). gov24 has no 중견·대기업 code: "large" matches
# no org code, so a service limited to 중소기업 fails for it and an unconstrained one stays open.
BUSINESS_GROUPS: dict[str, dict[str, tuple[str, str]]] = {
    "org_type": {"JA2101": ("org_type", "sme"), "JA2102": ("org_type", "welfare"), "JA2103": ("org_type", "agency")},
    "industry": {"JA2201": ("industry", "manufacturing"), "JA2202": ("industry", "agri_fish"),
                 "JA2203": ("industry", "ict"), "JA2299": ("industry", "other")},
}
BUSINESS_VALUES = {"org_type": {"sme", "large", "welfare", "agency"},
                   "industry": {"manufacturing", "agri_fish", "ict", "other"}}

# "해당사항없음": also open to people who have none of the group's categories.
NONE_CODES = {"personal": "JA0322", "household": "JA0410"}
IGNORED = set(NONE_CODES.values())

CONDITION_MAP: dict[str, tuple[str, str]] = {c: fv for g in GROUPS.values() for c, fv in g.items()}

FIELD_LABELS = {
    "age": "나이", "sido": "사는 시·도", "sigungu": "사는 시·군·구", "gender": "성별",
    "income_band": "가구 소득(기준중위소득 구간)", "household": "가구 형태(1인·다자녀·한부모·무주택 등)",
    "children_stages": "본인 또는 자녀의 학령(초·중·고·대학)", "work": "일 상태(직장·구직·자영업·창업 준비·폐업)",
    "special": "해당 사항(임신·출산·장애·보훈·농어업 등)", "business_type": "사업 업종",
    "org_type": "사업체 형태(중소기업·중견/대기업·기관/단체·사회복지시설)",
    "industry": "사업체 업종(제조·농림어업·정보통신·기타)",
    "business_sido": "사업장 시·도", "business_sigungu": "사업장 시·군·구",
}

VALID_VALUES: dict[str, set[str]] = {}
for _c, (_f, _v) in CONDITION_MAP.items():
    VALID_VALUES.setdefault(_f, set()).add(_v)


def flagged(value) -> bool:
    """Condition cells are 'Y'-style flags; treat empty/None/'N' as not set."""
    if value is None:
        return False
    s = str(value).strip().upper()
    return s not in ("", "N", "0", "NULL", "NONE", "FALSE")
