from datetime import UTC, date, datetime, timedelta

from sqlalchemy import event

from app.models import Alert, Company, Portfolio, PortfolioHolding, User
from app.models.dcf import ValuationSetupDraft
from app.models import Event, ProcessingRun, RawDocument, Source
from app.models.thesis_note import ThesisNote, ThesisAssumption, EventThesisImpact


def setup(db):
    first = Company(ticker="QONE", name="Mock Data held")
    second = Company(ticker="QTWO", name="Mock Data unheld")
    db.add_all([first, second, User(id="queue-other", email="queue-other@example.invalid")]); db.flush()
    own = Portfolio(name="Mock Data selected holdings", base_currency="USD")
    other = Portfolio(name="Mock Data private portfolio", user_id="queue-other", base_currency="USD")
    db.add_all([own, other]); db.flush()
    db.add(PortfolioHolding(portfolio_id=own.id, company_id=first.id, ticker=first.ticker,
        quantity=2, average_cost=0, currency="USD", as_of_date=date.today()))
    for company in (first, second):
        db.add(Alert(company_id=company.id, alert_type="mock", title="Mock Data owned alert", review_status="unreviewed"))
    db.add(Alert(company_id=first.id, user_id="queue-other", alert_type="mock", title="PRIVATE HIDDEN", review_status="unreviewed"))
    db.add(ValuationSetupDraft(company_id=first.id, user_id="queue-other", status="draft"))
    db.commit()
    return own, other, first


def test_queue_owner_scope_holdings_filter_counts_and_read_only(client, db):
    own, other, first = setup(db)
    before = db.query(Alert).count()
    response = client.get(f"/review-queue?portfolio_id={own.id}")
    assert response.status_code == 200, response.text
    data = response.json()["data"]
    assert data["total"] == data["returned"] == data["counts"]["needs_review"] == 1
    assert data["items"][0]["company_id"] == first.id
    assert "PRIVATE HIDDEN" not in response.text
    assert client.get(f"/review-queue?portfolio_id={other.id}").status_code == 404
    assert db.query(Alert).count() == before
    assert client.get("/review-queue?state=resolved").status_code == 422
    assert client.get("/review-queue?limit=101").status_code == 422


def test_queue_has_stable_identity_bounded_results_and_query_count(client, db):
    setup(db)
    now = datetime.now(UTC)
    for i in range(130):
        db.add(Alert(alert_type="mock", title=f"Mock Data item {i}", review_status="unreviewed",
            created_at=now - timedelta(minutes=i)))
    db.commit()
    statements = []
    def capture(conn, cursor, statement, params, context, executemany):
        statements.append(statement)
    event.listen(db.get_bind(), "before_cursor_execute", capture)
    try:
        response = client.get("/review-queue?limit=5")
    finally:
        event.remove(db.get_bind(), "before_cursor_execute", capture)
    assert response.status_code == 200, response.text
    data = response.json()["data"]
    assert data["total"] == 132 and data["returned"] == 5 and data["truncated"]
    assert len(statements) <= 14
    assert all(s.lstrip().upper().startswith("SELECT") for s in statements)
    again = client.get("/review-queue?limit=5").json()["data"]
    assert [i["identity"] for i in data["items"]] == [i["identity"] for i in again["items"]]
    dates = [datetime.fromisoformat(i["relevant_at"].replace("Z", "+00:00")) for i in data["items"]]
    assert dates == sorted(dates, reverse=True)


