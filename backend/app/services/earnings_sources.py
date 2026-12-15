"""Bounded SEC monitor. Extract only unambiguous USD quarterly statements."""
import re
from collections import defaultdict
from datetime import date, datetime
from decimal import Decimal, InvalidOperation
from hashlib import sha256
from time import sleep

from lxml import html

from app.services.sec_ingestion import _build_filing_url, fetch_recent_sec_filing_metadata, fetch_sec_filing_text

FORMS = ("10-Q", "10-Q/A", "8-K", "8-K/A")
TAGS = {"revenues":"revenue", "revenuefromcontractwithcustomerexcludingassessedtax":"revenue",
        "costofgoodssold":"cost", "costofrevenue":"cost", "costofgoodsandservicessold":"cost",
        "grossprofit":"gross_profit", "netincomeloss":"net_income"}
LABELS = {"net revenue":"revenue", "net revenues":"revenue", "revenue":"revenue",
          "cost of goods sold":"cost", "gross profit":"gross_profit", "net loss":"net_income",
          "net income":"net_income"}
DAY = r"(?:January|February|March|April|May|June|July|August|September|October|November|December) \d{1,2}, \d{4}"


def discover(cik):
    return fetch_recent_sec_filing_metadata(cik, form_types=FORMS, limit=80, strict=True)


def tree(body):
    return html.fromstring(body.encode("utf-8"), parser=html.HTMLParser(encoding="utf-8", no_network=True))


def text(element):
    return " ".join(" ".join(element.itertext()).split())


def amount(raw, scale=0, negative=False):
    value = re.sub(r"[\s,$]", "", raw)
    if not re.fullmatch(r"(?:-?\d+(\.\d+)?|\(\d+(\.\d+)?\))", value):
        raise ValueError("Unknown amount")
    if not 0 <= scale <= 9 or len(value) > 24:
        raise ValueError("Unsupported scale")
    number = Decimal(value.strip("()")) * (10 ** scale)
    if number != int(number) or abs(number) >= 2**53:
        raise ValueError("Unsupported precision")
    return -abs(int(number)) if negative or value.startswith("(") else int(number)


def inline(root, period):
    contexts, units, results = set(), set(), defaultdict(set)
    for node in root.iter():
        if not isinstance(node.tag, str):
            continue
        if node.tag.endswith(":unit") and text(node).lower() == "iso4217:usd":
            units.add(node.get("id"))
        if not node.tag.endswith(":context"):
            continue
        parts = {n.tag.split(":")[-1]: n.text for n in node.iterdescendants() if isinstance(n.tag,str)}
        if "segment" in parts or "scenario" in parts or parts.get("enddate") != period.isoformat():
            continue
        start = date.fromisoformat(parts["startdate"])
        if 80 <= (period - start).days <= 100:
            contexts.add(node.get("id"))
    for node in root.iter("ix:nonfraction"):
        name = node.get("name", "").lower()
        key = TAGS.get(name.removeprefix("us-gaap:"))
        if (not key or not name.startswith("us-gaap:") or node.get("contextref") not in contexts
                or node.get("unitref") not in units):
            continue
        results[key].add(amount(text(node), int(node.get("scale","0")), node.get("sign") == "-"))
    if any(len(values) != 1 for values in results.values()):
        raise ValueError("Conflicting quarterly contexts")
    return {key: next(iter(values)) for key, values in results.items()}


# A comparative statement may put the current quarter second, then repeat the
# same dates for YTD. A currency cell and its number can share one date span.
COMPARATIVE = {**LABELS, "revenues": "revenue", "total net sales": "revenue",
               "cost of sales": "cost", "total cost of sales": "cost",
               "cost of revenue": "cost", "cost of revenues": "cost", "gross margin": "gross_profit"}


def _columns(tr):
    offset = 0
    cells = []
    for cell in tr.xpath("./td|./th"):
        width = int(cell.get("colspan", "1"))
        if not 1 <= width <= 256 or cell.get("rowspan", "1") != "1":
            raise ValueError("Ambiguous column layout")
        value = text(cell)
        if value:
            cells.append((offset, offset + width, value))
        offset += width
    return cells


def _statement_title(table, heading):
    if not re.search(r"consolidated statements of", heading, re.I):
        # Some issuers print the title and units directly above the table wrapper.
        parent = table.getparent()
        wrapper = parent if parent is not None and parent.tag == "div" and len(parent.xpath(".//table")) == 1 else table
        lines = []
        for node in wrapper.itersiblings(preceding=True):
            if node.tag not in ("p", "div", "span") or len(text(node)) > 160 or node.xpath(".//table"):
                break
            lines.append(text(node))
            if len(lines) == 3:
                break
        heading = " ".join([*reversed(lines), heading])
    heading = re.sub(r"except (?:number of )?shares,? (?:which are )?(?:reflected )?in thousands\b", "", heading, flags=re.I)
    return (re.search(r"\bconsolidated statements of (?:income|operations)\b", heading, re.I)
            and re.search(r"\(\s*(?:\$|USD)?\s*in millions\s*(?:,|\))", heading, re.I)
            and not re.search(r"adjusted|non[\W_]*gaap|in billions|in thousands|(?:Canadian|Australian) dollars|\b(?:CAD|AUD|EUR|GBP|HKD)\b", heading, re.I))


