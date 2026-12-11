"""Identify CompanyFacts intervals against the registrant's original inline filing cover."""
from datetime import date
from hashlib import sha256
import math

from lxml import html

from app.providers.research_sources.errors import SourceAdapterError
from app.schemas.source_adapters import SecFilingPeriod
from app.services.sec_xbrl_extractor import ANNUAL_DURATION_METRICS, COMPONENT_CONCEPTS, US_GAAP_MAPPING

FORMS = {"10-Q", "10-Q/A", "10-KT", "10-KT/A", "10-QT", "10-QT/A"}
VERSION = "sec-filing-period-v1"
MAPPING = {**US_GAAP_MAPPING, **COMPONENT_CONCEPTS, "Assets":"total_assets",
           "Liabilities":"total_liabilities", "OperatingExpenses":"operating_expenses"}
DURATIONS = ANNUAL_DURATION_METRICS | {"operating_expenses"}
QUARTER_CONCEPTS = {key.lower() for key, metric in MAPPING.items() if metric in {"revenue", "net_income", "ebit"}}


def _invalid():
    return SourceAdapterError("SEC_FILING_PERIOD_UNVERIFIED", "The original filing does not establish an unambiguous issuer and reporting period.")


def _day(value):
    try:
        return date.fromisoformat(value)
    except (TypeError, ValueError):
        return None


def validate_filing_context(text: str, metadata: dict) -> dict:
    """Obtain report-period bounds from the filing's undimensioned DEI context."""
    tree = html.fromstring(text.encode(), parser=html.HTMLParser(no_network=True, encoding="utf-8"))
    contexts, header, anchors = {}, {}, set()
    needed = {"documenttype", "documentfiscalyearfocus", "documentfiscalperiodfocus"}
    for node in tree.iter():
        if not isinstance(node.tag, str):
            continue
        if node.tag == "xbrli:context":
            ref = node.get("id")
            if ref in contexts:
                raise _invalid()
            parts = {n.tag: (n.text or "").strip() for n in node.iter() if isinstance(n.tag, str)}
            dimensional = any(k in parts for k in ("xbrli:segment","xbrli:scenario"))
            if not dimensional and parts.get("xbrli:identifier", "").zfill(10) == metadata["cik"]:
                contexts[ref] = (parts.get("xbrli:startdate"), parts.get("xbrli:enddate"))
        elif node.tag in {"ix:nonnumeric", "ix:nonfraction"}:
            name = node.get("name", "").lower()
            ref = node.get("contextref")
            if node.tag == "ix:nonnumeric" and name.startswith("dei:") and name[4:] in needed:
                field = name[4:]
                header.setdefault(field, set()).add((ref, "".join(node.itertext()).strip()))
            if node.tag == "ix:nonfraction" and name.startswith("us-gaap:") and name[8:] in QUARTER_CONCEPTS:
                anchors.add(ref)
    if set(header) != needed or any(len(v) != 1 for v in header.values()):
        raise _invalid()
    values = {key: next(iter(rows)) for key, rows in header.items()}
    ref, form = values["documenttype"]
    start, end = contexts.get(ref, (None, None))
    fy, fp = values["documentfiscalyearfocus"][1], values["documentfiscalperiodfocus"][1]
    if (form not in FORMS or form != metadata["form"] or end != metadata["report_end"]
            or not _day(start) or not _day(end) or start > end or not fy.isdigit()
            or len(fy) != 4 or fp not in {"FY", "Q1", "Q2", "Q3", "Q4"}
            or any(contexts.get(context_ref) != (start, end) for context_ref, _ in values.values())):
        raise _invalid()
    # A short duration alone is insufficient. Require a single matching company-wide
    # income statement context in the primary filing for its discrete quarter.
    quarter_starts = {left for ref in anchors for left, right in [contexts.get(ref, (None,None))]
                      if right == end and _day(left) and start <= left <= end
                      and 76 <= (_day(end) - _day(left)).days <= 104}
    return {**metadata, "source_context_id":ref, "report_period_start":start,
            "fiscal_year":int(fy), "fiscal_quarter":int(fp[1]) if fp != "FY" else None,
            "fiscal_period":fp, "quarter_start":next(iter(quarter_starts)) if len(quarter_starts) == 1 else None,
            "filing_text_sha256":sha256(text.encode()).hexdigest()}


def classify_filing_period(observation: dict, filing: dict) -> tuple[str, str | None] | None:
    if (observation.get("accn") != filing["accession"] or observation.get("form") != filing["form"]
            or observation.get("filed") != filing["filed"] or observation.get("end") != filing["report_end"]
            or observation.get("fy") != filing["fiscal_year"] or observation.get("fp") != filing["fiscal_period"]
            or observation.get("dimensions") or observation.get("segment")):
        return None
    start = observation.get("start")
    if start is None:
        return "instant", None
    if not _day(start):
        return None
    if filing["form"].removesuffix("/A") in {"10-KT", "10-QT"}:
        return ("transition", None) if start == filing["report_period_start"] else None
    quarter = filing["fiscal_quarter"]
    if quarter in {1, 2, 3, 4} and start == filing["quarter_start"]:
        return "quarterly", "First-quarter year-to-date covers this same interval." if quarter == 1 else None
    # Some filers use the discrete quarter itself for cover facts. A Q3
    # cover context is not necessarily nine months of year-to-date activity.
    ytd_ranges = {2:(155,210), 3:(240,305), 4:(330,385)}
    if quarter in ytd_ranges and start == filing["report_period_start"] and start != filing["quarter_start"]:
        low, high = ytd_ranges[quarter]
        if low <= (_day(observation["end"]) - _day(start)).days + 1 <= high:
            return "ytd", None
    return None


