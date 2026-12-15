"""Selected public figures transcribed independently of the expected event labels.

SEC source links and scope in docs/reference/workflows.md. Table markup, ownership,
delivery clock and failure injections are Mock Data.
"""
from datetime import UTC, date, datetime, timedelta

import httpx
import pytest
from sqlalchemy import select

from app.models import Company, Portfolio, PortfolioHolding, ProcessingRun, Source
from app.services import earnings_monitor as watch
from app.services import earnings_sources as sources
from app.services.sec_ingestion import SecFilingMetadata
from app.services.valuation_source_refresh import run_refresh_cycle

Q1 = date(2024, 3, 31)
DAY = datetime(2024, 5, 8, 22, tzinfo=UTC)
PATH = "/daily-brief/earnings"
RELEASE = SecFilingMetadata("0001193125-24-134185", "8-K", DAY.date(), DAY.date(), "d829713d8k.htm", items="2.02,9.01")
REPORT = SecFilingMetadata("0000950170-24-055595", "10-Q", DAY.date(), Q1, "fna-20240331.htm")
NOTICE = SecFilingMetadata("0001104659-24-084012", "8-K", date(2024,7,30), None, "tm2420257d2_8k.htm", items="4.02")
FIX = SecFilingMetadata("0000950170-24-093935", "10-Q/A", date(2024,8,8), Q1, "fna-20240331.htm")


def statement(updated=False):
    # The second column deliberately represents another period.
    numbers = ["61,082", "13,842", "47,240", "(17,399)"] if updated else ["61,082", "12,186", "48,896", "(15,234)"]
    labels = ["Net revenue", "Cost of goods sold", "Gross profit", "Net loss"]
    rows = "".join(f"<tr><td>{name}</td><td>{value}</td><td>99</td></tr>" for name, value in zip(labels, numbers))
    return f"<p>(in thousands, unaudited)</p><table><tr><td>Three months ended</td></tr><tr><td>March 31,</td></tr><tr><td>2024</td><td>2023</td></tr>{rows}</table>"


def fetch(url):
    assert url.startswith("https://www.sec.gov/Archives/edgar/data/1531978/")
    if url.endswith("d829713d8k.htm"):
        return '<p>Item 2.02</p><a href="d829713dex991.htm">EX-99.1</a>'
    if url.endswith("tm2420257d2_8k.htm"):
        return "<p>Item 4.02. Non-reliance. July 30, 2024. Quarterly periods ended March 31, 2023, June 30, 2023, September 30, 2023 and March 31, 2024 should no longer be relied on</p>"
    return statement("000095017024093935" in url)


@pytest.fixture
def book(db, monkeypatch):
    co = Company(name="Paragon 28", ticker="FNA", market="US", currency="USD", cik="1531978",
                 primary_exchange="NYSE", local_symbol="FNA")
    portfolio = Portfolio(name="Mock Data earnings test")
    db.add_all([co, portfolio, Source(name="SEC EDGAR", source_type="sec")])
    db.flush()
    db.add(PortfolioHolding(portfolio_id=portfolio.id, company_id=co.id, ticker="FNA", quantity=1, as_of_date=Q1))
    db.commit()
    monkeypatch.setattr(sources, "sleep", lambda _: None)
    monkeypatch.setattr(sources, "fetch_sec_filing_text", fetch)
    return co, portfolio.user_id


def check(db, book, monkeypatch, now, listing):
    co, owner = book
    monkeypatch.setattr(sources, "discover", lambda cik: listing)
    watch.queue(db, owner, co.id, now)
    assert run_refresh_cycle(db, now=now)["processed"] == 1
    return watch.report(db, owner, now)["companies"][0]


