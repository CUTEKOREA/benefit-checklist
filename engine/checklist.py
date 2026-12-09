"""Printable HTML checklist and .ics deadlines. All source text is escaped."""
from __future__ import annotations

import hashlib
import re
from dataclasses import dataclass, field
from datetime import date, timedelta
from html import escape
from urllib.parse import urlsplit

from .codes import FIELD_LABELS
from .deadline import Deadline, parse_deadline
from .match import VERDICT_ORDER, Judgement

CRISIS_NOTICE = ("당장 생활비·월세·공과금이 어렵다면 보건복지상담센터 129 또는 주소지 행정복지센터에 "
                 "긴급복지지원을 먼저 문의하세요.")
FINAL_CHECK = "금액·자격·기간은 기관 최종 확인이 필요합니다."
SCAM_WARNING = ("수수료를 받는 신청 대행이나 문자 링크 신청 안내는 사기일 수 있습니다. "
                "공식 사이트나 행정복지센터에서 직접 신청하세요.")
VERDICT_LABEL = {"eligible": "해당", "eligible_with_checks": "해당(추가 확인 {n}건)",
                 "unknown": "확인 필요", "ineligible": "해당 안 됨"}
STATUS_LABEL = {"soon": "마감 임박", "open": "신청 가능", "always": "상시", "unknown": "기한 확인 필요",
                "closed": "기한 지남"}
_STATUS_ORDER = {"soon": 0, "open": 1, "always": 2, "unknown": 3, "closed": 4}
# A printable list: full checklists only for likely matches, one-liners for the rest.
DETAIL_MAX, BRIEF_MAX, CLOSED_MAX = 30, 50, 20


@dataclass
class ChecklistItem:
    service_id: str
    name: str
    agency: str
    verdict: str
    deadline: Deadline
    apply_url: str
    phone: str
    documents: list[str] = field(default_factory=list)
    steps: list[str] = field(default_factory=list)
    text_checks: list[str] = field(default_factory=list)
    missing_fields: list[str] = field(default_factory=list)
    views: int = 0


def _get(record: dict, *keys: str) -> str:
    for key in keys:
        for slot in ("detail", "list"):
            v = (record.get(slot) or {}).get(key)
            if v and str(v).strip() not in ("", "-"):
                return str(v).strip()
    return ""


_DOC_END = re.compile(r"..(?:서|증|본|표|권)\)?$")  # 부·장·록 also end ordinary words (임산부, 화장)


def _split_dotted_list(p: str) -> list[str]:
    """'영수증·수강확인증·사업자등록증' is three documents; '시설입소·이용요청서' is one.
    Split on '·' only when every piece already ends like a document name."""
    pieces = p.split("·")
    if len(pieces) > 1 and all(_DOC_END.search(x.strip()) for x in pieces):
        return pieces
    return [p]


def _split_docs(text: str) -> list[str]:
    # A bullet only after whitespace or line start: "수집·이용 동의서" is one document, not two.
    parts = re.split(r"[\n\r]+|(?:^|\s)[○●▪■·ㆍ•]\s*|(?:^|\s)-\s+", text)
    parts = [re.sub(r"^\s*[○●▪■·ㆍ•-]\s*", "", p) for p in parts if p]  # bullet right after a line break
    parts = [q for p in parts for q in _split_dotted_list(p)]
    return [p.strip(" ,;") for p in parts if p and p.strip(" ,;") and p.strip() not in ("없음", "-")]


def _safe_url(u: str) -> bool:
    return bool(u) and urlsplit(u).scheme.lower() in ("http", "https")


def _int(v: str) -> int:
    try:
        return int(v)
    except ValueError:
        return 0


def verdict_label(item: ChecklistItem) -> str:
    return VERDICT_LABEL[item.verdict].format(n=len(item.text_checks))


def build_items(records: dict[str, dict], judgements: list[Judgement], today: date) -> list[ChecklistItem]:
    items = []
    for j in judgements:
        if j.verdict == "ineligible":
            continue
        r = records[j.service_id]
        steps = [f"{k}: {v}" for k, v in (("방법", _get(r, "신청방법")), ("접수", _get(r, "접수기관명", "접수기관"))) if v]
        items.append(ChecklistItem(
            service_id=j.service_id,
            name=_get(r, "서비스명"),
            agency=_get(r, "소관기관명"),
            verdict=j.verdict,
            deadline=parse_deadline(_get(r, "신청기한")),
            apply_url=_get(r, "온라인신청사이트URL", "상세조회URL"),
            phone=_get(r, "문의처", "전화문의"),
            documents=_split_docs(_get(r, "구비서류")),
            steps=steps,
            text_checks=list(j.text_checks),
            missing_fields=list(j.missing_fields),
            views=_int(_get(r, "조회수")),
        ))
    items.sort(key=lambda i: (_STATUS_ORDER[i.deadline.status(today)], i.deadline.due or date.max,
                              VERDICT_ORDER[i.verdict], -i.views, i.name))
    return items