def _comparative(table):
    """Read only explicitly headed USD income statements with two comparable quarters."""
    rows = table.xpath("./tr|./thead/tr|./tbody/tr")
    header = []
    for index, tr in enumerate(rows[:12]):
        row_text = text(tr)
        if re.search(r"\b(?:three months|quarter) ended\b", row_text, re.I):
            break
        header.append(row_text)
    else:
        return None
    if not _statement_title(table, " ".join(header)) or table.xpath(".//table"):
        return None
    bands = _columns(tr)
    if not bands:
        return None
    left, right, label = bands[0]
    match = re.fullmatch(r"(?:three months|quarter) ended(?: (.+))?", label, re.I)
    if not match or len(bands) > 2 or (len(bands) == 2 and not re.fullmatch(
            r"(?:(?:six|nine|twelve) months ended|year to date)(?: .+)?", bands[1][2], re.I)):
        return None
    dates = {}
    data_index = index + 1
    for tr in rows[data_index:data_index+2]:
        columns = [(a,b,v) for a,b,v in _columns(tr) if a >= left and b <= right]
        if len(columns) != 2:
            raise ValueError("Ambiguous quarter columns")
        for a,b,value in columns:
            prior = dates.get((a,b), match[1] or "")
            dates[a,b] = (prior + " " + value).strip()
        data_index += 1
        if all(re.fullmatch(DAY, value, re.I) for value in dates.values()):
            break
    if len(dates) != 2:
        raise ValueError("Date columns do not align")
    dates = {span: datetime.strptime(value, "%B %d, %Y").date() for span,value in dates.items()}
    end = max(dates.values())
    if not 330 <= (end - min(dates.values())).days <= 390:
        raise ValueError("Cannot identify comparable years")
    start, stop = next(span for span, d in dates.items() if d == end)
    figures = {}
    currency = False
    for tr in rows[data_index:]:
        row = _columns(tr)
        if not row or row[0][1] > left:
            continue
        label = re.sub(r"\s*\(\d+\)$", "", row[0][2].lower())
        if re.search(r"adjusted|non[\W_]*gaap", label):
            raise ValueError("Mixed accounting bases")
        key = COMPARATIVE.get(label)
        if not key:
            continue
        parts = [v for a,b,v in row[1:] if a >= start and b <= stop]
        raw = "".join(parts)
        currency |= "$" in parts
        if len([v for v in parts if re.search(r"\d", v)]) != 1 or not re.fullmatch(
                r"\$?\(?-?(?:\d{1,3}(?:,\d{3})+|\d+)\)?", raw):
            raise ValueError("Uncertain statement amount")
        value = amount(raw, 6)
        if key in figures and value != figures[key]:
            raise ValueError("Repeated metric differs")
        figures[key] = value
        if key == "net_income":
            break
    if (not currency or not {"revenue","cost","net_income"} <= figures.keys()
            or ("gross_profit" in figures and figures["revenue"] - figures["cost"] != figures["gross_profit"])):
        raise ValueError("Incomplete or inconsistent income statement")
    return end, tuple(sorted(figures.items()))


def quarter(body, expected=None):
    """Explicit duration and column order required. Never substitute annual/YTD or adjusted values."""
    if not body or len(body) > 12_000_000:
        return expected, {}
    try:
        root = tree(body)
        if expected and next(root.iter("ix:nonfraction"), None) is not None:
            return expected, inline(root, expected)
        matches = set()
        for table in root.iter("table"):
            comparison = _comparative(table)
            if comparison:
                matches.add(comparison)
                continue
            rows = [[text(cell) for cell in tr.xpath("./td|./th")] for tr in table.iter("tr")]
            first = next((i for i,row in enumerate(rows) if row and row[0].lower() in LABELS), None)
            if first is None:
                continue
            header = " ".join(" ".join(row) for row in rows[:first])
            header = " ".join(header.split())
            # SEC exhibits often print units immediately above a multi-row date header.
            above = table.getprevious()
            if above is not None and "in thousands" in text(above).lower() and len(text(above))<125:
                header = text(above)+" "+header
            day = re.search(r"(?:three months|quarter) ended ("+DAY+r")", header, re.I)
            if (not day or re.search(r"adjusted|non.gaap|(?:six|nine|twelve) months",header,re.I)
                    or not re.search(r"\bin thousands\b",header,re.I)):
                continue
            end = datetime.strptime(day[1],"%B %d, %Y").date()
            if expected and end != expected:
                continue
            figures = {}
            for row in rows[first:]:
                key = LABELS.get(row[0].lower()) if row else None
                if key:
                    if key in figures:
                        raise ValueError("Repeated metric")
                    value = next(s for s in row[1:] if s and s != "$")
                    figures[key] = amount(value + (")" if value.startswith("(") and ")" not in value else ""),3)
            if len(figures)==4 and figures["revenue"] - figures["cost"] == figures["gross_profit"]:
                matches.add((end, tuple(sorted(figures.items()))))
        if len(matches)==1:
            period, values = matches.pop()
            if not expected or period == expected:
                return period, dict(values)
    except (ValueError, InvalidOperation, KeyError, StopIteration, OverflowError):
        pass
    return expected, {}


