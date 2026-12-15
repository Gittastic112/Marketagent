"""Detached saved-basis paths. No version writes, market requests or inferred security conversions."""
from datetime import UTC, datetime, timedelta

from fastapi import HTTPException
from pydantic import ValidationError
from sqlalchemy import select

from app.models import Company, DcfAssumptionSet as Version, MarketPrice, Portfolio, PortfolioTransaction, ValuationModel
from app.schemas.valuation_inputs import ReverseDcfRequest
from app.services import case_claims
from app.services.dcf import calculate_dcf, require_finite_dcf_result
from app.services.portfolio_close import select_mark, _comparison_quote
from app.services.published_peer_comparison import compare_published_peers
from app.services.reverse_dcf_service import solve_saved_reverse_dcf
from app.services.valuation_context import company_calculation_context, saved_model_selection_warnings
from app.services.workspace_evidence import utc

BRIDGE=("cash","debt","minority_interests","operating_leases","preferred_stock","cross_holdings","employee_options_value","diluted_shares")
REQUIRED=BRIDGE+("starting_revenue","current_operating_margin","target_operating_margin","tax_rate",
    "sales_to_capital_ratio","starting_invested_capital","wacc_start","wacc_terminal",
    "terminal_growth_rate","terminal_roic","projection_years_count")


def quote(db,user,company,day,lock=False,basis=None):
    if not company or not company.currency:
        return dict(status="Missing listing or currency")
    now=datetime.now(UTC)
    query=select(MarketPrice).where(MarketPrice.company_id==company.id,MarketPrice.as_of_date<=day,
        MarketPrice.as_of_date>=day-timedelta(days=7),MarketPrice.observed_at<=now,
        MarketPrice.price_type.in_(("close","end_of_day","official_close","manual_close"))).order_by(
        MarketPrice.as_of_date.desc(),MarketPrice.id)
    prices=list(db.scalars(query.with_for_update() if lock else query))
    if not prices:
        return dict(status="No close within seven calendar days")
    as_of=prices[0].as_of_date
    selected=select_mark(company,as_of,now,prices)
    split=db.scalar(select(PortfolioTransaction.id).join(Portfolio).where(Portfolio.user_id==user,
        PortfolioTransaction.company_id==company.id,PortfolioTransaction.transaction_type.in_(("split","bonus")),
        PortfolioTransaction.transaction_date>min(as_of,basis or as_of),PortfolioTransaction.transaction_date<=day))
    if split:
        return dict(status="Split or bonus issue after the basis date")
    if selected["status"]!="verified_close" or selected.get("mock"):
        return dict(status="Close unavailable · "+selected["status"],as_of=as_of.isoformat())
    row=next(r for r in prices if r.id==selected["price_id"])
    selected["source"]=_comparison_quote(row,selected["status"])["source"]
    return dict(selected,currency=row.currency,company_id=company.id,ticker=row.ticker,
                adjustment=row.adjustment_state,exchange=company.primary_exchange,isin=company.isin)