def test_public_packet_and_quiet_interval(db, book, monkeypatch):
    changes = []
    for offset, listing in [(0,[RELEASE]), (1,[REPORT, RELEASE]), (2,[REPORT, RELEASE]),
                            (83,[NOTICE, REPORT, RELEASE]), (92,[FIX, NOTICE, REPORT, RELEASE])]:
        row = check(db, book, monkeypatch, DAY + timedelta(days=offset), listing)
        assert len(row["events"]) == 1
        changes.append(row["events"][0]["status"])
        if offset == 2:
            assert row["coverage"]["state"] == "checked_unchanged"
    assert changes == ["preliminary", "confirmed", "confirmed", "non_reliance", "changed"]
    event = row["events"][0]
    assert event["figures"] == {"revenue":61082000, "cost":13842000, "gross_profit":47240000, "net_income":-17399000}
    assert set(event["changes"]) == {"cost", "gross_profit", "net_income"}
    assert len(row["timeline"]) == 5
    assert len({item["id"] for item in row["timeline"]}) == 5
    assert [run.created_count for run in db.scalars(select(ProcessingRun).order_by(ProcessingRun.id))] == [2,1,0,1,1]


def test_bad_inputs_cannot_raise_a_clear(db, book, monkeypatch):
    assert check(db,book,monkeypatch,DAY,[REPORT])["coverage"]["state"] == "updated"
    monkeypatch.setattr(sources, "fetch_sec_filing_text", lambda url: "<html>error</html>")
    row = check(db,book,monkeypatch,DAY+timedelta(days=1),[REPORT])
    assert row["coverage"]["state"] == "partial"
    assert row["coverage"]["last_valid"] == DAY.isoformat()
    def offline(url):
        raise httpx.ReadTimeout("Mock Data outage")
    monkeypatch.setattr(sources, "fetch_sec_filing_text", offline)
    row = check(db,book,monkeypatch,DAY+timedelta(days=2),[REPORT])
    assert row["coverage"]["state"] == "failed"
    assert row["coverage"]["last_valid"] == DAY.isoformat()
    assert row["coverage"]["retryable"]
    assert len(row["timeline"]) == 1


def test_holiday_and_year_to_date(db, book):
    co, owner = book
    holiday = datetime(2024,7,4,12,tzinfo=UTC)
    assert watch.report(db,owner,holiday)["companies"][0]["coverage"]["state"] == "no_filing_due"
    with pytest.raises(ValueError):
        watch.queue(db,owner,co.id,holiday)
    assert not sources.quarter(statement().replace("Three months","Nine months"),Q1)[1]
    assert not sources.quarter(statement(),date(2024,6,30))[1]
    assert not sources.quarter(statement().replace("Gross profit","Adjusted gross profit"),Q1)[1]


def test_owner_calendar_claim_drafts_and_version_races(db,client,monkeypatch,book):
    co,owner=book
    path=PATH+f"/{co.id}"
    state=lambda:client.get(PATH).json()["data"]["companies"][0]
    assert watch.report(db,"other",DAY)["companies"]==[]
    with pytest.raises(LookupError):
        watch.queue(db,"other",co.id,DAY)
    assert client.get(PATH+"?portfolio_id=9999").status_code==404
    assert client.post(path,json={"action":"calendar","expected":"2024-05-07"}).status_code==200
    assert state()["coverage"]["lag_days"]>0
    rule=dict(metric="net_income",direction="at_least",threshold=-16000000,window=2,expires="2027-01-01")
    command=dict(action="revise",reason="Mock Data operating test",rule=rule)
    assert client.post(path,json=command).status_code==200
    assert client.post(path,json=command).status_code==409
    assert state()["verdict"]["verdict"]=="insufficient_evidence"
    version=state()["version"]
    for action in ["retain","retire"]:
        assert client.post(path,json=dict(action=action,version=version,reason="Mock Data evidence")).status_code==200
        version=state()["version"]
    assert len(state()["history"])==3
    draft=dict(action="draft",fingerprint=state()["fingerprint"])
    assert client.post(path,json=draft).json()["data"]==client.post(path,json=draft).json()["data"]
    assert client.post(path,json=dict(action="read",fingerprint="0"*64)).status_code==409
    assert client.post(path,json=dict(action="read",fingerprint=draft["fingerprint"])).status_code==200
    assert client.get(PATH).json()["data"]["scheduled"] is False
    assert client.post(path,json={"action":"retained"}).json()["data"]["id"]==0