def test_queue_keeps_thesis_permissions_and_public_failure_scope(client, db):
    _, _, company = setup(db)
    event = Event(company_id=company.id, title="Mock Data public event", event_type="filing", information_speed="slow")
    db.add(event); db.flush()
    for owner in ("admin_user_id_fallback", "queue-other"):
        note = ThesisNote(user_id=owner, company_id=company.id, title=f"Mock Data {owner}", thesis_text="Mock Data")
        db.add(note); db.flush()
        assumption = ThesisAssumption(thesis_note_id=note.id, description="Mock Data assumption")
        db.add(assumption); db.flush()
        db.add(EventThesisImpact(event_id=event.id, thesis_assumption_id=assumption.id,
            impact_classification="Weakens", rationale="Mock Data interpretation", review_status="unreviewed"))
    db.add_all([ProcessingRun(run_type="mock_public", source_type="sec", company_id=company.id,
        started_at=datetime.now(UTC), status="partial", error_details_json={"private": "MUST NOT LEAK"}),
        ProcessingRun(run_type="mock_private_ai", source_type="ai", started_at=datetime.now(UTC), status="failed")])
    db.commit()
    response = client.get("/review-queue")
    assert response.status_code == 200, response.text
    data = response.json()["data"]
    thesis = [row for row in data["items"] if row["domain"] == "thesis"]
    assert len(thesis) == 1 and "note_id=" in thesis[0]["href"]
    assert "queue-other" not in response.text and "MUST NOT LEAK" not in response.text
    assert data["counts"]["waiting_for_source"] == 1


def test_queue_clears_only_the_later_completed_matching_source_retry(client, db):
    own, _, company = setup(db)
    other = db.query(Company).filter(Company.ticker == "QTWO").one()
    first = datetime.now(UTC) - timedelta(hours=3)
    db.add_all([Source(name=n, source_type="sec") for n in ("Mock Data filings A", "Mock Data filings B")])
    db.flush()
    sources = list(db.query(Source).filter(Source.name.in_(("Mock Data filings A", "Mock Data filings B"))).order_by(Source.id))
    base = {"mode": "recent", "form_types": ["10-K"], "filing_year": 2025, "limit": 10, "download_text": True}

    def run(start, status, *, source=None, issuer=None, run_type="sec_ingestion", metadata=None, finish=None, errors=0):
        item = ProcessingRun(run_type=run_type, source_type="sec",
            company_id=(issuer or company).id, source_id=(source or sources[0]).id,
            started_at=first + timedelta(minutes=start),
            finished_at=first + timedelta(minutes=start + 1 if finish is None else finish),
            status=status, error_count=errors, metadata_json=metadata if metadata is not None else base)
        db.add(item)
        db.flush()
        return item

    failure = run(10, "failed")
    run(5, "success", finish=15)  # An earlier in-flight operation is not a subsequent retry.
    run(11, "success", source=sources[1])
    run(12, "success", issuer=other)
    run(13, "completed", metadata={**base, "form_types": ["10-Q"]})
    run(14, "success", metadata={**base, "filing_year": 2024})
    run(15, "success", metadata={**base, "user_id": "queue-other"})
    run(16, "success", run_type="sec_xbrl_extraction")
    run(17, "success", metadata={**base, "user_id": own.user_id})
    run(18, "completed", finish=300)  # A future completion cannot be known yet.
    partial = run(19, "partial_success", errors=1)
    private = run(20, "failed", metadata={**base, "user_id": "queue-other"})
    mine = run(21, "failed", metadata={**base, "user_id": own.user_id})
    dirty_success = run(23, "success", errors=1)
    db.commit()
    url = f"/review-queue?state=waiting_for_source&portfolio_id={own.id}"
    before = client.get(url).json()["data"]
    assert {r["record_id"] for r in before["items"]} == {failure.id, partial.id, mine.id, dirty_success.id}
    assert next(r for r in before["items"] if r["record_id"] == mine.id)["permission_scope"] == "owned"
    assert before["counts"]["waiting_for_source"] == 4

    success = run(25, "success")
    later = run(30, "failed")
    db.commit()
    after = client.get(url).json()["data"]
    assert [r["record_id"] for r in after["items"]] == [later.id, mine.id]
    assert after["counts"]["waiting_for_source"] == after["total"] == 2
    assert private.id not in [r["record_id"] for r in after["items"]]
    assert db.get(ProcessingRun, failure.id).status == "failed"
    assert db.get(ProcessingRun, partial.id).status == "partial_success"
    assert db.get(ProcessingRun, success.id).status == "success"


