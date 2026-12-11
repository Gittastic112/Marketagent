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