def test_two_quarter_claim_definition_and_reliance():
    period=dict(period="2024-03-31",basis="formal",figures={"revenue":45},status="confirmed",withdrawn=False,ids=[1])
    current=dict(period,period="2024-06-30",ids=[2])
    rule=dict(metric="revenue",threshold=44,direction="at_least",window=2,requirement="formal",expires="2024-09-30")
    verdict=lambda *rows: watch.evaluate(rule,rows,date(2024,8,1),complete=True)["verdict"]
    assert verdict(current)=="insufficient_evidence"
    assert verdict(current,period)=="supports"
    assert verdict(dict(current,figures={"revenue":43}),period)=="challenges"
    for update in [dict(withdrawn=True),dict(status="non_reliance"),dict(figures={"adjusted":50}),
                   dict(basis="release"),dict(period="2024-09-30")]:
        assert verdict(dict(current,**update),period)=="insufficient_evidence"
    assert watch.evaluate(rule,[current,period],date(2024,10,1),complete=True)["verdict"]=="insufficient_evidence"


def test_unsupported_attachment_cannot_redirect(book,db,monkeypatch):
    calls=[]
    def unsafe(url):
        calls.append(url)
        return '<p>Item 2.02</p><a href="https://example.invalid/ex991.htm">99.1</a>'
    monkeypatch.setattr(sources,"fetch_sec_filing_text",unsafe)
    row=check(db,book,monkeypatch,DAY,[RELEASE])
    assert row["coverage"]["state"]=="partial"
    assert len(calls)==1 and not row["events"] and row["unresolved"]


def test_conflict_and_late_amendment_after_marking_read(book,db,monkeypatch):
    from app.schemas.earnings import EarningsAction
    co,owner=book
    row=check(db,book,monkeypatch,DAY,[REPORT,RELEASE])
    for _ in range(2):
        watch.record(db,owner,co.id,EarningsAction(action="draft",fingerprint=row["fingerprint"]),DAY)
    watch.record(db,owner,co.id,EarningsAction(action="read",fingerprint=row["fingerprint"]),DAY)
    assert not check(db,book,monkeypatch,DAY+timedelta(days=1),[REPORT,RELEASE])["unread"]
    later=check(db,book,monkeypatch,DAY+timedelta(days=92),[FIX,REPORT,RELEASE])
    assert later["unread"]==["2024-03-31"]
    assert later["events"][0]["changes"]=={"cost":1656000,"gross_profit":-1656000,"net_income":-2165000}
    monkeypatch.setattr(sources,"fetch_sec_filing_text",lambda url: statement())
    conflict=check(db,book,monkeypatch,DAY+timedelta(days=93),[FIX])
    assert conflict["events"][0]["status"]=="conflicting"


def test_empty_listing_and_disabled_provider(book,db,monkeypatch):
    co,owner=book
    row=check(db,book,monkeypatch,DAY,[])
    assert row["coverage"]["state"]=="checked_unchanged"
    assert row["timeline"]==[]
    for source in db.scalars(select(Source)):
        source.active=False
    db.commit()
    assert watch.report(db,owner,DAY)["companies"][0]["coverage"]["state"]=="not_configured"
    with pytest.raises(ValueError):
        watch.queue(db,owner,co.id,DAY)


def test_invalid_submissions_are_never_a_quiet_check(monkeypatch):
    from app.services import sec_ingestion
    monkeypatch.setattr(sec_ingestion,"fetch_public_json",lambda *a,**kw: {"filings":{"recent":{}}})
    with pytest.raises(ValueError):
        sources.discover("1531978")


def configure(db, book, mode, now=DAY, version=0):
    from app.schemas.earnings import EarningsAction
    co, owner = book
    return watch.record(db, owner, co.id, EarningsAction(action="automation", mode=mode, version=version), now)


