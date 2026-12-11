from datetime import date

import pytest
from pydantic import ValidationError

from app.providers.identity import history


def record(fact_id, issuer_id="issuer-1", security_id="common-1", listing_id="listing-1", **updates):
    return {
        "fact_id": fact_id, "issuer_id": issuer_id, "security_id": security_id,
        "listing_id": listing_id, "issuer_name": "Mock Data issuer", "share_class": "Common",
        "ticker": "MOCK", "mic": "XNAS", "status": "listed", "observed_on": "2020-01-01",
        "valid_from": "2020-01-01", "valid_until": "2023-01-02",
        "source_title": "Mock Data source", "source_url": "https://example.invalid/mock",
        "basis": "Mock Data for the identity resolver", **updates,
    }


def catalog(rows):
    return history.ReviewedIdentityCatalog.model_validate({
        "version": "mock-v1", "reviewed_on": "2023-01-01", "coverage_note": "Mock Data",
        "records": rows,
    })


def load(monkeypatch, *rows):
    value = catalog(rows)
    monkeypatch.setattr(history, "_reviewed_catalog", lambda: value)


def lookup(identifier="MOCK", *, effective="2021-05-01", known="2022-01-01", **filters):
    return history.resolve_identity_history(
        identifier=identifier, effective_on=date.fromisoformat(effective),
        known_on=date.fromisoformat(known), **filters,
    )


def test_disclosure_precedes_filtering_a_corrected_symbol_or_window(monkeypatch):
    original = record("a", ticker="ERROR")
    corrected = record("a", observed_on="2021-06-05", valid_from="2021-05-02")
    load(monkeypatch, corrected, original)
    before = lookup("ERROR", known="2021-06-04")
    assert before.resolution == "resolved" and before.candidates[0].ticker == "ERROR"
    assert before.previous_versions == []
    assert lookup("ERROR", known="2021-06-05").resolution == "unresolved"
    assert lookup(known="2021-06-04").resolution == "unresolved"
    assert lookup(known="2021-06-05").resolution == "unresolved"
    fixed = lookup(" mock ", effective="2021-05-02", known="2021-06-05")
    assert fixed.resolution == "resolved" and fixed.candidates[0].fact_id == "a"
    assert fixed.candidates[0].observed_on == date(2021, 6, 5)
    assert [row.ticker for row in fixed.previous_versions] == ["ERROR"]


def test_ticker_reuse_delisting_and_exclusive_end(monkeypatch):
    original = record("original", valid_until="2020-06-01")
    retired = record("old-delisting", valid_from="2020-06-01", observed_on="2020-05-28", status="delisted")
    reused = record("reuse", "issuer-2", "common-2", "ny-listing", valid_from="2020-09-01",
                    observed_on="2020-08-20", mic="XNYS")
    load(monkeypatch, original, retired, reused)
    assert lookup(effective="2020-05-31").candidates[0].security_id == "common-1"
    assert lookup(effective="2020-06-01").resolution == "delisted"
    result = lookup(effective="2020-09-01")
    assert result.resolution == "resolved" and result.candidates[0].issuer_id == "issuer-2"
    assert [row.security_id for row in result.inactive_candidates] == ["common-1"]
    assert lookup(mic="xnas").resolution == "delisted"
    assert lookup("common-2", identifier_type="security_id").candidates[0].listing_id == "ny-listing"


def test_one_issuer_has_distinct_share_classes_and_cross_listings(monkeypatch):
    load(monkeypatch, record("common-nasdaq"), record("class-b", security_id="class-b", listing_id="class-b-ny",
                                                    ticker="MOCK.B", share_class="Class B", mic="XNYS"),
         record("common-india", listing_id="common-in", mic="XNSE"))
    assert lookup().resolution == "ambiguous"
    assert lookup(mic="XNSE").candidates[0].listing_id == "common-in"
    issuer = lookup("issuer-1", identifier_type="issuer_id")
    assert issuer.resolution == "ambiguous" and len(issuer.candidates) == 3
    assert {item.security_id for item in issuer.candidates} == {"common-1", "class-b"}
    assert lookup("class-b-ny", identifier_type="listing_id").candidates[0].share_class == "Class B"


def test_uncaptured_and_future_dates_do_not_create_active_listings(monkeypatch):
    load(monkeypatch, record("a"))
    assert lookup(known="2019-12-31").resolution == "unresolved"
    assert lookup(effective="2019-12-31").resolution == "unresolved"
    result = lookup(effective="2023-01-02", known="2023-01-03")
    assert result.resolution == "unresolved" and result.candidates == []
    assert result.reviewed_on == date(2023, 1, 1)


def test_catalog_rejects_unordered_intervals_duplicate_observations_and_future_reviews():
    for rows in ([record("a", valid_until="2020-01-01")], [record("a"), record("a")],
                 [record("a", observed_on="2023-01-02")]):
        with pytest.raises(ValidationError):
            catalog(rows)


def test_quoted_security_with_no_established_mic_preserves_uncertainty(monkeypatch):
    load(monkeypatch, record("otc", mic=None, status="quoted"))
    result = lookup()
    assert result.resolution == "resolved"
    assert result.candidates[0].status == "quoted" and result.candidates[0].mic is None
    assert lookup(mic="XNAS").resolution == "unresolved"


def test_sources_disagreeing_on_one_listing_are_ambiguous(monkeypatch):
    load(monkeypatch, record("a"), record("b", status="delisted"))
    result = lookup()
    assert result.resolution == "ambiguous"
    assert result.candidates[0].fact_id == "a" and result.inactive_candidates[0].fact_id == "b"


