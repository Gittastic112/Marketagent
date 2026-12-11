"""Local, deterministic calculations on a frozen owned-portfolio history snapshot."""

from decimal import Decimal
from math import fsum, isclose, isfinite

from app.schemas.portfolio_history_runs import FrozenPortfolioHistory
from app.schemas.research_lab import SimulationRequest
from app.services.research_lab.errors import ResearchAdapterError
from app.services.research_lab.simulation import simulate


def _held(result, reason):
    result["outcome"] = "held"
    result["hold_reasons"] = list(dict.fromkeys([reason, *result["source_exclusions"]]))
    result["warnings"].append(
        "The saved inputs do not establish this calculation for the full selected window."
    )
    return result


def _bounded_weights(target, bounds):
    """Euclidean projection onto the fully invested long-only simplex with per-asset box constraints."""
    if bounds.keys() - target.keys():
        return None, "ALLOCATION_BOUND_ASSET_NOT_IN_OPENING_ROSTER"
    lower = {k: bounds[k].min_weight if k in bounds else 0.0 for k in target}
    upper = {k: bounds[k].max_weight if k in bounds else 1.0 for k in target}
    if (
        any(lower[k] > upper[k] for k in target)
        or fsum(lower.values()) > 1 + 1e-12
        or fsum(upper.values()) < 1 - 1e-12
    ):
        return None, "ALLOCATION_BOUNDS_INFEASIBLE"
    if all(lower[k] <= v <= upper[k] for k, v in target.items()):
        return target.copy(), None
    # The common Lagrange multiplier shifts unconstrained coordinates equally. Clipped mass decreases
    # monotonically from sum(upper) to sum(lower), so bisection preserves all bounds.
    left = min(target[k] - upper[k] for k in target)
    right = max(target[k] - lower[k] for k in target)
    for _ in range(64):
        shift = (left + right) / 2
        weights = {k: max(lower[k], min(upper[k], v - shift)) for k, v in target.items()}
        if fsum(weights.values()) > 1:
            left = shift
        else:
            right = shift
    if not isclose(fsum(weights.values()), 1, rel_tol=0, abs_tol=2e-12):
        return None, "ALLOCATION_BOUNDS_INFEASIBLE"
    return weights, None


def _composition(interval, captures):
    row = interval.model_dump(mode="json", exclude={"asset_returns"})
    start_nav, end_nav = interval.start_nav, interval.end_nav
    if captures is not None:
        row["reconstructed_start_nav"], row["reconstructed_end_nav"] = row["start_nav"], row["end_nav"]
        start_nav = captures[interval.start_date].nav_base if interval.start_date in captures else None
        end_nav = captures[interval.end_date].nav_base if interval.end_date in captures else None
        row["start_nav"] = str(start_nav) if start_nav is not None else None
        row["end_nav"] = str(end_nav) if end_nav is not None else None
    if None not in (start_nav, end_nav, interval.net_external_flow):
        row["net_investment_result_base"] = str(end_nav - start_nav - interval.net_external_flow)
    else:
        row["net_investment_result_base"] = None
    row["asset_pnl_attribution"] = None
    # A return on an opening holding is a realized period contribution only when holdings did not change,
    # there are no intervening cash events, and the sum reconciles to the recorded account movement.
    if (
        interval.nav_basis == "reconciled_snapshots"
        and not interval.interval_transaction_ids
        and interval.net_external_flow == 0
        and interval.fees_base == 0
        and interval.dividends_base == 0
        and interval.taxes_base == 0
        and row["net_investment_result_base"] is not None
        and interval.asset_returns is not None
        and interval.opening_assets
    ):
        pnl = {}
        for a in interval.opening_assets:
            if a.value_base is None or a.key not in interval.asset_returns:
                break
            pnl[a.key] = a.value_base * Decimal(str(interval.asset_returns[a.key]))
        else:
            if abs(sum(pnl.values()) - Decimal(row["net_investment_result_base"])) <= Decimal("0.000001"):
                row["asset_pnl_attribution"] = {k: str(v) for k, v in pnl.items()}
    row["attribution_basis"] = (
        "Opening values times sourced asset returns reconciled to recorded NAV movement."
        if row["asset_pnl_attribution"] is not None
        else "Per-asset attribution withheld. Consult the recorded cash components."
    )
    return row