def test_ambiguous_legacy_feed_and_distinct_fingerprints_stay_pending(client, db):
    from app.services.source_retry_scope import retry_scope
    _, _, company = setup(db)
    source = Source(name="Mock Data feeds", source_type="rss")
    db.add(source)
    db.flush()
    start = datetime.now(UTC) - timedelta(hours=2)
    keys = [None, retry_scope("rss_feed", "https://example.invalid/feed-a"),
            retry_scope("rss_feed", "https://example.invalid/feed-b")]
    def add(i, state, key):
        item = ProcessingRun(run_type="rss_ingestion", source_type="rss", source_id=source.id, company_id=company.id,
            started_at=start + timedelta(minutes=i), finished_at=start + timedelta(minutes=i, seconds=5),
            status=state, metadata_json={"retry_scope_sha256": key} if key else None)
        db.add(item)
        db.flush()
        return item.id
    pending = [add(i, "failed", key) for i, key in enumerate(keys)]
    add(5, "success", None)
    add(6, "success", keys[1])
    db.commit()
    result = client.get("/review-queue?state=waiting_for_source").json()["data"]
    assert {r["record_id"] for r in result["items"]} == {pending[0], pending[2]}


def test_known_public_connectivity_probe_requires_the_matching_identity_or_fixed_series(client, db):
    start = datetime.now(UTC) - timedelta(hours=1)
    def probe(i, provider, status, identity=None, evidence=None):
        row = ProcessingRun(run_type="provider_connectivity_probe", source_type=provider, status=status,
            started_at=start + timedelta(minutes=i), finished_at=start + timedelta(minutes=i, seconds=2),
            error_count=int(status == "failed"), metadata_json={"is_mock": False, "identity": identity, "evidence": evidence or {}})
        db.add(row)
        db.flush()
        return row.id
    apple = {"market": "US", "exchange": "XNAS", "ticker": "AAPL"}
    other = {**apple, "ticker": "META"}
    sec = probe(0, "sec", "failed", apple)
    fred = probe(1, "fred", "failed")
    probe(2, "sec", "success", other)
    probe(3, "fred", "success", evidence={"series_id": "DGS2"})
    db.commit()
    def pending():
        return {r["record_id"] for r in client.get("/review-queue?state=waiting_for_source").json()["data"]["items"]}
    assert pending() == {sec, fred}
    probe(4, "sec", "success", apple)
    probe(5, "fred", "success", evidence={"series_id": "DGS10"})
    db.commit()
    assert pending() == set()


def test_inbox_pages_filter_domains_preserve_scope_and_target_exact_candidates(db, client):
    from app.models import FinancialExtractionCandidate
    own, other, first = setup(db)
    source = Source(name="Mock Data inbox", source_type="manual", active=True)
    db.add(source)
    db.flush()
    document = RawDocument(company_id=first.id, source_id=source.id, title="Mock Data", document_type="manual",
                           content_hash="mock-inbox-items")
    db.add(document)
    db.flush()
    now = datetime.now(UTC) - timedelta(minutes=1)
    for i in range(13):
        db.add(FinancialExtractionCandidate(company_id=first.id, raw_document_id=document.id, metric_code="cash",
            reported_label="Cash", value=i, source_text="Mock Data", fiscal_year=2000+i, updated_at=now))
    db.commit()
    path = f"/review-queue?portfolio_id={own.id}&state=needs_review&limit=6"
    pages = [client.get(path + f"&page={i}").json()["data"] for i in range(1, 5)]
    assert [p["returned"] for p in pages] == [6, 6, 2, 0]
    assert [p["has_next"] for p in pages] == [True, True, False, False]
    assert all(p["total"] == 14 for p in pages)
    rows = [row for p in pages for row in p["items"]]
    assert len({r["identity"] for r in rows}) == 14
    assert all(r["href"].endswith(f"#candidate-{r['record_id']}") for r in rows if r["domain"] == "financial")
    alerts = client.get(path + "&domain=alert").json()["data"]
    assert alerts["total"] == 1 and alerts["domain_counts"]["financial"] == 13
    assert alerts["items"][0]["href"].startswith("/alerts/")
    assert client.get(path + "&domain=unknown").status_code == 422
    assert client.get(path + "&page=0").status_code == 422