def test_explicit_monitoring_checks_each_covered_session_once_and_drafts_only_changes(db, book, monkeypatch):
    co, owner = book
    calls = []
    assert run_refresh_cycle(db, now=DAY)["processed"] == 0
    with pytest.raises(ValueError):
        configure(db, book, "check")
    check(db, book, monkeypatch, DAY, [RELEASE])
    version = configure(db, book, "check_and_draft")
    monkeypatch.setattr(sources, "discover", lambda cik: calls.append(cik) or [REPORT, RELEASE])
    assert run_refresh_cycle(db, now=DAY)["processed"] == 0
    due = datetime(2024, 5, 9, 11, tzinfo=UTC)
    assert run_refresh_cycle(db, now=due-timedelta(seconds=1))["processed"] == 0
    assert run_refresh_cycle(db, now=due)["processed"] == 1
    assert run_refresh_cycle(db, now=due+timedelta(hours=2))["processed"] == 0
    assert run_refresh_cycle(db, now=due+timedelta(days=1))["processed"] == 1
    assert run_refresh_cycle(db, now=due+timedelta(days=2))["processed"] == 0
    assert calls == [co.cik, co.cik]
    row = watch.report(db, owner, due+timedelta(days=2))["companies"][0]
    assert row["automation"]["next_at"].startswith("2024-05-13T11:00")
    assert len(row["drafts"]) == 1 and row["drafts"][0]["coverage"]["state"] == "updated"
    assert row["coverage"]["state"] == "no_filing_due"
    assert row["unread"] and row["claim"] is None
    with pytest.raises(ValueError):
        configure(db, book, "off", due)
    configure(db, book, "off", due+timedelta(days=2), version)
    assert run_refresh_cycle(db, now=due+timedelta(days=4))["processed"] == 0


def test_changed_bytes_keep_receipts_without_reopening_read_periods_or_drafting(db, book, monkeypatch):
    from app.schemas.earnings import EarningsAction

    co, owner = book
    configure(db, book, "draft")
    first = check(db, book, monkeypatch, DAY, [REPORT, RELEASE])
    original = first["draft_id"]
    assert original and first["events"][0]["status"] == "confirmed"
    watch.record(db, owner, co.id, EarningsAction(action="read", fingerprint=first["fingerprint"]), DAY)
    configure(db, book, "check_and_draft", DAY, first["automation"]["version"])
    for offset in (1, 2):
        monkeypatch.setattr(sources, "fetch_sec_filing_text", lambda url: fetch(url) + f"<!-- render {offset} -->")
        due = DAY + timedelta(days=offset)
        assert run_refresh_cycle(db, now=due)["processed"] == 1
        row = watch.report(db, owner, due)["companies"][0]
        run = db.get(ProcessingRun, row["coverage"]["run_id"])
        assert run.status == "success" and run.created_count == 3 and run.error_count == 0
        assert row["coverage"]["state"] == "checked_unchanged"
        assert run.metadata_json["repeated_readings"] == 3 and "draft_version" not in run.metadata_json
        assert row["events"] == first["events"] and not row["unread"]
        assert [d["id"] for d in row["drafts"]] == [original]
        assert len(row["timeline"]) == 3 * (offset + 1)
        for repeat, source in zip(row["timeline"][-3:], first["timeline"]):
            assert repeat["same_fields_as"] == source["id"] and repeat["digest"] != source["digest"]
    assert watch.report(db, owner, DAY)["companies"][0]["timeline"] == first["timeline"]


def test_legacy_repeat_is_available_under_original_and_manual_cutoffs_survive(db, book, monkeypatch):
    from app.schemas.earnings import EarningsAction

    co, owner = book
    configure(db, book, "draft")
    first = check(db, book, monkeypatch, DAY, [REPORT])
    monkeypatch.setattr(sources, "fetch_sec_filing_text", lambda url: fetch(url) + "<!-- new wrapper -->")
    due = DAY + timedelta(days=1)
    row = check(db, book, monkeypatch, due, [REPORT])
    # Recreate the second automatic draft from the old worker, including its false conflict.
    old = watch._draft_details(row, due)
    old["events"] = watch.reconcile(row["timeline"])
    assert old["events"][0]["status"] == "conflicting"
    legacy = watch.Record(user_id=owner, company_id=co.id, kind="draft", identity=row["fingerprint"],
                          details=old, created_at=due, run_id=row["coverage"]["run_id"])
    db.add(legacy)
    db.commit()
    row = watch.report(db, owner, due)["companies"][0]
    assert len(row["drafts"]) == 1 and row["draft_id"] == first["draft_id"]
    assert row["events"] == first["events"] and row["drafts"][0]["repeats"] == [dict(old, id=legacy.id)]
    assert watch.record(db, owner, co.id, EarningsAction(action="draft", fingerprint=row["fingerprint"]), due) == first["draft_id"]
    assert db.get(watch.Record, legacy.id).details == old
    watch.record(db, owner, co.id, EarningsAction(action="read", fingerprint=row["fingerprint"]), due)
    after = watch.report(db, owner, due)["companies"][0]
    assert not after["draft_id"]
    watch.record(db, owner, co.id, EarningsAction(action="draft", fingerprint=after["fingerprint"]), due)
    assert len(watch.report(db, owner, due)["companies"][0]["drafts"]) == 2