def _period_curve(observations):
    wealth, peak = 1.0, 1.0
    rows = []
    for obs in observations:
        wealth *= 1.0 + obs.return_decimal
        if not isfinite(wealth) or wealth > 1e100:
            raise ResearchAdapterError(
                "REPORT_OVERFLOW", "The recorded returns exceed the supported wealth range.", 422
            )
        peak = max(peak, wealth)
        rows.append(
            {
                "date": obs.date.isoformat(),
                "wealth_index": wealth,
                "return_decimal": obs.return_decimal,
                "drawdown": wealth / peak - 1,
            }
        )
    return rows


def _report(result, source, recorded_nav):
    captures = None if recorded_nav is None else {r.day: r for r in recorded_nav}
    result["composition"] = [_composition(row, captures) for row in source.intervals]
    result["basis"] = (
        "Recorded sample portfolio NAV and cash activity"
        if source.origin == "sample"
        else "Recorded portfolio NAV and cash activity"
    )
    if not source.report_returns or len(source.report_returns) < 2:
        return _held(result, "INCOMPLETE_RECORDED_ACCOUNT_RETURNS")
    observations = source.report_returns
    expected = [row.end_date for row in source.intervals]
    if (
        not source.intervals
        or source.intervals[0].start_date != source.start_date
        or expected[-1] != source.end_date
        or (
            [row.date for row in observations] != expected
            or any(a.end_date != b.start_date for a, b in zip(source.intervals, source.intervals[1:]))
        )
    ):
        return _held(result, "INCOMPLETE_RECORDED_ACCOUNT_RETURNS")
    result["equity_curve"] = curve = _period_curve(observations)
    result["metrics"] = {
        "total_return": curve[-1]["wealth_index"] - 1,
        "max_drawdown": min(row["drawdown"] for row in curve),
        "observation_count": len(curve),
    }
    result["benchmark"] = None
    if source.benchmark_returns and [r.date for r in source.benchmark_returns] == expected:
        benchmark = _period_curve(source.benchmark_returns)[-1]["wealth_index"] - 1
        result["benchmark"] = {
            "total_return": benchmark,
            "period_return_difference": result["metrics"]["total_return"] - benchmark,
        }
    else:
        result["warnings"].append(
            "A complete independently sourced comparison series was unavailable for these dates."
        )
    return result