def _item_html(i: ChecklistItem, today: date, anchor: str = "s-") -> str:
    st = i.deadline.status(today)
    due = i.deadline.due.isoformat() if i.deadline.due else (i.deadline.raw or "기재 없음")
    rows = [f"<li>☐ 서류: {escape(d)}</li>" for d in i.documents]
    rows += [f"<li>☐ 추가 확인: {escape(t)}</li>" for t in i.text_checks]
    rows += [f"<li>☐ 내 조건 확인: {escape(FIELD_LABELS.get(f, f))}</li>" for f in i.missing_fields]
    rows += [f"<li>☐ {escape(s)}</li>" for s in i.steps]
    if i.apply_url:
        u = escape(i.apply_url)
        rows.append(f'<li>☐ 신청: <a href="{u}">{u}</a></li>' if _safe_url(i.apply_url) else f"<li>☐ 신청: {u}</li>")
    warn = ""
    if i.deadline.rollover_risk(today):
        warn = '<p class="warn">연말이라 내년 공고로 바뀔 수 있습니다. 새 공고를 확인하세요.</p>'
    return (f'<section class="item {escape(st)}" id="{anchor}{escape(i.service_id)}"><h2>{escape(i.name)}</h2>'
            f'<p class="meta"><b>{escape(verdict_label(i))}</b> · {escape(STATUS_LABEL[st])} · 기한: {escape(due)}'
            f' · {escape(i.agency)}{" · 문의 " + escape(i.phone) if i.phone else ""}</p>{warn}'
            f'<ul>{"".join(rows)}</ul></section>')


def _overview(items: list[ChecklistItem], today: date, anchor: str = "s-") -> str:
    """One-screen table of the detailed items, linking to each card."""
    rows = []
    for n, i in enumerate(items, 1):
        st = i.deadline.status(today)
        due = i.deadline.due.isoformat() if i.deadline.due else STATUS_LABEL[st]
        rows.append(f'<tr><td>{n}</td><td><a href="#{anchor}{escape(i.service_id)}">{escape(i.name)}</a></td>'
                    f"<td>{escape(verdict_label(i))}</td><td>{escape(due)}</td></tr>")
    return ("<h2 class='more-h'>한눈에 보기</h2><table class='ov'><thead><tr><th>#</th><th>제도</th><th>판정</th>"
            f"<th>기한</th></tr></thead><tbody>{''.join(rows)}</tbody></table>")


def _brief_list(items: list[ChecklistItem], limit: int, today: date) -> str:
    rows = []
    for i in items[:limit]:
        st = STATUS_LABEL[i.deadline.status(today)]
        name = escape(i.name)
        if _safe_url(i.apply_url):
            name = f'<a href="{escape(i.apply_url)}">{name}</a>'
        rows.append(f"<li>{name} · {escape(verdict_label(i))} · {escape(st)} · {escape(i.agency)}</li>")
    more = f"<p class='sub'>외 {len(items) - limit}건은 보조금24(www.gov.kr)에서 찾아보세요.</p>" if len(items) > limit else ""
    return f"<ul class='brief'>{''.join(rows)}</ul>{more}"


def _body(items: list[ChecklistItem], today: date, anchor: str) -> str:
    live = [i for i in items if i.deadline.status(today) != "closed"]
    closed = [i for i in items if i.deadline.status(today) == "closed"]
    likely = [i for i in live if i.verdict != "unknown"]
    detail, rest = likely[:DETAIL_MAX], likely[DETAIL_MAX:] + [i for i in live if i.verdict == "unknown"]
    rest.sort(key=lambda i: (VERDICT_ORDER[i.verdict], -i.views, i.name))
    body = (_overview(detail, today, anchor) + "".join(_item_html(i, today, anchor) for i in detail)
            if detail else "<p>조건에 맞는 제도를 찾지 못했습니다.</p>")
    if rest:
        body += (f"<h2 class='more-h'>더 볼 만한 제도 {len(rest)}건</h2>"
                 "<p class='sub'>자격을 단정할 수 없거나 앞 목록에 다 싣지 못한 제도입니다. 조회가 많은 순입니다.</p>"
                 + _brief_list(rest, BRIEF_MAX, today))
    if closed:
        body += f"<h2 class='closed-h'>기한이 지난 제도 {len(closed)}건(참고)</h2>" + _brief_list(closed, CLOSED_MAX, today)
    return body


