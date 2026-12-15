"""Separate economic identity, reported precision and disclosure provenance."""
from collections import defaultdict
from datetime import date
from decimal import Decimal, InvalidOperation, localcontext
import hashlib
import json
import re

from app.services.financial_statement_identity import IDENTITIES
from app.services.valuation_input_units import SCALES

POLICY = "filing-evidence-v1"
KEY = ("issuer", "namespace", "concept", "basis", "consolidation", "dimensions",
       "period_type", "start", "end", "instant", "currency", "unit", "scale")


def digest(*values):
    return hashlib.sha256(json.dumps(values, sort_keys=True, separators=(",", ":"), default=str).encode()).hexdigest()


def _date(value):
    try:
        return date.fromisoformat(value).isoformat()
    except (TypeError, ValueError):
        return None


def _number(value):
    try:
        number = Decimal(str(value))
        if number.is_finite() and abs(number.adjusted()) <= 60 and len(number.as_tuple().digits) <= 38:
            return number
    except (InvalidOperation, ValueError):
        pass
    return None


def display(value):
    return format(value, "f") if value is not None else None


def fact(row):
    loc = row.source_locator_json if isinstance(row.source_locator_json, dict) else {}
    tokens = (row.unit or "").split()
    unit = tokens[0] if tokens and re.fullmatch(r"[A-Z]{3}|shares", tokens[0]) else None
    scale = 1 if len(tokens) == 1 else SCALES.get(tokens[1].lower().removesuffix("s")) if len(tokens) == 2 else None
    if loc.get("scale") is not None and loc["scale"] != scale:
        scale = None
    dims = loc.get("dimensions")
    reported = _number(loc.get("fact_value", row.value))
    decimals = loc.get("decimals")
    if decimals != "INF":
        decimals = int(str(decimals)) if re.fullmatch(r"-?\d{1,2}", str(decimals)) else None
    fields = dict(issuer=row.company_id, namespace=loc.get("namespace"), concept=loc.get("concept"),
        basis=loc.get("basis"), consolidation=loc.get("consolidation"),
        dimensions=dims if isinstance(dims, dict) else None, period_type=row.period_type,
        start=_date(loc.get("start")), end=_date(loc.get("end")), instant=_date(loc.get("instant")),
        currency=unit if unit != "shares" else "shares", unit=unit, scale=scale)
    missing = [k for k in KEY if k not in {"start", "end", "instant", "dimensions"}
               and (not fields[k] or isinstance(fields[k], (dict, list)))]
    if fields["dimensions"] is None:
        missing.append("dimensions")
    if fields["instant"]:
        if loc.get("start") or fields["end"] not in (None, fields["instant"]):
            missing.append("period")
    elif not fields["start"] or not fields["end"] or fields["start"] >= fields["end"] or loc.get("instant"):
        missing.append("period")
    if reported is None or reported != _number(row.value):
        missing.append("value")
    if decimals is None:
        missing.append("decimals")
    if row.extraction_warnings or any(loc.get(k) for k in ("value_override", "period_review", "restated", "segment")):
        missing.append("review scope")
    if loc.get("unit") and loc["unit"] != row.unit:
        missing.append("unit")
    if not loc.get("accession"):
        missing.append("accession")
    with localcontext() as ctx:
        ctx.prec = 60
        normalized = reported * scale if scale and reported is not None and unit else None
    return dict(id=row.id, document_id=row.raw_document_id, metric=row.metric_code, year=row.fiscal_year,
        fields=fields, value=display(reported), reported_unit=row.unit, normalized=display(normalized),
        decimals=decimals, missing=sorted(set(missing)), form=loc.get("form"), filed=loc.get("filed"),
        accession=loc.get("accession"), key=digest(POLICY, fields) if not missing else None)


def compare(left, right):
    differences = [k for k in KEY if left["fields"][k] != right["fields"][k]]
    differences.extend(k for k in ("value", "decimals") if left[k] != right[k])
    if any((item["form"] or "").endswith("/A") for item in (left, right)):
        status = "amendment"
    elif not left["key"] or not right["key"]:
        status = "unresolved"
    elif differences:
        status = "changed"
    else:
        status = "duplicate" if left["accession"] == right["accession"] else "repeated"
    return dict(status=status, differences=differences)


def relationships(rows):
    """Only test supported identities inside a single filing and reporting context."""
    groups = defaultdict(lambda: defaultdict(list))
    for row in rows:
        if row.review_status == "rejected":
            continue
        item = fact(row)
        f = item["fields"]
        context = digest(f["issuer"], item["accession"] or ("document", item["document_id"]),
            item["year"], *(f[k] for k in ("basis", "consolidation", "dimensions", "period_type", "start", "end", "instant")))
        groups[context][item["metric"]].append(item)
    results = []
    for group in groups.values():
        for rule in IDENTITIES:
            names = list(rule["required_metrics"])
            if rule["code"] == "profit_after_tax" and "equity_method_income_after_tax" in group:
                names.append("equity_method_income_after_tax")
            contributors = [item for name in names for item in group.get(name, [])]
            if not contributors:
                continue
            first = contributors[0]
            missing = [name for name in names if name not in group]
            duplicates = [name for name in names if len(group.get(name, [])) > 1]
            formula = rule["formula"] + (" + equity_method_income_after_tax" if len(names) > 3 else "")
            result = dict(code=rule["code"], formula=formula, year=first["year"], accession=first["accession"],
                contributors=[item["id"] for item in contributors], missing=missing, duplicates=duplicates,
                actual=None, expected=None, residual=None, tolerance=None, unit=first["fields"]["unit"],
                status="duplicate" if duplicates else "incomplete" if missing else "unresolved")
            results.append(result)
            if (missing or duplicates or any(item["missing"] for item in contributors)
                    or len({item["fields"]["unit"] for item in contributors}) != 1
                    or first["fields"]["unit"] == "shares"):
                continue
            with localcontext() as ctx:
                ctx.prec = 180
                values = {item["metric"]:Decimal(item["normalized"]) for item in contributors}
                actual = values[rule["actual_metric"]]
                expected = rule["expected"](values) + values.get("equity_method_income_after_tax", 0)
                residual = actual - expected
                tolerance = sum((Decimal(10) ** -item["decimals"]) * item["fields"]["scale"] / 2
                                for item in contributors if item["decimals"] != "INF")
                result.update(actual=display(actual), expected=display(expected), residual=display(residual),
                    tolerance=display(tolerance), status="balanced" if residual == 0 else
                    "rounded" if abs(residual) <= tolerance else "conflict")
    return results