def test_public_records_distinguish_class_changes_and_successor_issuers():
    def on(symbol, day):
        result = lookup(symbol, effective=day, known=day, mic="XNAS")
        assert result.resolution == "resolved"
        return result.candidates[0]

    april_second = on("GOOG", "2014-04-02")
    april_third = on("GOOG", "2014-04-03")
    assert april_second.issuer_id == april_third.issuer_id
    assert april_second.security_id != april_third.security_id
    assert april_second.share_class == "Class A common stock" and april_third.share_class == "Class C capital stock"
    assert on("GOOGL", "2014-04-03").security_id == april_second.security_id
    assert on("GOOGL", "2015-10-02").issuer_id == "cik-0001288776"
    assert on("GOOGL", "2015-10-05").issuer_id == "cik-0001652044"
    old, new = on("FB", "2022-06-08"), on("META", "2022-06-09")
    assert (old.security_id, old.listing_id) == (new.security_id, new.listing_id)


def test_public_records_explain_infy_ambiguity_and_exchange_transfer():
    removed = lookup("INFY", effective="2012-12-12", known="2012-12-12", mic="XNAS")
    added = lookup("INFY", effective="2012-12-12", known="2012-12-12", mic="XNYS")
    assert removed.resolution == "delisted" and added.resolution == "resolved"
    assert removed.candidates[0].security_id == added.candidates[0].security_id
    assert removed.candidates[0].listing_id != added.candidates[0].listing_id
    all_exchanges = lookup("INFY", effective="2026-12-07", known="2026-12-07")
    assert all_exchanges.resolution == "ambiguous"
    by_mic = {row.mic: row for row in all_exchanges.candidates}
    assert set(by_mic) == {"XNYS", "XNSE", "XBOM"}
    assert by_mic["XNSE"].security_id == by_mic["XBOM"].security_id != by_mic["XNYS"].security_id
    assert {row.mic for row in all_exchanges.inactive_candidates} == {"XNAS"}


def test_public_issuer_correction_only_changes_the_later_knowledge_cutoff():
    original = lookup("SEVC", effective="2024-04-25", known="2024-04-25")
    amended = lookup("SEVCF", effective="2024-04-25", known="2024-04-26")
    assert original.resolution == amended.resolution == "resolved"
    assert original.candidates[0].status == amended.candidates[0].status == "quoted"
    assert original.candidates[0].mic is None and amended.candidates[0].mic is None
    assert original.previous_versions == [] and amended.previous_versions == original.candidates
    assert amended.candidates[0].source_url != original.candidates[0].source_url
    assert lookup("SEVC", effective="2024-04-25", known="2024-04-26").resolution == "unresolved"
    assert lookup("SEVCF", effective="2024-04-25", known="2024-04-25").resolution == "unresolved"


def test_same_exchange_reassigned_gap_to_an_unrelated_issuer():
    grocery = lookup("GAP", effective="2010-10-21", known="2010-10-21", mic="XNYS")
    apparel = lookup("GAP", effective="2024-08-22", known="2024-08-22", mic="XNYS")
    assert grocery.resolution == apparel.resolution == "resolved"
    earlier, later = grocery.candidates[0], apparel.candidates[0]
    assert earlier.issuer_id == "cik-0000043300" and later.issuer_id == "cik-0000039911"
    assert earlier.listing_id != later.listing_id and earlier.security_id != later.security_id
    gap = lookup("GAP", effective="2011-01-03", known="2024-08-22", mic="XNYS")
    assert gap.resolution == "unresolved"


def test_open_ended_active_observation_cannot_be_carried_into_a_later_session(monkeypatch):
    load(monkeypatch, record("a", valid_until=None))
    assert lookup(effective="2020-01-01", known="2020-01-01").resolution == "resolved"
    assert lookup(effective="2020-01-02", known="2020-01-02").resolution == "unresolved"
    assert lookup(effective="2020-02-01", known="2020-01-01").resolution == "unresolved"


def test_only_expressly_announced_effective_day_can_be_resolved_in_advance():
    for symbol, start, notice in [("GOOGL", "2014-04-03", "2014-03-05"), ("META", "2022-06-09", "2022-05-31")]:
        result = lookup(symbol, effective=start, known=notice, mic="XNAS")
        assert result.resolution == "resolved" and result.date_basis == "prospective"
        assert result.candidates[0].announced_effective
    assert lookup("META", effective="2022-06-10", known="2022-05-31").resolution == "unresolved"
    assert lookup("FB", effective="2012-05-18", known="2012-05-17").resolution == "unresolved"


def test_directory_snapshot_does_not_backfill_missing_november_identity_evidence():
    for symbol in ("AAPL", "NVDA", "GOOG", "GOOGL", "META"):
        assert lookup(symbol, effective="2026-11-12", known="2026-12-07", mic="XNAS").resolution == "unresolved"
        december = lookup(symbol, effective="2026-12-07", known="2026-12-07", mic="XNAS")
        assert december.resolution == "resolved"
        assert december.candidates[0].observed_on == december.effective_on


def test_future_notice_beyond_review_date_remains_an_announcement(monkeypatch):
    load(monkeypatch, record("dated-notice", observed_on="2022-12-30", valid_from="2023-01-04", valid_until=None,
                             announced_effective=True))
    announced = lookup(effective="2023-01-04", known="2022-12-31")
    assert announced.resolution == "resolved" and announced.date_basis == "prospective"
    assert lookup(effective="2023-01-04", known="2023-01-04").resolution == "unresolved"