def test_personal_brief_limits_by_owner_materiality_and_captured_window(client, db):
    from app.models.daily_brief import DailyBrief
    from app.models.research_list import CompanyResearchList, CompanyResearchListMember
    own, other, first = setup(db)
    second = db.query(Company).filter_by(ticker="QTWO").one()
    now = datetime.now(UTC)
    cutoff = now - timedelta(hours=6)
    db.add(DailyBrief(user_id=own.user_id, title="Mock Data brief", summary="Mock Data", brief_date=now.date(),
        payload_json={"public_coverage":{"window_end_inclusive": cutoff.isoformat()}},
        review_status="reviewed", created_at=cutoff, reviewed_at=now))
    research = CompanyResearchList(user_id=other.user_id, name="Hidden", name_key="hidden", version=1,
        archived=False, created_at=now, updated_at=now)
    db.add(research)
    db.flush()
    db.add(CompanyResearchListMember(list_id=research.id, company_id=second.id, position=1))
    for issuer, title, hours, priority in [(first,"held",2,80), (second,"other",1,100), (first,"low",1,2),
                                          (first,"old",7,99), (first,"future",-1,99)]:
        db.add(Event(company_id=issuer.id, title="Mock Data "+title, information_speed="fast", event_type="earnings",
                     priority_score=priority, created_at=now-timedelta(hours=hours)))
    db.commit()
    url = "/daily-brief/focus"
    response = client.get(url)
    assert response.status_code == 200, response.text
    data = response.json()["data"]
    assert data["company_count"] == 1
    assert [e["title"] for e in data["events"]] == ["Mock Data held"]
    assert data["events"][0]["reasons"] == ["Holding"]
    assert data["events"][0]["claim_type"] == "Mock Data"
    assert data["decision_count"] == 1 and data["decisions"][0]["href"].startswith("/alerts/")
    assert "PRIVATE HIDDEN" not in response.text
    assert client.get(url+f"?portfolio_id={other.id}").status_code == 404
    research.user_id = own.user_id
    db.commit()
    assert client.get(url).json()["data"]["company_count"] == 2
    assert client.get(url+f"?portfolio_id={own.id}").json()["data"]["company_count"] == 1
    assert db.query(DailyBrief).count() == 1


def test_local_ranking_requires_owned_examples_honors_priority_and_keeps_records(client, db):
    own, other, first = setup(db)
    now = datetime.now(UTC)

    def add(kind, priority, owner=None):
        event = Event(company_id=first.id, title="Mock Data "+kind+(" prior" if owner else ""), information_speed="fast",
            event_type=kind, priority_score=priority, created_at=now-timedelta(days=12 if owner else 1))
        db.add(event)
        db.flush()
        if owner:
            db.add(Alert(company_id=first.id, event_id=event.id, user_id=owner, alert_type="manual",
                review_status="useful" if kind=="guidance" else "not_useful", reviewed_at=now, title="Mock Data training"))
        return event.id

    lower, higher, protected = add("guidance", 74), add("promotion", 79), add("promotion",80)
    for _ in range(3):
        add("promotion", 70, other.user_id)
        add("guidance", 70, own.user_id)
    db.commit()
    url = "/daily-brief/focus"
    cold = client.get(url).json()["data"]
    assert cold["training_count"] == 3 and not cold["personalized"]
    assert [r["id"] for r in cold["events"]] == [protected, higher, lower]
    for _ in range(3):
        add("promotion", 62, own.user_id)
    db.commit()
    result = client.get(url).json()["data"]
    assert result["training_count"] == 6 and not result["personalized"]
    assert result["mock_training_count"] == 6
    assert [r["id"] for r in result["events"]] == [protected, higher, lower]
    assert [r["proposed_rank"] for r in result["events"]] == [1,3,2]
    assert result["events"][2]["priority"] == 74 and result["events"][2]["effect"]
    assert result["events"] == client.get(url).json()["data"]["events"]
    assert db.get(Event, higher).priority_score == 79
    assert db.query(Alert).filter(Alert.user_id==other.user_id).count() == 4


