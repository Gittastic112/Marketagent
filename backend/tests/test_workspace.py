"""Mock Data. The dated workspace never promotes a candidate or edits assumptions."""
from datetime import UTC, datetime, timedelta
from uuid import uuid4

import pytest
from app.models import Company, FinancialExtractionCandidate, RawDocument, Source, ValuationModel, BriefSource
from app.models.dcf import DcfAssumptionSet

OWNER = "admin_user_id_fallback"


@pytest.fixture
def research(db):
    now = datetime.now(UTC)
    co = Company(name="Mock Data company", ticker="LAB")
    src = Source(name="Mock Data filing", source_type="sec")
    db.add_all([co, src])
    db.flush()
    cases = []
    for i in range(3):
        at = now - timedelta(days=4-i)
        doc = RawDocument(company_id=co.id, source_id=src.id, document_type="xbrl_facts", url="https://data.sec.gov/mock",
                          content_hash=str(i)*64, title="Mock Data SEC", created_at=at,
                          published_at=at, ingested_at=now if i==2 else at)
        db.add(doc)
        db.flush()
        row = FinancialExtractionCandidate(company_id=co.id, raw_document_id=doc.id, metric_code="revenue",
            value=-11.1278+i, reported_label="Revenue", unit="USD", period_type="annual", fiscal_year=2024,
            source_text="Mock Data cited passage", source_page=2, created_at=at, updated_at=at,
            source_locator_json={"concept":"Revenues","filed":at.date().isoformat(),"claim_type":"Mock Data"})
        db.add(row)
        db.flush()
        cases.append(row)
    db.add(BriefSource(user_id="someone", company_id=co.id, title="Hidden", source_kind="text",
        identity_hash="a"*64, source_sha256="b"*64, content_text="Hidden", extraction_json={}))
    db.add(BriefSource(user_id=OWNER, company_id=co.id, title="Restricted", source_kind="text",
        identity_hash="c"*64, source_sha256="d"*64, content_text="Restricted text", extraction_json={}))
    for user in [OWNER, "someone"]:
        model=ValuationModel(company_id=co.id,user_id=user,name="Mock Data")
        db.add(model)
        db.flush()
        for amount in (-0.001, 0.0):
            db.add(DcfAssumptionSet(valuation_model_id=model.id,scenario="Base",cash_flow_currency="EUR",cash=amount))
    db.commit()
    return "/workspace/"+str(co.id), cases


def draft(rows):
    return dict(on=datetime.now(UTC).date().isoformat(), source="fact."+str(rows[-1].id),
        contrary="fact."+str(rows[0].id), choice="keep", assumption="Growth may slow",
        judgment="=FORMULA()", implication="More uncertainty", next_test="Check next filing")


def test_cutoff_ownership_and_coverage(client, research):
    path, rows = research
    earlier=(datetime.now(UTC)-timedelta(days=1)).date().isoformat()
    report=client.get(path,params={"on":earlier}).json()["data"]
    assert {s["key"] for s in report["evidence"]} == {"fact.1", "fact.2", "document.1", "document.2"}
    assert all("Hidden" not in s["title"] for s in report["evidence"])
    assert client.get(path+f"/source/fact.{rows[-1].id}?on={earlier}").status_code==404
    assert client.get(path+f"/source/document.{rows[-1].raw_document_id}?on={earlier}").status_code==404
    assert client.get(path+"/source/private.1").status_code==404
    assert client.get(path+"?version=4").status_code==404
    current=client.get(path).json()["data"]
    assert "Hidden" not in str(current)
    assert current["model"]["missing"]
    assert any(r["field"]=="cash" and r["changed"] and r["current"]==0 for r in current["model"]["rows"])
    assert client.get(path+f"/source/fact.{rows[0].id}").json()["data"]["page"]==2
    assert client.get(path+"?on=2099-01-01").status_code==422