def calculate(kind: str, request: FrozenPortfolioHistory) -> dict:
    options, source = request.selection, request.snapshot
    if kind != options.operation:
        raise ResearchAdapterError(
            "PORTFOLIO_HISTORY_OPERATION_MISMATCH",
            "The pinned operation differs from the worker request.",
            409,
        )
    result = {
        "adapter": "portfolio_history_" + kind,
        "adapter_version": "1",
        "title": f"Portfolio history {kind}",
        "outcome": "computed",
        "basis": "Hypothetical fixed-universe research",
        "origin": source.origin,
        "portfolio_id": source.portfolio_id,
        "base_currency": source.base_currency,
        "dataset_sha256": source.input_sha256,
        "start_date": source.start_date.isoformat(),
        "end_date": source.end_date.isoformat(),
        "known_at": source.known_at.isoformat(),
        "source_exclusions": source.exclusions,
        "hold_reasons": [],
        "warnings": [
            *source.notes,
            "Statistics describe the selected dates. Annualized returns, volatility and risk ratios are withheld.",
        ],
        "metrics": {},
    }
    if kind == "report":
        return _report(result, source, request.recorded_nav)
    if any("MEMBERSHIP_CHANGED_AT_CLOSE" in i.exclusions for i in source.intervals):
        return _held(result, "MEMBERSHIP_CHANGED_AT_CLOSE")
    dataset = source.dataset
    if dataset is None:
        return _held(result, "FIXED_UNIVERSE_MATRIX_UNAVAILABLE")
    window = next(
        (w for w in source.windows if (w.start_date, w.end_date) == (source.start_date, source.end_date)),
        None,
    )
    if window is None or window.dataset != dataset:
        return _held(result, "FIXED_UNIVERSE_WINDOW_UNVERIFIED")
    keys = [a.key for a in dataset.assets]
    if (
        not source.intervals
        or dataset.observations[0].start_date != source.start_date
        or (
            dataset.observations[-1].end_date != source.end_date
            or len(dataset.observations) != len(source.intervals)
            or any(
                (i.start_date, i.end_date) != (j.start_date, j.end_date)
                or {a.key for a in i.opening_assets} != set(keys)
                for i, j in zip(source.intervals, dataset.observations)
            )
        )
    ):
        return _held(result, "DATED_MEMBERSHIP_OR_INTERVAL_MISMATCH")
    result.update(
        weight_basis=options.weight_basis or "equal_weight",
        decision_date=options.decision_date.isoformat(),
        opening_known_at=window.opening_known_at.isoformat(),
        knowledge_basis=window.knowledge_basis,
        opening_membership_basis=source.intervals[0].membership_basis,
        source_label=dataset.source_label,
        return_basis=dataset.return_basis,
    )
    if source.intervals[0].membership_basis == "recorded_activity_only":
        result["warnings"].append(
            "The opening roster is inferred from recorded activity without a reconciled opening NAV snapshot."
        )
    if window.knowledge_basis == "retrospective":
        result["warnings"].append(
            "Opening roster reconstructed from later-observed records. Contemporaneous selection is unverified."
        )
    if result["weight_basis"] == "opening_weights":
        if window.knowledge_basis == "retrospective" and not options.allow_retrospective_opening:
            return _held(result, "OPENING_WEIGHTS_FIRST_OBSERVED_LATER")
        weights = window.opening_weights
        if (
            set(weights) != set(keys)
            or any(not isfinite(x) or x < 0 or x > 1 for x in weights.values())
            or not isclose(sum(weights.values()), 1, abs_tol=1e-8)
        ):
            return _held(result, "OPENING_WEIGHTS_INCOMPLETE")
        result["basis"] = "Hypothetical reconstruction using recorded opening weights"
    else:
        weights = {key: 1 / len(keys) for key in keys}
        result["basis"] = "Hypothetical equal-weight rule dated at the opening of the selected window"
        if any(key == "CASH" or key.startswith("CASH.") for key in keys):
            result["warnings"].append(
                "The equal-weight rule also assigns a target weight to each included cash balance."
            )
    if kind == "allocation":
        result["unconstrained_weights"] = weights.copy()
        result["asset_bounds"] = {k: v.model_dump(mode="json") for k, v in options.asset_bounds.items()}
        result["constraint_method"] = (
            "Minimum squared change from opening target within supplied bounds, with all weights summing to one."
        )
        weights, reason = _bounded_weights(weights, options.asset_bounds)
        if reason:
            return _held(result, reason)
        result["weights"] = weights
        result["observation_count"] = len(dataset.observations)
        result["warnings"].append(
            "Target weights use only the opening roster and chosen rule. No return estimate or optimization is implied."
        )
        return result
    result["weights"] = weights
    simulation = simulate(
        SimulationRequest(
            dataset=dataset,
            initial_weights=weights,
            weight_decision_date=options.decision_date,
            strategy=options.strategy or "buy_and_hold",
            rebalance=options.rebalance or "monthly",
            transaction_cost_bps=options.transaction_cost_bps or 0,
        ),
        period_metrics_only=True,
    )
    result.update(
        {
            k: simulation[k]
            for k in (
                "equity_curve",
                "final_weights",
                "rebalances",
                "gross_turnover",
                "total_cost_in_initial_wealth_units",
                "cost_model",
            )
        }
    )
    result["metrics"] = {
        k: simulation["metrics"][k] for k in ("total_return", "max_drawdown", "observation_count")
    }
    result["warnings"].append(
        "Historical simulation uses a normalized initial wealth of one. It models any selected cost on entry and subsequent eligible trades."
    )
    return result