def test_real_change_alongside_repeat_still_drafts_and_preserves_conflict(db, book, monkeypatch):
    configure(db, book, "draft")
    first = check(db, book, monkeypatch, DAY, [RELEASE])
    monkeypatch.setattr(sources, "fetch_sec_filing_text", lambda url: fetch(url) + "<!-- new wrapper -->")
    confirmed = check(db, book, monkeypatch, DAY+timedelta(days=1), [REPORT, RELEASE])
    assert len(confirmed["drafts"]) == 2 and confirmed["events"][0]["status"] == "confirmed"
    assert confirmed["events"][0]["figures"] == first["events"][0]["figures"]
    monkeypatch.setattr(sources, "fetch_sec_filing_text", lambda _: statement(True))
    conflict = check(db, book, monkeypatch, DAY+timedelta(days=2), [REPORT])
    assert len(conflict["drafts"]) == 3 and conflict["events"][0]["status"] == "conflicting"
    assert len(conflict["events"][0]["ids"]) == 3


def test_guidance_withdrawal_and_non_reliance_change_evidence_even_with_identical_figures(db, book, monkeypatch):
    configure(db, book, "draft")
    original = check(db, book, monkeypatch, DAY, [REPORT])
    monkeypatch.setattr(sources, "fetch_sec_filing_text", lambda url: fetch(url) + "<p>We withdraw guidance.</p>")
    withdrawn = check(db, book, monkeypatch, DAY + timedelta(days=1), [REPORT])
    assert len(withdrawn["drafts"]) == 2 and withdrawn["events"][0]["withdrawn"]
    assert withdrawn["events"][0]["figures"] == original["events"][0]["figures"]
    assert withdrawn["events"][0]["status"] == "conflicting"
    notice = check(db, book, monkeypatch, DAY + timedelta(days=83), [NOTICE])
    assert len(notice["drafts"]) == 3 and notice["timeline"][-1]["kind"] == "notice"


def test_schedule_failures_back_off_once_then_require_manual_recovery(db, book, monkeypatch):
    co, owner = book
    check(db, book, monkeypatch, DAY, [RELEASE])
    configure(db, book, "check")
    def offline(_):
        raise httpx.ReadTimeout("Mock Data timeout")
    monkeypatch.setattr(sources, "discover", offline)
    due = DAY+timedelta(days=1)
    assert run_refresh_cycle(db, now=due)["processed"] == 1
    assert run_refresh_cycle(db, now=due+timedelta(minutes=29))["processed"] == 0
    assert run_refresh_cycle(db, now=due+timedelta(minutes=30))["processed"] == 1
    assert run_refresh_cycle(db, now=due+timedelta(days=1))["processed"] == 0
    row = watch.report(db, owner, due+timedelta(days=1))["companies"][0]
    assert row["automation"]["state"] == "paused"
    assert row["coverage"]["last_valid"] == DAY.isoformat()
    assert not row["drafts"]
    recovered = check(db, book, monkeypatch, due+timedelta(days=1), [REPORT])
    assert recovered["automation"]["state"] == "planned"


def test_stopped_or_changed_company_cannot_fetch_and_options_are_private(db, book, monkeypatch):
    co, owner = book
    check(db, book, monkeypatch, DAY, [RELEASE])
    version = configure(db, book, "check")
    monkeypatch.setattr(sources, "discover", lambda _: pytest.fail("Revoked SEC access"))
    due = DAY+timedelta(days=1)
    watch.enqueue_automatic(db, due)
    configure(db, book, "off", due, version)
    assert run_refresh_cycle(db, now=due)["processed"] == 1
    assert db.scalars(select(ProcessingRun).order_by(ProcessingRun.id.desc())).first().status == "cancelled"
    assert watch.report(db, "other", due)["companies"] == []