def test_immutable_idempotent_notes_recheck_sources_and_escape_csv(client,db,research):
    path,rows=research
    data=draft(rows)
    assert client.post(path+"/preview",json=dict(data,fact="unsupported")).status_code==422
    preview=client.post(path+"/preview",json=data).json()["data"]
    command=dict(data, fingerprint=preview["fingerprint"], request_id=str(uuid4()))
    first=client.post(path+"/notes",json=command).json()["data"]
    assert client.post(path+"/notes",json=command).json()["data"]["id"]==first["id"]
    assert client.post(path+"/notes",json=dict(command,choice="revise")).status_code==409
    url=path+"/notes/"+str(first["id"])
    assert "'=FORMULA()" in client.get(url+"/csv").json()["data"]["csv"]
    assert client.get("/workspace/99/notes/"+str(first["id"])).status_code==404
    rows[-1].value=400
    db.commit()
    assert client.post(path+"/notes",json=dict(command,request_id=str(uuid4()))).status_code==409
    fresh=client.post(path+"/preview",json=data).json()["data"]
    assert fresh["fingerprint"]!=preview["fingerprint"]
    assert client.get(url).json()["data"]==first
    assert client.get(url+"/csv").status_code==409
    second=client.post(path+"/notes",json=dict(command,request_id=str(uuid4()),fingerprint=fresh["fingerprint"])).json()["data"]
    assert first["id"]!=second["id"] and len(client.get(path).json()["data"]["notes"])==2


def test_private_source_archived_exports_and_consent(client,db,research):
    path,rows=research
    data=dict(draft(rows),source="private.2")
    preview=client.post(path+"/preview",json=data).json()["data"]
    first=client.post(path+"/notes",json=dict(data,fingerprint=preview["fingerprint"],request_id=str(uuid4()))).json()["data"]
    assert "Restricted text" not in str(first)
    assert client.get(path+f"/notes/{first['id']}/csv").status_code==403
    db.get(BriefSource,2).archived_at=datetime.now(UTC)
    db.commit()
    assert client.get(path+"/source/private.2").status_code==404
    unavailable, = client.get(path).json()["data"]["notes"]
    assert unavailable["changes"][0] == {"reason":"Primary evidence unavailable in this view","key":None}
    trial=dict(on=data["on"],consent=False,mode="replay",task="earnings",elapsed_ms=14000,outcome="blocked",
               defect="source_unavailable",misses=1,request_id=str(uuid4()),
               inputs=client.get(path).json()["data"]["inputs"])
    assert client.post(path+"/sessions",json=trial).status_code==422
    for _ in range(2):
        report=client.post(path+"/sessions",json=dict(trial,consent=True)).json()["data"]
        assert report["personal_days"]==0 and len(report["sessions"])==1
        assert report["sessions"][0]["misses"]==1


def test_workspace_and_close_history_protect_the_correct_parent(db):
    from app.api.helpers import company_has_linked_records, portfolio_has_linked_records
    from app.models import Portfolio, ResearchRecord
    from app.models.portfolio import CloseProposal
    now = datetime.now(UTC)
    company = Company(ticker="TEST", name="Mock Data company")
    portfolio = Portfolio(user_id=OWNER, name="Mock Data example", base_currency="USD")
    db.add_all([company, portfolio])
    db.flush()
    assert not portfolio_has_linked_records(db, portfolio.id)
    db.add(CloseProposal(portfolio_id=portfolio.id, session_date=now.date(), fingerprint="b"*64,
                         reason="Mock Data test", details={}))
    db.flush()
    assert portfolio_has_linked_records(db, portfolio.id)
    assert not company_has_linked_records(db, company.id)
    db.add(ResearchRecord(user_id=OWNER, company_id=company.id, kind="note", request_id=str(uuid4()),
                          request_hash="a"*64, as_of=now.date(), details={}, created_at=now))
    db.flush()
    assert company_has_linked_records(db, company.id)


def test_disabled_source_guards_and_csv_attack_strings(db, client, research):
    from app.services.research_workspace import _cell
    path,rows = research
    for value in ["=x", "+x", "-x", "@x", " \t=2", "\ufeff+4", "\u2002@x"]:
        assert _cell(value).startswith("'")
    db.get(Source,1).active=False
    db.commit()
    card=client.get(path+"/source/fact.1").json()["data"]
    assert not card["available"] and not card["exportable"] and not card["excerpt"]
    assert client.post(path+"/preview",json=draft(rows)).status_code==409


