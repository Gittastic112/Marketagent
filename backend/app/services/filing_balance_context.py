"""Read an original retained filing without altering the legacy extraction or its date."""
from collections import defaultdict
from datetime import date
from decimal import Decimal, InvalidOperation
import hashlib
import re

from lxml import etree
from sqlalchemy import select

from app.models import RawDocument
from app.services.sec_xbrl_extractor import company_sec_cik

IX = "{http://www.xbrl.org/2013/inlineXBRL}"
X = "{http://www.xbrl.org/2003/instance}"
CASH = "CashAndCashEquivalentsAtCarryingValue"
TAGS = {CASH, "MarketableSecuritiesCurrent", "MarketableSecuritiesNoncurrent",
        "AccountsReceivableNetCurrent", "InventoryNet", "AccountsPayableCurrent",
        "CommercialPaper", "LongTermDebtCurrent", "LongTermDebtNoncurrent",
        "FinanceLeaseLiabilityCurrent", "FinanceLeaseLiabilityNoncurrent",
        "OperatingLeaseLiabilityCurrent", "OperatingLeaseLiabilityNoncurrent",
        "LongTermDebt", "DebtCurrent", "ShortTermBorrowings", "NetDebt", "DebtIncludingLeases"}


def _amount(node):
    raw = "".join(node.itertext()).strip()
    transform = node.get("format")
    if (transform not in (None, "ixt:num-dot-decimal") or node.get("sign") or node.get("continuedAt")
            or node.get("{http://www.w3.org/2001/XMLSchema-instance}nil")
            or not re.fullmatch(r"(?:[0-9]{1,18}|[0-9]{1,3}(?:,[0-9]{3}){1,5})(?:\.[0-9]{1,8})?", raw)
            or ("," in raw and not transform)):
        return None
    if transform and not re.fullmatch(r"http://www.xbrl.org/inlineXBRL/transformation/\d{4}-\d{2}-\d{2}",
                                      node.nsmap.get("ixt", "")):
        return None
    try:
        scale = int(node.get("scale", "0"))
        if -9 <= scale <= 12:
            value = Decimal(raw.replace(",", "")).scaleb(scale)
            if value == value.to_integral_value() and value <= 2**53 - 1:
                return int(value)
    except (InvalidOperation, ValueError):
        pass
    return None


def read_balances(text, cik, currency):
    if not text or len(text) > 16_000_000 or "<!DOCTYPE" in text.upper() or not cik.isdigit():
        return {}
    try:
        root = etree.fromstring(text.encode(), parser=etree.XMLParser(no_network=True, resolve_entities=False,
            load_dtd=False, recover=False, huge_tree=False))
    except (ValueError, etree.XMLSyntaxError):
        return {}
    contexts, units, seen = {}, set(), set()
    for node in root.iter():
        ident = node.get("id")
        if not ident:
            continue
        if ident in seen:
            return {}
        seen.add(ident)
        if node.tag == X + "unit":
            measure = node.find(X+"measure")
            if (len(node) == 1 and measure is not None and measure.text == "iso4217:" + currency
                    and measure.nsmap.get("iso4217") == "http://www.xbrl.org/2003/iso4217"):
                units.add(ident)
        if node.tag != X + "context" or len(node) != 2:
            continue
        entity, period = node.find(X+"entity"), node.find(X+"period")
        if entity is None or period is None or len(entity) != 1 or len(period) != 1:
            continue
        issuer, instant = entity.find(X+"identifier"), period.find(X+"instant")
        if (issuer is None or instant is None or issuer.get("scheme") != "http://www.sec.gov/CIK"
                or (issuer.text or "").strip() != cik.zfill(10) or len(issuer) or len(instant)):
            continue
        try:
            contexts[ident] = date.fromisoformat(instant.text.strip()).isoformat()
        except (AttributeError, ValueError):
            continue
    candidates = defaultdict(list)
    for node in root.iter(IX+"nonFraction"):
        context = node.get("contextRef")
        name = node.get("name", "")
        if not name.startswith("us-gaap:") or name[8:] not in TAGS or context not in contexts:
            continue
        key = (contexts[context], name[8:])
        value = _amount(node)
        if (node.get("unitRef") not in units or value is None or not node.get("id")
                or not re.fullmatch(r"[a-zA-Z0-9_.-]{1,128}", node.get("id"))
                or not re.fullmatch(r"https?://fasb\.org/us-gaap/\d{4}(?:-\d{2}-\d{2})?", node.nsmap.get("us-gaap",""))):
            candidates[key].append(None)
            continue
        candidates[key].append(dict(concept=name[8:], context_id=context, instant=contexts[context],
            fact_id=node.get("id"), amount=value, unit=currency, entity=cik.zfill(10),
            decimals=node.get("decimals"), scale=int(node.get("scale","0"))))
    # A repeated tag can have several source anchors but only one permitted amount.
    return {key:items[0] for key, items in candidates.items() if all(items)
            and len({(i["amount"],i["unit"],i["decimals"]) for i in items}) == 1}


