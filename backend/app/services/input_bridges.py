"""Scope-specific balance diagnostics. Never substitute partial totals into a DCF."""
from datetime import date

LOANS = ["CommercialPaper", "LongTermDebtCurrent", "LongTermDebtNoncurrent"]
FINANCE = ["FinanceLeaseLiabilityCurrent", "FinanceLeaseLiabilityNoncurrent"]
OPERATING = ["OperatingLeaseLiabilityCurrent", "OperatingLeaseLiabilityNoncurrent"]
TRADE = ["AccountsReceivableNetCurrent", "InventoryNet", "AccountsPayableCurrent"]


def _same_basis(rows, names, currency):
    return (all(name in rows and rows[name]["unit"] == currency and rows[name]["concept"] == name
                and rows[name]["amount"] >= 0 for name in names)
            and len({(rows[name]["instant"], rows[name]["entity"]) for name in names}) == 1)


def debt_bridge(rows, currency):
    included = LOANS + FINANCE
    note = "LongTermDebt"
    ambiguous = sorted(set(rows) & {"DebtCurrent", "ShortTermBorrowings", "NetDebt", "DebtIncludingLeases"})
    required = [*included, note]
    result = dict(policy="gross-carrying-debt-v1", included=included, excluded=[note,*OPERATING,*ambiguous],
        amount=None, residual=None, operating_leases=None, missing=[k for k in required if k not in rows],
        reason="Require same-date gross components, a separate term-debt note and explicit finance lease balances.")
    if _same_basis(rows, OPERATING, currency):
        result["operating_leases"] = sum(rows[k]["amount"] for k in OPERATING)
    if ambiguous:
        result["reason"] = "Resolve overlapping, net or lease-inclusive financing lines before adding components."
    elif _same_basis(rows, required, currency):
        residual = rows[note]["amount"] - sum(rows[k]["amount"] for k in LOANS[1:])
        result.update(residual=residual,reason="The term-debt note does not reconcile to current and noncurrent maturities.")
        if not residual:
            result.update(amount=sum(rows[k]["amount"] for k in included),
                reason="Period-end carrying subtotal only. Check other financing, subsequent flows and lease treatment before valuation.")
    return result


def trade_change(opening, closing, currency, *, acquisition=False, reclassified=False):
    result = dict(policy="trade-balances-v1", included=TRADE, opening=None, closing=None, change=None,
        opening_date=None, closing_date=None, cash_effect=None,
        reason="Two comparable annual periods with receivables, inventory and payables are required.")
    if acquisition or reclassified:
        return dict(result, reason="Isolate acquisitions or changes in classification before calculating a comparable change.")
    if not all(_same_basis(rows, TRADE, currency) for rows in (opening, closing)):
        return result
    first, last = opening[TRADE[0]], closing[TRADE[0]]
    if first["entity"] != last["entity"] or not 350 <= (date.fromisoformat(last["instant"]) -
            date.fromisoformat(first["instant"])).days <= 380:
        return result
    def amount(rows):
        return rows[TRADE[0]]["amount"] + rows[TRADE[1]]["amount"] - rows[TRADE[2]]["amount"]
    change = amount(closing) - amount(opening)
    return dict(result,opening=amount(opening),closing=amount(closing),opening_date=first["instant"],
        closing_date=last["instant"],change=change,cash_effect=-change,
        reason="Trade balances only. Excludes cash, financing, tax and other accruals. Check acquisitions and reclassifications. Do not add to sales-to-capital reinvestment.")


ACTIONS = {
    "employee_options_value": "Locate the awards note and reconcile outstanding grants, strikes, lives and valuation inputs. Expense cannot establish award value.",
    "minority_interests": "Check subsidiary ownership and redeemable claims. A missing balance cannot support zero.",
    "preferred_stock": "Verify the parent charter, issuances and outstanding liquidation rights on the selected date.",
    "ebit": "Reconcile operating income to the consolidated income statement and competing extraction units.",
    "depreciation": "Check the full depreciation and amortization line. Intangible amortization alone is incomplete.",
    "debt": "Reconcile gross maturities, paper and leases with the financing notes and subsequent changes.",
    "change_in_nwc": "Obtain both operating balance sets and explain scope changes and the cash-flow sign.",
}


def claim_status(metric, amount, sourced, diluted):
    if metric == "employee_options_value" and diluted:
        return dict(supported=False, reason=ACTIONS[metric] +
                    " Reconcile awards already reflected in diluted shares before a separate deduction.")
    if not sourced or amount is None:
        return dict(supported=False, reason=ACTIONS[metric])
    return dict(supported=True, reason="A recorded source exists. Check its scope and valuation date.")


def compare_balances(opening, closing, currency, cash, debt):
    """Compare definitions separately. Neither equality nor a net movement establishes intent or flows."""
    from app.services.filing_balance_context import CASH

    short, long = "MarketableSecuritiesCurrent", "MarketableSecuritiesNoncurrent"
    scopes = [
        ("Cash and equivalents", [CASH], cash),
        ("Cash plus current securities", [CASH, short], cash),
        ("Cash plus current and noncurrent securities", [CASH, short, long], cash),
        ("Carrying debt including finance leases", [*LOANS, *FINANCE, "LongTermDebt"], debt),
    ]
    results = []
    for name, names, saved in scopes:
        def amount(rows):
            if not _same_basis(rows, names, currency):
                return None
            if names[0] == CASH:
                return sum(rows[key]["amount"] for key in names)
            return debt_bridge(rows, currency)["amount"]

        current, prior = amount(closing), amount(opening)
        first, last = opening.get(names[0]), closing.get(names[0])
        if (current is None or prior is None or first["entity"] != last["entity"]
                or not 350 <= (date.fromisoformat(last["instant"]) - date.fromisoformat(first["instant"])).days <= 380):
            prior = None
        results.append(dict(
            scope=name, saved=saved, amount=current, prior=prior,
            difference=current - saved if current is not None and saved is not None else None,
            movement=current - prior if prior is not None else None,
            fact_ids=[closing[key]["fact_id"] for key in names] if current is not None else [],
            prior_ids=[opening[key]["fact_id"] for key in names] if prior is not None else [],
            missing=[key for key in names if key not in closing],
        ))
    return results