def test_owner_reads_and_changed_session_inputs(client,db,research):
    from app.models import ResearchRecord
    from app.services.research_workspace import note, study
    path, rows = research
    company = rows[0].company_id
    now = datetime.now(UTC)
    other = ResearchRecord(user_id="someone",company_id=company,kind="note",as_of=now.date(),
        request_id=str(uuid4()),request_hash="a"*64,details={"judgment":"Hidden"},created_at=now)
    db.add(other)
    db.commit()
    assert client.get(path+"/notes/"+str(other.id)).status_code == 404
    assert client.get(path+"/notes/"+str(other.id)+"/csv").status_code == 404
    assert note(db,"someone",company,other.id)["judgment"] == "Hidden"
    assert not client.get(path).json()["data"]["notes"]
    assert client.post(path+"/preview",json=dict(draft(rows),version=4)).status_code == 404
    assert client.post(path+"/preview",json=dict(draft(rows),portfolio_id=900)).status_code == 404
    trial=dict(on=now.date().isoformat(),consent=True,mode="assisted",task="return",elapsed_ms=200,
               outcome="completed",defect="none",misses=0,request_id=str(uuid4()),inputs="f"*64)
    assert client.post(path+"/sessions",json=trial).status_code == 409
    trial["inputs"]=client.get(path).json()["data"]["inputs"]
    assert client.post(path+"/sessions",json=trial).json()["data"]["personal_days"] == 0
    assert study(db,"someone")["sessions"] == []


def test_next_tests_recheck_only_visible_citations_and_keep_original_note(client,db,research):
    path,rows = research
    data = draft(rows)
    preview = client.post(path+"/preview",json=data).json()["data"]
    note = client.post(path+"/notes",json=dict(data,fingerprint=preview["fingerprint"],
                                              request_id=str(uuid4()))).json()["data"]
    entry, = client.get(path).json()["data"]["notes"]
    assert entry["next_test"] == data["next_test"] and not entry["changes"]
    rows[0].review_status="reviewed"
    rows[-1].value=111
    db.commit()
    changed, = client.get(path).json()["data"]["notes"]
    assert {change["reason"] for change in changed["changes"]} == {"Primary evidence changed","Contrary evidence changed"}
    assert {change["key"] for change in changed["changes"]} == {data["source"],data["contrary"]}
    assert client.get(path+"/notes/"+str(note["id"])).json()["data"] == note
    assert client.get(path,params={"on":str(datetime.now(UTC).date()-timedelta(days=1))}).json()["data"]["notes"] == []


def test_study_summary_separates_help_and_duplicates_and_validates_milestones(client,research):
    path, _ = research
    workspace = client.get(path).json()["data"]
    trial = dict(on=workspace["on"], consent=True, mode="replay", task="earnings", elapsed_ms=1300,
                 first_issue_ms=900, interruptions=2, repeated_decisions=1, outcome="completed", defect="none",
                 misses=2, request_id=str(uuid4()), inputs=workspace["inputs"])
    for bad in (dict(first_issue_ms=1301),dict(first_issue_ms=True),dict(interruptions=-1),dict(repeated_decisions=-1)):
        assert client.post(path+"/sessions",json={**trial, **bad}).status_code==422
    for mode in ("replay","assisted","personal","personal"):
        payload=dict(trial,mode=mode,request_id=str(uuid4()))
        for _ in range(2):
            result=client.post(path+"/sessions",json=payload).json()["data"]
    assert len(result["sessions"])==4 and result["personal_days"]==1 and result["days_left"]==4
    assert result["by_mode"]["personal"]["first_issue_count"]==2
    assert result["by_mode"]["personal"]["interruptions"]==4
    assert result["by_mode"]["personal"]["repeated_decisions"]==2
    assert result["by_mode"]["personal"]["completed"]==2 and result["by_mode"]["replay"]["misses"]==2
    assert "earnings" not in result["untried"] and "broken_source" in result["untried"]