def render_html(items: list[ChecklistItem], meta: dict, today: date | None = None) -> str:
    today = today or date.today()
    head = []
    if meta.get("crisis"):
        head.append(f'<p class="crisis">{escape(CRISIS_NOTICE)}</p>')
    if meta.get("stale"):
        head.append(f'<p class="warn">제도 자료가 {int(meta.get("age_days", 0))}일 지났습니다. '
                    f'최신 내용은 보조금24에서 확인하세요.</p>')
    # A plain item list is one untitled section; the CLI passes (title, items) pairs for person + business.
    sections = items if items and isinstance(items[0], tuple) else [("", items)]
    body = ""
    for n, (title, its) in enumerate(sections):
        if title:
            body += f"<h2 class='track-h'>{escape(title)} {len(its)}건</h2>"
        body += _body(its, today, "s-" if n == 0 else "s-b-")
    return f"""<!DOCTYPE html>
<html lang="ko"><head><meta charset="utf-8"><title>정부 혜택 신청 체크리스트</title>
<style>
body{{font-family:-apple-system,"Apple SD Gothic Neo","Noto Sans KR",sans-serif;max-width:760px;margin:24px auto;padding:0 16px;color:#111;line-height:1.5}}
h1{{font-size:22px;margin:0 0 4px}} h2{{font-size:17px;margin:0 0 4px}}
.sub{{color:#555;margin:0 0 16px}} .item{{border:1px solid #ccc;border-radius:6px;padding:12px 14px;margin:0 0 12px;break-inside:avoid}}
.meta{{margin:0 0 6px;color:#333;font-size:14px}} ul{{margin:0;padding-left:4px;list-style:none}} li{{margin:2px 0;font-size:14px}}
.crisis{{border:2px solid #b00;padding:10px;font-weight:bold}} .warn{{background:#fff4d6;padding:6px 10px}}
.ov{{border-collapse:collapse;width:100%;margin:0 0 20px;font-size:14px}} .ov th,.ov td{{border-bottom:1px solid #ddd;padding:4px 6px;text-align:left}} .ov a{{color:#111}}
.track-h{{font-size:20px;margin:28px 0 10px;border-bottom:2px solid #111}} .closed{{opacity:.6}} .brief li{{margin:3px 0}} .more-h,.closed-h{{margin-top:20px}} footer{{margin-top:20px;font-size:13px;color:#444;border-top:1px solid #ccc;padding-top:8px}}
@media print{{@page{{size:A4;margin:14mm}} body{{margin:0;max-width:none}} a{{color:#111}}}}
</style></head><body>
{"".join(head)}
<h1>정부 혜택 신청 체크리스트</h1>
<p class="sub">{escape(meta.get("summary", ""))} · 자료 기준일 {escape(meta.get("snapshot_date", ""))}</p>
{body}
<footer><p>{escape(FINAL_CHECK)}</p><p>{escape(SCAM_WARNING)}</p>
<p>자료 기준일: {escape(meta.get("snapshot_date", ""))} · 출처: 행정안전부 대한민국 공공서비스(혜택) 정보(공공데이터포털)</p></footer>
</body></html>
"""


def _ics_text(s: str) -> str:
    s = s.replace("\r\n", "\n").replace("\r", "\n")
    return s.replace("\\", "\\\\").replace(";", "\\;").replace(",", "\\,").replace("\n", "\\n")


def _fold(line: str) -> list[str]:
    """RFC 5545 3.1: at most 75 octets per physical line, never splitting a UTF-8 character."""
    out, cur, size = [], "", 0
    for ch in line:
        n = len(ch.encode("utf-8"))
        if size + n > 75:
            out.append(cur)
            cur, size = " ", 1
        cur += ch
        size += n
    return out + [cur]


def render_ics(items: list[ChecklistItem], today: date) -> str:
    stamp = today.strftime("%Y%m%dT000000Z")
    lines = ["BEGIN:VCALENDAR", "VERSION:2.0", "PRODID:-//benefit-checklist//KO", "CALSCALE:GREGORIAN"]
    for i in items:
        if i.deadline.kind != "date" or i.deadline.status(today) == "closed":
            continue
        d = i.deadline.due
        lines += [
            "BEGIN:VEVENT",
            f"UID:{hashlib.sha1(i.service_id.encode()).hexdigest()[:20]}@benefit-checklist",
            f"DTSTAMP:{stamp}",
            f"DTSTART;VALUE=DATE:{d:%Y%m%d}",
            f"DTEND;VALUE=DATE:{d + timedelta(days=1):%Y%m%d}",
            f"SUMMARY:{_ics_text('신청 마감: ' + i.name)}",
            f"DESCRIPTION:{_ics_text((i.apply_url + ' ' if i.apply_url else '') + FINAL_CHECK)}",
            "BEGIN:VALARM", "ACTION:DISPLAY", "TRIGGER:-P7D",
            f"DESCRIPTION:{_ics_text('7일 뒤 마감: ' + i.name)}", "END:VALARM",
            "END:VEVENT",
        ]
    lines.append("END:VCALENDAR")
    return "\r\n".join(f for ln in lines for f in _fold(ln)) + "\r\n"