def test_draft_only_never_requests_a_provider_and_stale_api_cannot_opt_in(db, book, client, monkeypatch):
    co, owner = book
    path = PATH + f"/{co.id}"
    assert client.post(path, json={"action":"automation"}).status_code == 409
    version = configure(db, book, "draft")
    assert client.post(path, json={"action":"automation","mode":"check_and_draft"}).status_code == 409
    assert run_refresh_cycle(db, now=DAY)["processed"] == 0
    row = check(db, book, monkeypatch, DAY, [REPORT])
    assert row["draft_id"] and row["automation"]["version"] == version
    assert run_refresh_cycle(db, now=DAY+timedelta(days=1))["processed"] == 0


def test_monitor_skips_disposed_holding_or_issuer_change_and_pauses_on_partial(db, book, monkeypatch):
    co, owner = book
    check(db, book, monkeypatch, DAY, [RELEASE])
    configure(db, book, "check_and_draft")
    position = db.scalar(select(PortfolioHolding).where(PortfolioHolding.company_id == co.id))
    position.quantity = 0
    db.commit()
    due = DAY + timedelta(days=1)
    monkeypatch.setattr(sources, "discover", lambda _: pytest.fail("Should not request a different issuer"))
    assert run_refresh_cycle(db, now=due)["processed"] == 0
    position.quantity, co.cik = 1, "345"
    db.commit()
    assert run_refresh_cycle(db, now=due)["processed"] == 0
    assert watch.report(db, owner, due)["companies"][0]["automation"]["state"] == "paused"
    co.cik = "1531978"
    db.commit()
    monkeypatch.setattr(sources, "discover", lambda _: [REPORT])
    monkeypatch.setattr(sources, "fetch_sec_filing_text", lambda _: "Mock Data incomplete report")
    assert run_refresh_cycle(db, now=due)["processed"] == 1
    row = watch.report(db, owner, due)["companies"][0]
    assert row["automation"]["state"] == "paused" and not row["drafts"]
    assert run_refresh_cycle(db, now=due + timedelta(days=1))["processed"] == 0


def release_table(dates="Quarter Ended March 31,", years=("2023","2024"), *, gross=False):
    """Mock Data. Comparative quarter and YTD share a header row and currency cells."""
    def row(label, *cells, span=2):
        return '<tr><td>'+label+'</td>'+''.join(f'<td colspan="{span}">{c}</td>' for c in cells)+'</tr>'
    return (
        "<div>Consolidated Statements of Income</div><div>(In millions, except per share data)</div><div><table>"
        + row("", dates, "Year To Date March 31,", span=4)
        + row("", *years, "2023", "2024")
        + row("Revenues", "$", "15", "$", "19", "$", "28", "$", "43", span=1)
        + row("Cost of revenues", "6", "7", "10", "14")
        + (row("Gross profit", "9", "12", "18", "29") if gross else "")
        + row("Net income", "3", "(4)", "6", "8") + "</table></div>"
    )


def test_comparative_quarters_use_dates_and_columns_without_inventing_gross_profit():
    period, figures = sources.quarter(release_table())
    assert period == Q1
    assert figures == {"revenue": 19_000_000, "cost": 7_000_000, "net_income": -4_000_000}
    table = release_table("Three Months Ended", ("March 31, 2024", "March 31, 2023"))
    assert sources.quarter(table) == (Q1, {"revenue": 15_000_000, "cost": 6_000_000, "net_income": 3_000_000})
    assert sources.quarter(release_table(gross=True))[1]["gross_profit"] == 12_000_000


@pytest.mark.parametrize("old,new", [
    ("Quarter Ended", "Six Months Ended"), ("Quarter Ended", "Adjusted Quarter Ended"),
    ("In millions", "In CAD millions"), ("In millions", "In millions of Canadian dollars"),
    ("In millions", "In billions"), ("2023", "2024"), ("19", ""),
    ("12", "11"), ("Gross profit", "Adjusted gross profit"), ("Revenues", "Adjusted revenues"),
    ("Consolidated", "Non-GAAP Consolidated"), ("<td>Net income", "<td rowspan='2'>Net income"),
])
def test_uncertain_comparisons_stay_unverified(old, new):
    assert not sources.quarter(release_table(gross=True).replace(old, new))[1]


