"""Mock Data. Tested bridges describe a specific scope and cannot replace full debt or reinvestment."""
from app.services.input_bridges import debt_bridge, trade_change, claim_status


def balance(values, day="2026-09-26"):
    return {key:dict(amount=value,unit="USD",concept=key,instant=day,entity="1",fact_id=key)
            for key,value in values.items()}


def test_term_note_prevents_double_counting_and_mixed_funding():
    facts = balance({"CommercialPaper":2, "LongTermDebt":10, "LongTermDebtCurrent":3,
        "LongTermDebtNoncurrent":7,"FinanceLeaseLiabilityCurrent":1,"FinanceLeaseLiabilityNoncurrent":2,
        "OperatingLeaseLiabilityCurrent":4,"OperatingLeaseLiabilityNoncurrent":5})
    report = debt_bridge(facts,"USD")
    assert report["amount"] == 15 and report["residual"] == 0 and report["operating_leases"] == 9
    assert "LongTermDebt" not in report["included"]
    for code in ("DebtCurrent","ShortTermBorrowings","NetDebt","DebtIncludingLeases"):
        assert debt_bridge({**facts,**balance({code:12})},"USD")["amount"] is None
    assert debt_bridge({k:v for k,v in facts.items() if k!="LongTermDebt"},"USD")["amount"] is None
    assert debt_bridge(facts,"EUR")["amount"] is None
    assert debt_bridge({**facts,**balance({"LongTermDebt":20})},"USD")["residual"] == 10


def test_comparable_operating_assets_and_opposite_cash_flow_sign():
    values = {"InventoryNet":4,"AccountsReceivableNetCurrent":15,"AccountsPayableCurrent":7}
    prior = balance(values,"2025-09-27")
    current = balance({**values,"InventoryNet":7,"CashAndCashEquivalentsAtCarryingValue":1000})
    result = trade_change(prior,current,"USD")
    assert (result["opening"],result["closing"],result["change"],result["cash_effect"]) == (12,15,3,-3)
    assert trade_change({},current,"USD")["change"] is None
    assert trade_change(prior,current,"USD", acquisition=True)["change"] is None
    assert trade_change(prior,current,"USD", reclassified=True)["cash_effect"] is None
    current["InventoryNet"]["unit"]="EUR"
    assert trade_change(prior,current,"USD")["change"] is None


def test_awards_and_claims_require_real_evidence_and_one_dilution_treatment():
    assert not claim_status("employee_options_value",0,False,False)["supported"]
    assert not claim_status("employee_options_value",10,True,True)["supported"]
    assert claim_status("minority_interests",0,True,False)["supported"]
    assert not claim_status("preferred_stock",0,False,False)["supported"]


def test_saved_balances_explain_scopes_without_filling_missing_investments():
    from app.services.input_bridges import compare_balances
    cash = "CashAndCashEquivalentsAtCarryingValue"
    short = "MarketableSecuritiesCurrent"
    long = "MarketableSecuritiesNoncurrent"
    closing = balance({cash: 8, short: 4, long: 0})
    opening = balance({cash: 7, short: 6, long: 3}, "2025-09-27")
    rows = compare_balances(opening, closing, "USD", 12, 2)
    assert [r["difference"] for r in rows] == [-4, 0, 0, None]
    assert [r["movement"] for r in rows] == [1, -1, -4, None]
    assert rows[2]["fact_ids"] == [cash, short, long]
    assert rows[2]["prior_ids"] == [cash, short, long]
    del closing[long]
    assert compare_balances(opening, closing, "USD", 12, None)[2]["amount"] is None
    closing[short]["entity"] = "2"
    assert compare_balances(opening, closing, "USD", 12, None)[1]["difference"] is None
    opening[cash]["entity"] = "5"
    assert compare_balances(opening, closing, "USD", None, None)[0]["movement"] is None
    assert compare_balances({}, closing, "USD", None, None)[0]["difference"] is None


def test_debt_movement_requires_both_notes_and_consecutive_periods():
    from app.services.input_bridges import compare_balances
    amounts = {"CommercialPaper": 1, "LongTermDebtCurrent": 4, "LongTermDebtNoncurrent": 8,
               "FinanceLeaseLiabilityCurrent": 1, "FinanceLeaseLiabilityNoncurrent": 2, "LongTermDebt": 12}
    close = balance(amounts)
    for date, note, expected in [("2025-09-27", 12, 1), ("2024-09-28", 12, None), ("2025-09-27", 11, None)]:
        prior = balance({**amounts, "CommercialPaper": 0, "LongTermDebt": note}, date)
        line = compare_balances(prior, close, "USD", None, 0)[3]
        assert line["movement"] == expected and line["difference"] == 16
        assert bool(line["prior_ids"]) == (expected is not None)
