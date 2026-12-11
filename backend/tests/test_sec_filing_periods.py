from datetime import date

import pytest
from pydantic import ValidationError

from app.models import Company, FinancialExtractionCandidate, FinancialStatementPeriod
from app.providers.filings import sec_period_filing as provider
from app.providers.research_sources.errors import SourceAdapterError
from app.schemas.source_adapters import SecFactsAdapterRequest, SecFilingPeriod
from app.services.sec_filing_periods import classify_filing_period, filing_facts_excerpt, select_filing_candidates, validate_filing_context
from app.services.source_adapters import workflows as w
from tests.fixtures.sec_period_sources import make_filing_sources


def lookup(kind="quarterly", start="2024-04-01", **extra):
    return SecFilingPeriod(accession="0000000999-24-000001", period_type=kind, start=start, end="2024-06-30", **extra)


def test_concurrent_period_ends_retain_distinct_exact_bounds():
    metadata, original, facts = make_filing_sources()
    filing = validate_filing_context(original, metadata)
    assert filing["report_period_start"] == "2024-01-01" and filing["quarter_start"] == "2024-04-01"
    filing["filing_document_id"] = 41
    excerpt = filing_facts_excerpt(facts, filing["accession"])
    quarter, ytd, instant = [select_filing_candidates(excerpt, filing, s, date(2024,8,12))["candidates"][0]
        for s in (lookup(),lookup("ytd","2024-01-01"),lookup("instant",None))]
    assert [c["value"] for c in (quarter,ytd,instant)] == [125,250,50]
    assert quarter["source_locator_json"]["period_identity"]["start"] != ytd["source_locator_json"]["period_identity"]["start"]
    assert instant["source_locator_json"]["instant"] == "2024-06-30"
    assert not select_filing_candidates(excerpt,filing,lookup("ytd","2024-04-01"),date(2024,8,12))["candidates"]
    single_quarter = {**filing, "report_period_start":"2024-04-01", "quarter_start":None}
    short = {**excerpt["facts"]["us-gaap"]["NetIncomeLoss"]["units"]["USD"][-1]}
    assert classify_filing_period(short, single_quarter) is None
    with pytest.raises(SourceAdapterError):
        select_filing_candidates(excerpt,filing,lookup(),date(2024,8,11))


@pytest.mark.parametrize("form", ["10-KT","10-KT/A","10-QT","10-QT/A"])
def test_transition_form_alone_is_insufficient(form):
    metadata, original, facts = make_filing_sources(form=form)
    filing=validate_filing_context(original,metadata)
    year,quarter=facts["facts"]["us-gaap"]["NetIncomeLoss"]["units"]["USD"]
    assert classify_filing_period(year,filing)==("transition",None)
    assert classify_filing_period(quarter,filing) is None


def test_nonconsolidated_conflict_and_wrong_date_unit_or_form_are_held():
    metadata, original, facts = make_filing_sources()
    filing=validate_filing_context(original,metadata)
    filing["filing_document_id"]=41
    data=facts["facts"]["us-gaap"]["NetIncomeLoss"]
    row=data["units"]["USD"][-1]
    for fields in ({"accn":"other"},{"end":"2023-06-30"},{"form":"10-Q/A"},{"fy":2023},{"fp":"Q1"},
                   {"segment":{"member":"mock"}},{"dimensions":{"member":"mock"}}):
        assert classify_filing_period({**row,**fields},filing) is None
    data["units"]["USD"].append({**row,"val":321})
    data["units"]["EUR"]=[{**row,"val":54321}]
    result=select_filing_candidates(filing_facts_excerpt(facts,filing["accession"]),filing,lookup(),date(2024,8,12))
    assert not result["candidates"] and "CONFLICTING_SEC_FACT_VALUES" in result["warnings"]
    with pytest.raises(SourceAdapterError):
        validate_filing_context(original,{**metadata,"report_end":"2024-07-01"})
    with pytest.raises(SourceAdapterError):
        validate_filing_context(original,{**metadata,"cik":"0000000003"})
    with pytest.raises(ValidationError):
        lookup("instant","2024-04-01")


def test_endpoint_creates_only_candidates_and_can_replay_after_provider_goes_offline(db,client,monkeypatch):
    metadata, original, facts = make_filing_sources()
    c=Company(ticker="MOCKPER",name="Mock Data period",market="US",currency="USD",cik=metadata["cik"])
    db.add(c);db.commit()
    monkeypatch.setattr(w,"fetch_period_filing",lambda *a,**kw: metadata)
    monkeypatch.setattr(w,"fetch_sec_filing_text",lambda *a,**kw: original)
    monkeypatch.setattr(w,"fetch_company_facts",lambda *a,**kw: facts)
    path=f"/api/companies/{c.id}/source-adapters/sec-facts"
    params={"as_of":"2024-08-12","filing_period":lookup().model_dump(mode="json")}
    first=client.post(path,json=params)
    assert first.status_code==200,first.text
    result=first.json()["data"]
    assert result["created_count"]==1 and len(result["raw_document_ids"])==3
    candidate=db.get(FinancialExtractionCandidate,result["candidate_ids"][0])
    assert candidate.extraction_method=="sec_companyfacts_filing_period_v1" and candidate.review_status=="needs_review"
    monkeypatch.setattr(w,"fetch_period_filing",lambda *a,**kw:pytest.fail("Stored replay used the network"))
    params["filing_period"]["replay_document_id"]=result["details"]["replay_document_id"]
    again=client.post(path,json=params).json()["data"]
    assert (again["created_count"],again["duplicate_count"],again["candidate_ids"])==(0,1,result["candidate_ids"])
    assert db.query(FinancialStatementPeriod).count()==0


def test_archived_submission_resolves_only_whitelisted_shard(monkeypatch):
    meta,_,_=make_filing_sources()
    urlroot="https://data.sec.gov/submissions/"
    shard="CIK0000000999-submissions-001.json"
    record={"accessionNumber":[meta["accession"]],"filingDate":[meta["filed"]],
            "reportDate":[meta["report_end"]],"form":["10-Q"],"primaryDocument":["mock.htm"]}
    sources={urlroot+"CIK0000000999.json":{"cik":"999","filings":{"recent":{},"files":[
        {"name":"https://example.invalid/untrusted","filingFrom":"2024-01-01","filingTo":"2024-12-31"},
        {"name":shard,"filingFrom":"2024-01-01","filingTo":"2024-12-31"}]}},urlroot+shard:record}
    monkeypatch.setattr(provider,"fetch_public_json",lambda url,**kwargs:sources[url])
    actual=provider.fetch_period_filing(meta["cik"],meta["accession"],user_agent="Research test tests@example.invalid")
    assert actual=={**meta,"submissions_url":urlroot+shard}
    record["primaryDocument"]=["../../injected.html"]
    with pytest.raises(SourceAdapterError):
        provider.fetch_period_filing(meta["cik"],meta["accession"],user_agent="Research test tests@example.invalid")
