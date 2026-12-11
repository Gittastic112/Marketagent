from datetime import date
from hashlib import sha256
from collections import OrderedDict

from app.models import RawDocument, SourceFactRevision
from app.services import filing_guidance_passages as guidance
from app.services import sec_ingestion, valuation_source_refresh as refresh
from test_valuation_source_refresh import configured_company


def metadata(number=1, form="10-K"):
    accession = f"0000001234-26-{number:06}"
    return sec_ingestion.SecFilingMetadata(accession, form, date(2026, 11, 2), primary_document="issuer.htm",
        filing_url=f"https://www.sec.gov/Archives/edgar/data/1234/{accession.replace('-', '')}/issuer.htm")


def test_deferred_recognition_and_regulatory_guidance_are_distinguished_from_issuer_outlook():
    text = ("The company expects 70% of total deferred revenue to be realized in the next year. "
            "We expect unearned revenue to increase by 3%. "
            "Management expects recognition of deferred revenue to reach 12 million dollars. "
            "We expect net sales to grow by 4% and deferred revenue to be recognized next quarter. "
            "Additional regulatory or accounting guidance could increase our effective tax rate in the period such guidance is issued. "
            "Under the new accounting guidance, we expect our effective tax rate to decline by 2 points. "
            "Our full-year revenue outlook is 20 million dollars.")
    hits = list(guidance._matches(text, False))
    assert [hit["metric_labels"] for hit in hits] == [
        ["Deferred revenue recognition"], ["Deferred revenue"], ["Deferred revenue recognition"], ["Revenue", "Deferred revenue recognition"],
        ["Taxes"], ["Revenue"]]
    assert all(text[hit["start"]:hit["end"]] == hit["quote"] for hit in hits)


def test_discovery_verifies_visible_quote_and_replays_via_the_normal_worker(db, monkeypatch):
    company = configured_company(db)
    filing = metadata()
    quote = "We expect revenue to increase by 5.5% next year."
    raw = """<?xml version="1.0" encoding="UTF-8"?>
        <html xmlns:ix="http://www.xbrl.org/2013/inlineXBRL"><head><script>We expect revenue to grow by 50%.</script></head><body>
        <ix:header><ix:hidden>We expect revenue to grow by 70%.</ix:hidden></ix:header>
        <div aria-hidden="true">We project operating income of $500 million.</div>
        <div style="display: none"><p>We expect gross margin to increase.</p></div>
        <p>Mock Data. We expect rev<span>enue</span> to increase by <ix:nonfraction>5.5%</ix:nonfraction> next year.</p>
        <p>Revenue increased by 80% last year. We plan to discuss our results.</p>
        <p>Do we expect gross margin to increase?</p>
        <p>Forward-looking statements include our expectations: we expect revenues to grow.</p>
        <p>We expect to discuss historical revenue with shareholders.</p>
        <p>We expect last year's revenue was $20 million.</p>
        </body></html>"""
    monkeypatch.setattr(refresh, "fetch_recent_sec_filing_metadata", lambda *args, **kwargs: [filing])
    downloads = []
    def download(url, **kwargs):
        downloads.append(url)
        return raw
    monkeypatch.setattr(sec_ingestion, "fetch_sec_filing_text", download)
    first = refresh._refresh_annual_filings(db, company.id, company.cik)
    replay = refresh._refresh_annual_filings(db, company.id, company.cik)
    assert first["created_count"] == 1 and replay["skipped_duplicate_count"] == 1
    assert first["guidance_passages"] == replay["guidance_passages"] and downloads == [filing.filing_url]
    report = first["guidance_passages"]
    assert report["status"] == "candidates_found" and report["documents_scanned"] == 1 and not report["truncated"]
    passage, = report["passages"]
    text = guidance._visible_text(raw)
    assert text[passage["start"]:passage["end"]] == passage["quote"] == quote
    assert passage["cleaned_text_sha256"] == sha256(text.encode()).hexdigest()
    assert passage["metric_labels"] == ["Revenue"] and passage["href"] == filing.filing_url
    assert passage["document_id"] == db.query(RawDocument.id).scalar() and passage["publication_date"] == "2026-11-02"
    assert passage["review_status"] == "needs_review" and db.query(SourceFactRevision).count() == 0