def test_ranking_separates_mock_feedback_and_deduplicates_labels(client, db):
    own, _, first = setup(db)
    first.name = "Held company"
    db.add(Event(company_id=first.id, title="Current statement", event_type="disclosure",
                 information_speed="fast", priority_score=60))
    for idx in range(6):
        row = Event(company_id=first.id, title=f"Mock Data {idx}", event_type="disclosure",
                    information_speed="fast", priority_score=20)
        db.add(row)
        db.flush()
        db.add(Alert(company_id=first.id, user_id=own.user_id, event_id=row.id, title="Mock Data",
                     review_status="useful" if idx % 2 else "false_positive", alert_type="manual"))
    db.commit()
    url = "/daily-brief/focus"
    cold = client.get(url).json()["data"]
    assert not cold["personalized"] and cold["training_count"] == 0
    example = Event(company_id=first.id, title="Reported development", event_type="disclosure",
                    information_speed="fast", priority_score=80)
    db.add(example)
    db.flush()
    for idx in range(8):
        db.add(Alert(company_id=first.id, user_id=own.user_id, event_id=example.id, title="Repeated alert",
                     review_status="useful" if idx % 2 else "false_positive", alert_type="manual"))
    db.commit()
    report = client.get(url).json()["data"]
    assert report["training_count"] == 1 and not report["personalized"]
    assert report["events"][0]["alert_id"] is not None


def test_decisions_reconcile_pages_and_reject_changes_and_wrong_scope(client, db):
    own, other, first = setup(db)
    endpoint = "/review-queue?view=decisions&state=needs_review&limit=1"
    first_page = client.get(endpoint).json()["data"]
    assert first_page["group_total"] == first_page["total"] == first_page["critical_count"] == 2
    assert first_page["groups"][0]["members"][0]["company_id"] == first.id
    assert first_page["groups"][0]["reasons"] and first_page["policy_version"]
    cursor = first_page["cursor"]
    second = client.get(endpoint + f"&page=2&cursor={cursor}").json()["data"]
    assert second["captured_at"] == first_page["captured_at"]
    actual = [item["identity"] for page in (first_page, second) for group in page["groups"] for item in group["members"]]
    expected = client.get("/review-queue?state=needs_review").json()["data"]
    assert len(set(actual)) == len(actual) == 2
    assert set(actual) == {r["identity"] for r in expected["items"]}
    assert client.get(endpoint + f"&portfolio_id={other.id}").status_code == 404
    assert client.get(endpoint + f"&cursor={cursor}&portfolio_id={own.id}").status_code == 409
    db.query(Alert).filter(Alert.company_id == first.id).update({"review_status":"reviewed"})
    db.commit()
    assert client.get(endpoint + f"&cursor={cursor}&page=2").status_code == 409
    empty = client.get(endpoint + f"&portfolio_id={own.id}").json()["data"]
    assert empty["total"] == 0 and empty["groups"] == [] and not empty["has_next"]


