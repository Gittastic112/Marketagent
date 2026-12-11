"""Identify explicitly continued statement tables without reconstructing their cells."""
from __future__ import annotations

from collections import defaultdict
import math
import re

from app.services.pdf_financial_extraction import (
    _CURRENCY_PATTERN, _SCALE_PATTERN, _fiscal_year, _header_row_index, _metric_for_statement_line, _reporting_unit,
    adapter_cash_flow_total,
)

_CONT = re.compile(r"\s*\(?\b(?:continued|cont[’']?d\.?)\)?\s*$", re.I)
_TITLE = re.compile(
    r"(?:(?:consolidated|standalone|separate|parent company|condensed)\s+)*"
    r"(?:cash flow statements?|statements? of (?:cash flows?|income|operations|earnings|"
    r"comprehensive income|profit (?:and|or) loss|changes in equity|financial position)|"
    r"balance sheets?|income statements?|profit and loss accounts?)", re.I,
)
_SCOPE = re.compile(r"\b(consolidated|standalone|separate|parent company)\b", re.I)
_BANNER = re.compile(r"^(?:condensed )?(?:consolidated|standalone|separate|parent company) financial statements\b", re.I)
_PERIOD = re.compile(r"^(?:(?:for |as )?(?:the |at )?)?(?:(?:fiscal )?years?|(?:three|six|nine|twelve|\d+) months?|quarters?|periods?)\s+(?:ended|ending)\b|^as (?:at|of)\b", re.I)
_NUMERIC = re.compile(r"^\(?[+-]?\d[\d,]*(?:\.\d+)?\)?$")
_BASIS = re.compile(r"\b(?:unaudited|audited|restated|revised|adjusted|pro forma|non-gaap|gaap|ifrs)\b", re.I)
_UNIT_LINE = re.compile(r"^\s*\(?\s*(?:amounts?\b|in\b|(?:USD|INR|EUR|GBP|JPY|CAD|AUD|CHF|CNY|HKD|SGD)\b|[₹`])", re.I)


def _clean(value: str | None) -> str:
    return " ".join((value or "").split()).casefold()


def _page_identity(text: str) -> dict:
    lines = [_clean(line) for line in text.splitlines() if line.strip()]
    titles = []
    for i, line in enumerate(lines):
        title = _CONT.sub("", line)
        if not _TITLE.fullmatch(title):
            continue
        following = lines[i + 1] if i + 1 < len(lines) else ""
        subtitle = following if _PERIOD.match(following) else ""
        marked = bool(_CONT.search(line) or _CONT.search(subtitle) or _CONT.fullmatch(following))
        titles.append((title, _CONT.sub("", subtitle), marked))

    unique = set(titles)
    title, period, _ = titles[0] if titles else ("", "", False)
    banners = {line for line in lines if _BANNER.match(line)}
    scopes = {m.group(1) for s in [title, *banners] for m in _SCOPE.finditer(s)}
    return {"title": title, "period": period, "marked": any(row[2] for row in titles),
            "scope": next(iter(scopes)) if len(scopes) == 1 else None,
            "banner": next(iter(banners)) if len(banners) == 1 else "",
            "basis": tuple(line for line in lines if re.fullmatch(r"[\w() .-]{1,65}", line) and _BASIS.search(line)),
            "ambiguous": len(unique) != 1 or len(banners) > 1 or len(scopes) > 1}


def _units(lines: list[str]) -> tuple[str | None, str | None, list[str]]:
    currencies, scales, declarations = set(), set(), []
    for line in dict.fromkeys(lines):
        currency, scale = _reporting_unit(line)
        if not (currency or scale):
            continue
        # Two declarations on one line must not be simplified to the first.
        currencies.update(code.upper() for code in _CURRENCY_PATTERN.findall(line))
        if currency:
            currencies.add(currency)
        if scale:
            for match in _SCALE_PATTERN.finditer(line):
                name = match.group(1).lower().rstrip("s")
                scales.add("thousand" if name == "000" else name)
        declarations.append(line[:130])
    return (next(iter(currencies)) if len(currencies) == 1 else None,
            next(iter(scales)) if len(scales) == 1 else None, declarations[:6])