def filing_facts_excerpt(payload: dict, accession: str) -> dict:
    """Retain original unit rows from this accession, including multiple versions and comparisons."""
    concepts = {}
    for concept, data in payload.get("facts", {}).get("us-gaap", {}).items():
        if concept not in MAPPING or not isinstance(data, dict):
            continue
        units = {unit: [row for row in rows if isinstance(row, dict) and row.get("accn") == accession]
                 for unit, rows in data.get("units", {}).items() if isinstance(rows,list)}
        if any(units.values()):
            concepts[concept] = {**data, "units":{unit:rows for unit,rows in units.items() if rows}}
    return {"cik":payload["cik"], "entityName":payload.get("entityName"), "facts":{"us-gaap":concepts}}


def select_filing_candidates(excerpt: dict, filing: dict, selection: SecFilingPeriod, cutoff: date) -> dict:
    if (selection.accession != filing["accession"] or selection.end.isoformat() != filing["report_end"]
            or not _day(filing["filed"]) or _day(filing["filed"]) > cutoff):
        raise _invalid()
    selected, conflicts = {}, set()
    total = 0
    for concept,metric in MAPPING.items():
        if metric in {"basic_shares", "diluted_shares"}:
            continue
        data = excerpt["facts"]["us-gaap"].get(concept, {})
        for row in data.get("units", {}).get("USD", []):
            total += 1
            classified = classify_filing_period(row, filing)
            if not classified or classified[0] != selection.period_type:
                continue
            start = selection.start.isoformat() if selection.start else None
            if (row.get("start") != start or row["end"] != selection.end.isoformat()
                    or (metric in DURATIONS) != (start is not None)
                    or isinstance(row.get("val"), bool) or not isinstance(row.get("val"), (float,int))
                    or not math.isfinite(row["val"])):
                continue
            key = metric, concept
            previous = selected.get(key)
            if previous and previous.get("value") != row["val"]:
                conflicts.add(key)
                continue
            label = data.get("label") or concept
            identity = {"version":"financial-period-v2","category":selection.period_type,
                "fiscal_year":filing["fiscal_year"],"fiscal_quarter":filing["fiscal_quarter"],
                "start":start,"end":row["end"],"accounting_basis":"us-gaap","consolidation_scope":"entity-wide",
                "currency":"USD","form":filing["form"],"accession":filing["accession"],"filed":filing["filed"]}
            locator = {"type":"xbrl_fact","taxonomy":"us-gaap","namespace":"us-gaap","concept":concept,
                "unit":"USD","period_identity":identity,"period_identity_verified":True,
                "period_selection":"explicit_filing_interval","accounting_basis":"us-gaap",
                "cik":filing["cik"],"accession":filing["accession"],"form":filing["form"],"filed":filing["filed"],
                "reported_fy":row["fy"],"fp":row["fp"],"start":start,"end":row["end"],
                "instant":None if start else row["end"],"as_of":cutoff.isoformat(),"publication_precision":"date",
                "filing_report_end":filing["report_end"],"filing_index_url":filing["index_url"],
                "filing_url":filing["filing_url"],"filing_text_sha256":filing["filing_text_sha256"],
                "filing_document_id":filing["filing_document_id"],"source_context_id":filing["source_context_id"]}
            selected[key] = {"metric_code":metric,"reported_label":label,"value":row["val"],"unit":"USD",
                "fiscal_year":filing["fiscal_year"],"period_type":selection.period_type,
                "source_text":f"SEC us-gaap:{concept} in {filing['accession']}",
                "source_row_label":label,"source_column_label":row["end"],"source_locator_json":locator,
                "confidence_label":"high","extraction_warnings":classified[1] or "Filing availability has date precision."}
    # Prefer the established concept order per metric. If the preferred concept
    # conflicts within this filing, withhold the metric instead of falling back.
    candidates, done = [], set()
    for key, item in selected.items():
        if key[0] not in done:
            done.add(key[0])
            if key not in conflicts:
                candidates.append(item)
    warnings = ["EXPLICIT_PERIOD_REVIEW_REQUIRED", "FILING_AVAILABILITY_HAS_DATE_PRECISION"]
    if conflicts:
        warnings.append("CONFLICTING_SEC_FACT_VALUES")
    if not candidates:
        warnings.append("NO_VERIFIED_FACTS_IN_SELECTED_INTERVAL")
    return {"candidates":candidates, "fetched_count":total, "dependency_version":VERSION,"warnings":warnings}