def test_inbox_activity_is_versioned_user_scoped_and_never_hides_an_alert(client, db):
    from app.models import ReviewActivity
    own, _, first = setup(db)
    path = f"/review-queue?view=decisions&portfolio_id={own.id}&state=needs_review"
    report = client.get(path).json()["data"]
    group = report["groups"][0]
    change = dict(group_id=group["group_id"], cursor=report["cursor"], view="decisions",
        state="needs_review", portfolio_id=own.id, expected_version=0, action="defer", reason="Check the filing",
        hours=3, limit=50)
    assert client.post("/review-queue/activity", json=change).status_code == 200
    assert client.post("/review-queue/activity", json=change).status_code == 409
    deferred = client.get(path).json()["data"]
    assert deferred["total"] == 1 and deferred["critical_count"] == 1
    assert deferred["groups"][0]["deferred_until"] and deferred["activity_version"] == 1
    assert deferred["position"]["group_id"] == group["group_id"]
    saved = db.query(ReviewActivity).one()
    assert saved.user_id == own.user_id and saved.reason == "Check the filing"
    assert saved.scope_json["policy_version"] == report["policy_version"]
    assert saved.scope_json["reasons"] == group["reasons"]
    assert client.post("/review-queue/activity", json={**change, "hours":0}).status_code == 422
    assert client.post("/review-queue/activity", json={**change, "reason":"  "}).status_code == 422
    alert = db.get(Alert, group["members"][0]["record_id"])
    alert.title = "Mock Data replacement"
    db.commit()
    assert client.get(path).json()["data"]["groups"][0]["deferred_until"] is None


def test_source_gaps_exclude_private_and_unheld_runs(client, db):
    own, other, first = setup(db)
    for issuer, metadata in [(first.id, {}), (first.id, {"user_id": other.user_id}), (None, {})]:
        db.add(ProcessingRun(company_id=issuer, metadata_json=metadata, source_type="sec",
            run_type="sec_ingestion", status="skipped", started_at=datetime.now(UTC) - timedelta(hours=2)))
    db.commit()
    result = client.get(f"/review-queue?portfolio_id={own.id}&view=decisions").json()["data"]
    assert result["source_status"] == "partial"
    assert result["skipped_run_ids"] == [db.query(ProcessingRun).order_by(ProcessingRun.id).first().id]
    assert result["total"] == 1


def test_inbox_deferral_expiry_invalidates_old_order_and_keeps_history(client, db):
    from app.models import ReviewActivity
    own, _, _ = setup(db)
    url = f"/review-queue?view=decisions&portfolio_id={own.id}&state=needs_review"
    initial = client.get(url).json()["data"]
    change = dict(group_id=initial["groups"][0]["group_id"], cursor=initial["cursor"], view="decisions",
        state="needs_review", portfolio_id=own.id, expected_version=0, action="defer",
        reason="Await source", hours=1)
    assert client.post("/review-queue/activity", json=change).status_code == 200
    deferred = client.get(url).json()["data"]
    resume = {**change, "action": "resume", "hours": None, "reason": None,
              "expected_version": 1, "cursor": deferred["cursor"]}
    assert client.post("/review-queue/activity", json=resume).status_code == 200
    resumed = client.get(url).json()["data"]
    assert resumed["groups"][0]["deferred_until"] is None
    assert client.post("/review-queue/activity", json={**change, "expected_version": 2,
        "cursor": resumed["cursor"]}).status_code == 200
    events = db.query(ReviewActivity).order_by(ReviewActivity.sequence).all()
    assert [(event.action, event.prior_action) for event in events] == [
        ("defer", None), ("resume", "defer"), ("defer", "resume")]
    previous = client.get(url).json()["data"]
    events[-1].expires_at = datetime.now(UTC) - timedelta(seconds=2)
    db.commit()
    assert client.get(url + "&cursor=" + previous["cursor"]).status_code == 409
    assert client.get(url).json()["data"]["groups"][0]["deferred_until"] is None