def _descriptor(index: int, table: dict, unit_lines: list[str], title: str) -> dict | None:
    matrix = table["matrix"]
    header = _header_row_index(matrix)
    if header is None:
        return None
    row = matrix[header]
    columns = [i for i, cell in enumerate(row) if i and _fiscal_year(cell or "") is not None]
    # Retain the original date and duration plus column positions, including spacer columns.
    labels = [_clean(row[i]) for i in columns]
    durations = [tuple(_clean(r[i]) for r in matrix[:header] if i < len(r) and _PERIOD.match(_clean(r[i])))
                 for i in columns]
    header_cells = [str(cell).strip() for r in matrix[:header + 1] for cell in r if cell]
    currency, scale, declarations = _units([*unit_lines, *header_cells])
    body = defaultdict(set)
    basis = []
    geometry = True
    has_statement_row = False
    for ri, r in enumerate(matrix):
        if ri <= header:
            basis.extend((i, _clean(v)) for i, v in enumerate(r) if _BASIS.search(v or ""))
            continue
        if not r or not _clean(r[0]):
            if not body:
                basis.extend((i, _clean(v)) for i, v in enumerate(r) if _BASIS.search(v or ""))
            continue
        values = tuple(_clean(r[i]) if i < len(r) else "" for i in columns)
        populated = [(i, value) for i, value in zip(columns, values) if _NUMERIC.fullmatch(value)]
        if populated:
            label = _clean(r[0])
            if not has_statement_row:
                has_statement_row = bool(_metric_for_statement_line(label, title) or adapter_cash_flow_total(label, title))
            cells = table["cells"][ri] if ri < len(table["cells"]) else []
            for i, value in populated:
                body[label, i].add(value)
            if not all(i < len(cells) and _has_geometry(cells[i]) for i, _ in populated):
                geometry = False
    return {"index": index, "header_row": header + 1, "columns": tuple(columns),
            "labels": labels, "durations": durations, "currency": currency, "scale": scale,
            "declarations": declarations, "body": body, "basis": basis, "geometry": geometry,
            "has_statement_row": has_statement_row}


def _has_geometry(cell) -> bool:
    return (isinstance(cell, (list, tuple)) and len(cell) == 4
            and all(isinstance(x, (int, float)) and math.isfinite(x) for x in cell)
            and cell[0] < cell[2] and cell[1] < cell[3])


def _reason(first: dict, second: dict, left: dict, right: dict) -> str | None:
    if first["ambiguous"] or second["ambiguous"]:
        return "statement_title_ambiguous"
    if first["title"] != second["title"] or not second["scope"] or first["scope"] != second["scope"] or first["banner"] != second["banner"]:
        return "statement_title_or_scope_changed"
    if first["period"] != second["period"]:
        return "statement_period_changed"
    if first["basis"] != second["basis"] or left["basis"] != right["basis"]:
        return "accounting_basis_changed"
    if not right["currency"] or not right["scale"] or (left["currency"], left["scale"]) != (right["currency"], right["scale"]):
        return "currency_or_unit_missing_or_changed"
    if (not left["body"] or not right["body"] or not right["labels"] or
            (left["columns"], left["labels"], left["durations"]) != (right["columns"], right["labels"], right["durations"])):
        return "period_columns_missing_or_changed"
    if not second["period"] and not all(right["durations"]):
        return "period_duration_missing"
    if not left["has_statement_row"] or not right["has_statement_row"]:
        return "statement_rows_unrecognized"
    if len(right["labels"]) > 12 or any(len(label) > 100 for label in right["labels"]):
        return "period_header_limit"
    if len(set(zip(right["labels"], right["durations"]))) != len(right["labels"]):
        return "indistinguishable_period_columns"
    if not left["geometry"] or not right["geometry"]:
        return "original_cell_geometry_missing"
    if any(len(left["body"][label]) != 1 or left["body"][label] != right["body"][label]
           for label in left["body"].keys() & right["body"].keys()):
        return "overlapping_row_values_conflict"
    return None


def review_continuations(tables: list[dict], pages: list[int], page_data: dict) -> list[dict]:
    identities = {p: _page_identity(page_data[str(p)]["text"]) for p in pages}
    unit_lines = {p: [line.strip() for line in page_data[str(p)]["text"].splitlines()
                      if len(line) < 130 and _UNIT_LINE.match(line)] for p in pages}
    numbered = defaultdict(int)
    financial = defaultdict(list)
    for table in tables:
        page = table["page"]
        numbered[page] += 1
        desc = _descriptor(numbered[page], table, unit_lines[page], identities[page]["title"])
        if desc is not None:
            financial[page].append(desc)
    reviews = []
    for page in sorted(identities):
        current, previous = identities[page], identities.get(page - 1)
        if not current["marked"] and not (previous and current["title"] and previous["title"] == current["title"]):
            continue
        left = financial[page - 1][0] if len(financial[page - 1]) == 1 else None
        right = financial[page][0] if len(financial[page]) == 1 else None
        if not current["marked"]:
            reason = "explicit_continuation_missing"
        elif previous is None:
            reason = "previous_page_not_selected"
        elif not left or not right:
            reason = "financial_table_missing_or_ambiguous"
        else:
            reason = _reason(previous, current, left, right)
        reviews.append({
            "status": "withheld" if reason else "linked", "reason": reason or "explicit_continuation_with_matching_headers",
            "previous_page": page - 1 if page > 1 else None, "previous_table": left["index"] if left else None,
            "page": page, "table": right["index"] if right else None,
            "statement_title": current["title"], "statement_scope": current["scope"],
            "period_caption": current["period"][:255], "currency": right["currency"] if right else None,
            "scale": right["scale"] if right else None, "period_headers": [v[:100] for v in right["labels"][:12]] if right else [],
            "header_evidence": [{"page": n, "table": d["index"], "row": d["header_row"],
                                 "columns": [i + 1 for i in d["columns"][:12]],
                                 "durations": [[v[:100] for v in col] for col in d["durations"][:12]],
                                 "unit_declarations": d["declarations"]} for n, d in ((page - 1, left), (page, right)) if d],
        })
    return reviews