def test_byte_limit_caps_output_and_excludes_cut_off_sentences(db, monkeypatch):
    company = configured_company(db)
    filing = metadata()
    part = "We expect operating expenses to increase by 9%."
    raw = f"<p>Mock Data {part}</p><p>We expect revenues to grow by €99 million in fiscal 2027.</p>"
    monkeypatch.setattr(refresh, "fetch_recent_sec_filing_metadata", lambda *args, **kwargs: [filing])
    monkeypatch.setattr(sec_ingestion, "fetch_sec_filing_text", lambda *args, **kwargs: raw)
    monkeypatch.setattr(guidance, "MAX_BYTES", len(raw.split("€")[0].encode()) + 1)
    report = refresh._refresh_annual_filings(db, company.id, company.cik)["guidance_passages"]
    assert report["truncated"] and report["documents"][0]["truncated"]
    only, = report["passages"]
    assert only["quote"].endswith(part) and only["metric_labels"] == ["Operating expenses"]
    monkeypatch.setattr(guidance, "MAX_BYTES", 6000)
    monkeypatch.setattr(guidance, "MAX_PER_FILING", 1)
    report = guidance.discover_filing_guidance(db, company.id, [filing])
    assert report["truncated"] and len(report["passages"]) == 1


def test_no_match_unavailable_unrelated_company_and_wrong_form(db, monkeypatch):
    company = configured_company(db)
    filing = metadata()
    empty = guidance.discover_filing_guidance(db, company.id, [])
    assert empty["status"] == "not_available" and empty["passages"] == []
    monkeypatch.setattr(refresh, "fetch_recent_sec_filing_metadata", lambda *args, **kwargs: [filing])
    monkeypatch.setattr(sec_ingestion, "fetch_sec_filing_text", lambda *args, **kwargs: "<p>Mock Data historical revenue rose.</p>")
    assert refresh._refresh_annual_filings(db, company.id, company.cik)["guidance_passages"]["status"] == "no_match"
    assert guidance.discover_filing_guidance(db, company.id + 1, [filing])["documents_scanned"] == 0
    assert guidance.discover_filing_guidance(db, company.id, [metadata(form="8-K")])["documents_scanned"] == 0
    document = db.query(RawDocument).one()
    document.raw_payload_json = {"source_kind": "manual_filing"}
    db.commit()
    assert guidance.discover_filing_guidance(db, company.id, [filing])["documents_scanned"] == 0


def test_repeat_scan_rechecks_the_original_and_returns_fresh_response_objects(db, monkeypatch):
    company = configured_company(db)
    filing = metadata()
    monkeypatch.setattr(guidance, "_scan_cache", OrderedDict())
    monkeypatch.setattr(refresh, "fetch_recent_sec_filing_metadata", lambda *args, **kwargs: [filing])
    raw = "<p>We expect revenue to increase by 7% next year.</p>"
    monkeypatch.setattr(sec_ingestion, "fetch_sec_filing_text", lambda *args, **kwargs: raw)
    parser = guidance._visible_text
    calls = []
    def counted(fragment):
        calls.append(len(fragment))
        return parser(fragment)
    monkeypatch.setattr(guidance, "_visible_text", counted)
    report = refresh._refresh_annual_filings(db, company.id, company.cik)["guidance_passages"]
    report["passages"][0]["metric_labels"].clear()
    report["passages"][0]["review_status"] = "accepted"
    repeated = guidance.discover_filing_guidance(db, company.id, [filing])
    assert len(calls) == 1
    assert repeated["passages"][0]["metric_labels"] == ["Revenue"]
    assert repeated["passages"][0]["review_status"] == "needs_review"
    document = db.query(RawDocument).one()
    document.raw_text = raw.replace("7%", "8%")
    db.commit()
    changed = guidance.discover_filing_guidance(db, company.id, [filing])
    assert len(calls) == 2 and "8%" in changed["passages"][0]["quote"]
    assert changed["passages"][0]["cleaned_text_sha256"] != repeated["passages"][0]["cleaned_text_sha256"]
    document.raw_payload_json = {"source_kind": "manual_filing"}
    db.commit()
    assert guidance.discover_filing_guidance(db, company.id, [filing])["status"] == "not_available"
    assert guidance.discover_filing_guidance(db, company.id + 1, [filing])["status"] == "not_available"
    assert len(calls) == 2