def validated_cash(balances, end, currency, value):
    row = balances.get((end, CASH))
    if row and row["unit"] == currency and row["amount"] == value:
        return row
    return None


def original_balances(db, company, source, day, *, lock=False):
    locator = source["locator"]
    accession = locator.get("accession")
    cik = str(company_sec_cik(company) or "").zfill(10)
    if (not re.fullmatch(r"\d{10}-\d{2}-\d{6}", str(accession)) or not cik.isdigit() or not int(cik)
            or locator.get("namespace") != "us-gaap" or locator.get("concept") != CASH
            or locator.get("start") or locator.get("dimensions") or locator.get("segment")
            or locator.get("consolidation_scope") not in (None, "consolidated")
            or locator.get("value_override") or locator.get("form") != "10-K"):
        return {}, None
    query = select(RawDocument.id, RawDocument.raw_text, RawDocument.url, RawDocument.raw_payload_json).where(
        RawDocument.company_id == company.id, RawDocument.document_type == "sec_filing_metadata",
        RawDocument.raw_payload_json["accession_number"].as_string() == accession).limit(2)
    documents = db.execute(query.with_for_update() if lock else query).all()
    if len(documents) != 1:
        return {}, None
    doc = documents[0]
    meta = doc.raw_payload_json
    prefix = f"https://www.sec.gov/Archives/edgar/data/{int(cik)}/{accession.replace('-', '')}/"
    if (not doc.raw_text or meta.get("source_kind") != "sec_edgar" or meta.get("form_type") != "10-K"
            or meta.get("report_date") != locator.get("end") or meta.get("filing_date") != locator.get("filed")
            or not re.fullmatch(r"[a-zA-Z0-9_.-]+\.html?", str(meta.get("primary_document")))
            or doc.url != prefix + meta["primary_document"] or meta.get("filing_url") != doc.url
            or (meta.get("filing_date") or "9999") > day.isoformat()):
        return {}, None
    balances = read_balances(doc.raw_text, cik, source["unit"] or "")
    receipt = dict(document_id=doc.id, accession=accession, filed=meta["filing_date"],
        url=doc.url, sha256=hashlib.sha256(doc.raw_text.encode()).hexdigest(), policy="sec-inline-balance-v1")
    return balances, receipt


def cash_proof(db, company, source, day, *, lock=False):
    balances, citation = original_balances(db, company, source, day, lock=lock)
    locator = source["locator"]
    end = locator.get("end")
    row = validated_cash(balances, end, source["unit"], source["value"])
    if (not citation or not row or locator.get("instant") not in (None,end)
            or locator.get("fact_value") != source["value"] or locator.get("unit") != source["unit"]
            or source["period"].get("stored_effective_at") != end
            or source["period"].get("accounting_basis") != "us-gaap"):
        return None, {}
    return {**citation, **row, "href":citation["url"]+"#"+row["fact_id"]}, balances
