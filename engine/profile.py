"""User profile. None means 'not told yet' (asked later); an empty set means 'none of these'."""
from __future__ import annotations

from dataclasses import dataclass, fields

from .codes import VALID_VALUES

SIDO = {
    "서울": ("서울특별시", "서울시"), "부산": ("부산광역시",), "대구": ("대구광역시",), "인천": ("인천광역시",),
    "대전": ("대전광역시",), "울산": ("울산광역시",), "세종": ("세종특별자치시", "세종시"),
    "경기": ("경기도",), "강원": ("강원특별자치도", "강원도"), "충북": ("충청북도",), "충남": ("충청남도",),
    "전북": ("전북특별자치도", "전라북도"), "경북": ("경상북도",), "경남": ("경상남도",),
    "제주": ("제주특별자치도", "제주도"),
    # 광주광역시·전라남도 appear only as the merged 전남광주통합특별시 in the 2026-12-10 snapshot.
    "전남광주": ("전남광주통합특별시", "광주광역시", "전라남도", "광주", "전남"),
}
_SIDO_LOOKUP = {short: short for short in SIDO} | {long: short for short, longs in SIDO.items() for long in longs}


def normalize_sido(name: str | None) -> str | None:
    if not name:
        return None
    return _SIDO_LOOKUP.get(name.strip())


SET_FIELDS = ("household", "children_stages", "work", "special")


@dataclass
class Profile:
    age: int | None = None
    age_range: tuple[int, int] | None = None  # e.g. "40대" -> (40, 49)
    gender: str | None = None
    sido: str | None = None
    sigungu: str | None = None
    income_band: str | None = None
    household: set[str] | None = None
    children_stages: set[str] | None = None
    work: set[str] | None = None
    special: set[str] | None = None
    business_type: str | None = None
    crisis: bool = False

    @classmethod
    def from_dict(cls, d: dict) -> "Profile":
        known = {f.name for f in fields(cls)}
        unknown = set(d) - known
        if unknown:
            raise ValueError(f"unknown profile keys: {sorted(unknown)}")  # key names only, not values
        p = cls()
        for k, v in d.items():
            if v is None:
                continue
            if k == "age":
                if not isinstance(v, int) or not 0 <= v <= 120:
                    raise ValueError("invalid age")
                p.age = v
            elif k == "age_range":
                if (not isinstance(v, (list, tuple)) or len(v) != 2 or not all(isinstance(x, int) for x in v)
                        or not 0 <= v[0] <= v[1] <= 120):
                    raise ValueError("invalid age_range")
                p.age_range = (v[0], v[1])
            elif k == "crisis":
                p.crisis = bool(v)
            elif k == "sido":
                s = normalize_sido(v)
                if not s:
                    raise ValueError("invalid sido")
                p.sido = s
            elif k == "sigungu":
                p.sigungu = str(v).strip() or None
            elif k in SET_FIELDS:
                vals = set(v)
                bad = vals - VALID_VALUES[k]
                if bad:
                    raise ValueError(f"invalid {k}")
                setattr(p, k, vals)
            else:  # gender, income_band, business_type
                if v not in VALID_VALUES[k]:
                    raise ValueError(f"invalid {k}")
                setattr(p, k, v)
        return p

    def summary(self) -> str:
        """Coarse description safe to print in output files (no sigungu, no exact age)."""
        parts = []
        if self.sido:
            parts.append(f"{self.sido} 거주")
        lo = self.age if self.age is not None else (self.age_range[0] if self.age_range else None)
        if lo is not None:
            parts.append(f"{lo // 10 * 10}대")
        return " ".join(parts) or "조건 미입력"
