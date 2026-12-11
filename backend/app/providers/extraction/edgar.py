"""Map SEC CompanyFacts to review candidates in the isolated extraction worker."""
from datetime import date


def parse_company_facts(payload: dict, *, as_of: str, currency: str, max_years: int = 5) -> dict:
    from app.services.sec_xbrl_extractor import (
        CORE_METRICS, US_GAAP_MAPPING, _annual_observations, _parse_iso_date, _selection_quality,
    )

    cutoff = date.fromisoformat(as_of)
    facts = payload.get("facts")
    if not isinstance(facts, dict) or not isinstance(facts.get("us-gaap"), dict):
        raise ValueError("No parseable US-GAAP company facts")
    gaap = facts["us-gaap"]
    fetched = sum(
        len(rows) for item in gaap.values() if isinstance(item, dict) and isinstance(item.get("units"), dict)
        for rows in item["units"].values() if isinstance(rows, list)
    )
    if not fetched:
        raise ValueError("No parseable company facts")
    # Apply the cutoff *before* ranking so an amendment cannot hide an earlier filing.
    # Keep this adapter's historical metric scope and candidate hash representation.
    selected, excluded = {}, fetched
    for item in _annual_observations(gaap, currency):
        metric, concept, row = item["metric_code"], item["concept"], item["observation"]
        if concept not in US_GAAP_MAPPING:
            continue
        filed = _parse_iso_date(row.get("filed"))
        end = date.fromisoformat(row["end"])
        accession = row.get("accn")
        if (not filed or not end <= filed <= cutoff or not isinstance(accession, str) or not accession.strip()
                or row.get("segment") or row.get("dimensions")):
            continue
        excluded -= 1
        key = (metric, end.year)
        quality = _selection_quality(metric, concept, row)
        if key in selected and quality <= selected[key][0]:
            continue
        label, unit = item["concept_label"], item["unit"]
        selected[key] = (quality, {
            "metric_code": metric, "reported_label": label, "value": float(row["val"]), "unit": unit,
            "fiscal_year": end.year, "period_type": "annual", "source_text": f"XBRL us-gaap:{concept}",
            "source_row_label": label, "source_column_label": end.isoformat(),
            "source_locator_json": {
                "type": "xbrl_fact", "namespace": "us-gaap", "taxonomy": "us-gaap", "concept": concept,
                "start": row.get("start"), "end": end.isoformat(), "instant": None if row.get("start") else end.isoformat(),
                "filed": filed.isoformat(), "accession": accession, "form": row["form"], "fp": row.get("fp") or "",
                "reported_fy": row.get("fy"), "as_of": as_of, "selection_policy": "latest_eligible_filing_then_concept_priority",
                "publication_precision": "date", "unit": unit,
            },
            "confidence_label": "high",
            "extraction_warnings": "Date-only filing availability; not suitable for intraday knowledge claims.",
        })
    years = sorted({key[1] for key in selected}, reverse=True)[:max_years]
    missing = {str(year): sorted(CORE_METRICS - {metric for metric, year_key in selected if year_key == year}) for year in years}
    return {"candidates": [value[1] for key, value in sorted(selected.items()) if key[1] in years],
        "excluded_count": excluded, "fetched_count": fetched, "fiscal_years": sorted(years),
        "missing_core_metrics_by_year": missing,
        "warnings": ["ANNUAL_CANDIDATES_REQUIRE_REVIEW", "FILING_AVAILABILITY_HAS_DATE_PRECISION",
                     *(["NO_ELIGIBLE_ANNUAL_FACTS"] if not years else []),
                     *(["CORE_METRIC_COVERAGE_INCOMPLETE"] if any(missing.values()) else [])]}