def path(row,changes,model_type="fcff_dcf",company=None):
    inputs={c.key:getattr(row,c.key) for c in Version.__table__.columns}
    changes={k:v for k,v in changes.items() if v is not None}
    growth=changes.pop("growth_shift",0)
    rates=inputs["revenue_growth_years_json"] or {}
    count=inputs["projection_years_count"]
    if not count or any(str(i) not in rates for i in range(1,count+1)):
        return dict(hold="Annual growth inputs are incomplete.")
    adjusted={str(k):v+growth for k,v in rates.items() if type(v) in (int,float)}
    inputs.update(changes,revenue_growth_years_json=adjusted,current_market_price=None)
    missing=[k for k in REQUIRED if inputs[k] is None]
    if missing:
        return dict(hold="Missing explicit inputs · "+", ".join(missing))
    if (len(adjusted)!=len(rates) or any(not -1<v<=5 for v in adjusted.values()) or
            inputs["wacc_terminal"]<=max(0,inputs["terminal_growth_rate"]) or
            min(inputs[k] for k in ("terminal_roic","sales_to_capital_ratio","diluted_shares","wacc_start"))<=0):
        return dict(hold="Check growth, terminal spread, reinvestment, funding and share count.")
    if model_type=="distressed" and any(inputs.get(k) is None for k in ("probability_of_failure","distress_sale_proceeds")):
        return dict(hold="Distress requires a probability and recovery basis.")
    candidate=Version(**inputs)
    try:
        output,years,_=calculate_dcf(candidate,model_type,include_sensitivity=False,**company_calculation_context(company))
        require_finite_dcf_result(output,years,model_type)
    except (ArithmeticError,ValueError):
        return dict(hold="Unable to reconcile the supplied assumptions.")
    warnings=output.warnings_json or []
    if any(w.get("severity") in ("blocking","critical") for w in warnings):
        return dict(hold="Diagnostics block this path.",warnings=warnings)
    return dict(hold=None,per_share=output.intrinsic_value_per_share,enterprise=output.enterprise_value,
        equity=output.equity_value,terminal_fraction=output.terminal_value_pct_of_ev,warnings=warnings,
        bridge={k:inputs[k] for k in BRIDGE},growth=adjusted,
        years=[{k:getattr(y,k) for k in ("year_index","revenue","ebit_margin","ebit","tax_rate","nopat",
                    "reinvestment","fcff","roic","wacc","pv_fcff")} for y in years])


def forecast(db,user,case,command,day,lock):
    company=db.get(Company,case["company_id"])
    query=(select(Version).join(ValuationModel).where(Version.id==command.version,
           ValuationModel.user_id==user,ValuationModel.company_id==case["company_id"],Version.updated_at<=datetime.now(UTC)))
    row=db.scalar(query.with_for_update(of=Version) if lock else query)
    if not row or not company:
        raise HTTPException(404,"Unavailable model version.")
    linked=next((c for c in case_claims.active(case["history"]) if c["revision"]==command.claim),None)
    if command.claim and (not linked or any(r["revision"]==command.claim for r in case["claim_changes"])):
        raise HTTPException(409,"Check the linked claim before forecasting.")
    model_type=row.valuation_model.model_type
    currency=row.cash_flow_currency
    if (model_type not in ("fcff_dcf","distressed") or row.is_stale or not currency or
            currency!=row.discount_rate_currency or row.reinvestment_method!="sales_to_capital" or
            saved_model_selection_warnings(row)):
        raise HTTPException(422,"Requires a current, compatible FCFF model and a consistent currency basis.")
    paths={key:path(row,getattr(command,key).model_dump(),model_type,company) for key in ("central","stress","favorable")}
    mark=None
    reverse=[]
    if command.price_id:
        mark=quote(db,user,company,day,lock,utc(row.created_at).date())
        if (mark.get("price_id")!=command.price_id or currency!=mark.get("currency") or
                case["listing"]!=case["current"]["listing"]):
            raise HTTPException(409,"Recheck the close, listing, share adjustments and currency.")
        if not paths["central"].get("hold"):
            for field in ("revenue_growth","target_operating_margin","wacc_start"):
                try:
                    solved=solve_saved_reverse_dcf(row,ReverseDcfRequest(assumption_set_id=row.id,
                        current_market_price=float(mark["price"]),target_parameter=field))
                    reverse.append(solved.model_dump(mode="json",exclude={"calculated_at"}))
                except (ValueError,ValidationError):
                    reverse.append(dict(target_parameter=field,converged=False,reason="No supported saved-basis solution"))
    try:
        peers=compare_published_peers(db,model_id=row.valuation_model_id,assumption_id=row.id,user_id=user)
    except (HTTPException,ValueError,FileNotFoundError):
        peers=dict(status="held",reasons=["No comparable dated peer basis."])
    fixed={k:getattr(row,k) for k in REQUIRED+("revenue_growth_years_json","probability_of_failure","distress_sale_proceeds")}
    return dict(currency=currency,method=model_type,as_of=day,model_id=row.valuation_model_id,
                updated=utc(row.updated_at),fixed=fixed,paths=paths,reverse=reverse,peers=peers,
                citation_keys=[c["key"] for c in linked["citations"]] if linked else [],
                quote=mark if command.price_id else None,claim_type="Estimate")