@pytest.mark.parametrize("gap", ["cover", "release"])
def test_same_row_exhibit_links_and_recovered_extraction_keep_original_history(db, book, monkeypatch, gap):
    cover = ('<p>Item 2.02</p><table><tr><td>99.1</td><td><a href="q1pr.htm">Press</a>'
             '<a href="q1pr.htm">Release</a></td></tr><tr><td>99.2</td><td><a href="other.htm">Other</a></td></tr></table>')
    calls = []

    def filing(url):
        calls.append(url)
        if url.endswith("d829713d8k.htm"):
            return cover
        assert url.endswith("q1pr.htm")
        return "<h1>Mock Data earnings</h1>" + release_table()
    monkeypatch.setattr(sources, "fetch_sec_filing_text", filing)
    configure(db, book, "draft")
    with monkeypatch.context() as context:
        if gap == "cover":
            parse = sources.tree
            context.setattr(sources, "tree", lambda html: parse(html.replace("99.1", "unidentified")))
        else:
            context.setattr(sources, "quarter", lambda *_: (None, {}))
        first = check(db, book, monkeypatch, DAY, [RELEASE])
    assert first["coverage"]["state"] == "partial" and len(calls) == (1 if gap == "cover" else 2)
    assert not first["drafts"] and not first["automation"]["can_enable"]
    old = first["unresolved"][0]
    second = check(db, book, monkeypatch, DAY+timedelta(days=1), [RELEASE])
    assert second["coverage"]["state"] == "updated" and second["automation"]["can_enable"]
    previous = next(r for r in second["timeline"] if r["id"] == old)
    current = next(r for r in second["timeline"] if r.get("reprocessed_from") == old)
    assert current["reprocessed_from"] == old == previous["id"]
    assert previous["issue"] and previous["reprocessed_by"] == current["id"]
    release = second["timeline"][-1]
    assert release["missing"] == ["gross_profit"] and second["unresolved"] == [release["id"]]
    assert len(second["drafts"]) == 1 and second["events"][0]["status"] == "preliminary"
    third = check(db, book, monkeypatch, DAY+timedelta(days=2), [RELEASE])
    assert third["coverage"]["state"] == "checked_unchanged"
    assert third["timeline"] == second["timeline"] and len(third["drafts"]) == 1
    assert watch.report(db, book[1], DAY)["companies"][0]["timeline"] == first["timeline"]


def test_competing_links_in_a_single_exhibit_row_are_not_followed(monkeypatch):
    urls = []

    def fetch_cover(url):
        urls.append(url)
        return '<p>Item 2.02</p><table><tr><td>99.1</td><td><a href="a.htm">A</a><a href="b.htm">B</a></td></tr></table>'
    monkeypatch.setattr(sources, "fetch_sec_filing_text", fetch_cover)
    receipts = sources.capture("1531978", RELEASE)
    assert len(urls) == 1 and receipts[0]["issue"]

def test_comparative_statement_split_dates_and_footnotes():
    table = release_table("Three Months Ended", ("2024", "2023"), gross=True)
    years = '<tr><td></td><td colspan="2">2024'
    dates = '<tr><td></td><td colspan="2">March 31,</td><td colspan="2">April 1,</td></tr>'
    table = table.replace(years, dates + years).replace("Revenues", "Total net sales (1)")
    table = table.replace("Cost of revenues", "Total cost of sales").replace("Gross profit", "Gross margin")
    table = table.replace("In millions, except per share data", "In millions, except shares in thousands")
    assert sources.quarter(table) == (Q1, {
        "revenue": 15_000_000, "cost": 6_000_000, "gross_profit": 9_000_000, "net_income": 3_000_000,
    })
    assert not sources.quarter(table, date(2023,4,1))[1]
    assert not sources.quarter(table + release_table())[1]


def test_release_period_must_fit_filing_date(monkeypatch):
    monkeypatch.setattr(sources, "sleep", lambda _: None)
    for years in [("2024","2025"), ("2022","2023")]:
        def response(url):
            if url.endswith("d829713d8k.htm"):
                return '<p>Item 2.02</p><a href="ex991.htm">99.1</a>'
            return "<p>Mock Data earnings</p>" + release_table(years=years)
        monkeypatch.setattr(sources, "fetch_sec_filing_text", response)
        release = sources.capture("1531978", RELEASE)[-1]
        assert release["issue"] and not release["period"] and not release["figures"]