def classify(form, body):
    if form in FORMS[:2]:
        return "formal"
    if form in FORMS[2:]:
        items = re.findall(r"\bitem\s*(\d\.\d\d)", text(tree(body)), re.I) if body else []
        if "4.02" in items:
            return "non_reliance"
        if "2.02" in items:
            return "release"
        return "out_of_scope_item"
    return "outside_sec_quarterly_scope"


def allowed(cik, filing, name):
    if (not re.fullmatch(r"[0-9]{1,10}",cik) or not re.fullmatch(r"\d{10}-\d{2}-\d{6}",filing.accession_number)
            or not re.fullmatch(r"[A-Za-z0-9][A-Za-z0-9_.-]{0,160}\.html?",name or "",re.I)):
        raise ValueError("Unsupported SEC part")
    return _build_filing_url(cik,filing.accession_number,name)


def capture(cik, filing, *, stored_body=None):
    """Return a receipt for every primary and linked exhibit, including rejected parts."""
    def read(name, kind):
        url = allowed(cik,filing,name)
        if stored_body is not None:
            if not filing.form_type.startswith("10-Q"):
                raise ValueError("Only retained quarterly statements are supported")
            body = stored_body
        else:
            sleep(0.25)
            body = fetch_sec_filing_text(url)
        if not body or not body.strip() or len(body)>12_000_000:
            raise ValueError("Missing or excessive content")
        receipt = dict(accession=filing.accession_number, form=filing.form_type, part=name, url=url,
                       filed=filing.filing_date.isoformat(), accepted=filing.accepted_at, kind=kind,
                       digest=sha256(body.encode()).hexdigest(), figures={}, period=None, issue=None,
                       withdrawn=False, basis="Reported USD • quarterly", release=None)
        return body, receipt

    form = filing.form_type
    current = form in FORMS[2:]
    body, primary = read(filing.primary_document, "cover" if current else "formal")
    receipts = [primary]
    if current:
        root = tree(body)
        body_text = text(root)
        if "4.02" in filing.items:
            primary.update(kind="notice", issue="Check affected periods. Prior statements may be unreliable.")
            reference = re.search(r"quarter(?:ly periods?)? ended (.{1,300}?) should no longer be relied",body_text,re.I)
            days = set(re.findall(DAY,reference[1] if reference else body_text))
            if days and "4.02" in body_text and (reference or len(days)==1):
                periods = sorted(datetime.strptime(day,"%B %d, %Y").date().isoformat() for day in days)
                primary.update(period=periods[-1],affected=periods,issue=None)
        if "2.02" not in filing.items:
            return receipts
        if "2.02" not in body_text:
            raise ValueError("Item not corroborated")
        links = {node.get("href") for node in root.xpath("//a[@href]") if
                 re.search(r"(?:ex(?:hibit)?[- ]?)?99[._-]?0?1\b",text(node),re.I)
                 or re.search(r"(?:ex|exhibit)[-_]?99[._-]?0?1\.html?$",node.get("href"),re.I)}
        # Exhibit numbers can occupy an adjacent cell. Repeated links around
        # separate words are one target, but two different targets are unsafe.
        for tr in root.iter("tr"):
            cells = tr.xpath("./td|./th")
            if any(re.fullmatch(r"(?:ex(?:hibit)?\s*)?99\.0?1", text(cell), re.I) for cell in cells):
                links.update(tr.xpath(".//a[not(starts-with(@href,'#'))]/@href"))
        if len(links)!=1:
            primary["issue"] = "Earnings exhibit missing, ambiguous or unsupported."
            return receipts
        try:
            body, record = read(links.pop(), "release")
        except ValueError:
            primary["issue"] = "Unsupported earnings exhibit. Inspect the filing."
            return receipts
        receipts.append(record)
        record["release"] = filing.report_date.isoformat() if filing.report_date else None
    else:
        record = primary
        if not filing.report_date:
            raise ValueError("Missing quarterly period")
    period, values = quarter(body, None if current else filing.report_date)
    if current and period and not 0 <= (filing.filing_date - period).days <= 150:
        period, values = None, {}
    if not values and not re.search(r"(?:form\s*10-q|quarterly report|item\s+2\.02|earnings|results)", body, re.I):
        raise ValueError("Unrecognized statement")
    record.update(period=period.isoformat() if period else None, figures=values,
                  withdrawn=bool(re.search(r"(?:withdraw\w*|suspend\w*)[^.]{0,80}guidance|guidance.{0,30}withdrawn",
                                           text(tree(body)), re.I)))
    if values and len(values)<4:
        record["missing"] = sorted(set(TAGS.values()) - values.keys())
    if not period or not values:
        record["issue"] = "Quarter or GAAP figures unverified. Review the source."
    return receipts