def test_scan_retries_parse_failure_and_evicts_old_results(db, monkeypatch):
    company = configured_company(db)
    filing = metadata()
    monkeypatch.setattr(guidance, "_scan_cache", OrderedDict())
    monkeypatch.setattr(guidance, "MAX_CACHED_FILINGS", 1)
    monkeypatch.setattr(refresh, "fetch_recent_sec_filing_metadata", lambda *args, **kwargs: [filing])
    raw = "<p>Mock Data historical revenue was 123.</p>"
    monkeypatch.setattr(sec_ingestion, "fetch_sec_filing_text", lambda *args, **kwargs: raw)
    parser = guidance._visible_text
    calls = []
    def fail_once(fragment):
        calls.append(len(fragment))
        if len(calls) == 1:
            raise ValueError("temporary parse failure")
        return parser(fragment)
    monkeypatch.setattr(guidance, "_visible_text", fail_once)
    first = refresh._refresh_annual_filings(db, company.id, company.cik)["guidance_passages"]
    assert first["status"] == "not_available" and not guidance._scan_cache
    for _ in range(2):
        assert guidance.discover_filing_guidance(db, company.id, [filing])["status"] == "no_match"
    assert len(calls) == 2
    document = db.query(RawDocument).one()
    for text in (raw.replace("123", "234"), raw):
        document.raw_text = text
        db.commit()
        assert guidance.discover_filing_guidance(db, company.id, [filing])["status"] == "no_match"
    assert len(calls) == 4 and len(guidance._scan_cache) == 1
    monkeypatch.setattr(guidance, "VERSION", "test-new-parser")
    assert guidance.discover_filing_guidance(db, company.id, [filing])["status"] == "no_match"
    assert len(calls) == 5


def test_annual_outlook_ranges_keep_target_period_units_and_conditions():
    from app.services.filing_guidance_passages import annual_outlook_range
    tax = annual_outlook_range("Absent a change in law, we expect our effective tax rate for the full year 2027 to be in the range of 12.5-16%.")
    assert (tax["metric"], tax["lower"], tax["upper"], tax["unit"], tax["target_year"]) == (
        "effective_tax_rate", 12.5, 16, "percent", 2027)
    assert tax["condition"] == "Absent a change in law"
    capex = annual_outlook_range("We anticipate making capital expenditures of approximately $850 million to $1.2 billion in 2027 to support our operations.")
    assert (capex["lower"], capex["upper"], capex["unit"], capex["target_year"]) == (850, 1200, "million dollars as quoted", 2027)
    assert capex["approximate"]
    for other in ("We expect deferred revenue to be realized 30% to 45% in 2027.",
                  "We expect our effective tax rate for the first quarter of 2027 to be in the range of 11-14%.",
                  "We do not expect our effective tax rate for the full year 2027 to be in the range of 11-14%.",
                  "We expect our effective tax rate for the full year 2027 to be in the range of 17-14%.",
                  "We anticipate making capital expenditures of $4 million to €6 million in 2027.",
                  "We anticipate making capital expenditures of $4 million to $6 million in 2027 or 2028."):
        assert annual_outlook_range(other) is None
