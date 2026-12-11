"""Read-only discovery of prospective financial passages in stored SEC annual originals."""
from collections import OrderedDict
from hashlib import sha256
from itertools import islice
import re
from threading import Lock

from lxml import etree, html
from sqlalchemy import LargeBinary, cast, func, select

from app.models import RawDocument
from app.services.sec_ingestion import build_sec_content_hash

VERSION = "sec-annual-guidance-v1"
MAX_FILINGS = 6
MAX_BYTES = 4 * 1024 * 1024
MAX_PER_FILING = 4
MAX_PASSAGES = 16
MAX_SENTENCE = 650
MAX_CACHED_FILINGS = 64
_scan_cache = OrderedDict()
_cache_lock = Lock()
SEC_ORIGINAL = re.compile(
    r"https://www\.sec\.gov/Archives/edgar/data/[0-9]{1,10}/(?:[0-9]{18}|[0-9]{10}-[0-9]{2}-[0-9]{6})/[A-Za-z0-9._-]+\.(?:html?|txt)", re.I)
HIDDEN = {"head", "script", "style", "template", "noscript", "svg", "ix:hidden", "ix:header",
          "ix:resources", "xbrli:context", "xbrli:unit"}
HIDDEN_STYLE = re.compile(r"(?:display\s*:\s*none|visibility\s*:\s*(?:hidden|collapse))", re.I)
BLOCKS = {"address", "article", "aside", "blockquote", "br", "caption", "div", "footer", "h1", "h2", "h3",
          "h4", "h5", "h6", "header", "hr", "li", "p", "pre", "section", "td", "th", "tr"}
FORWARD = re.compile(r"\b(?:(?:we|management|the company)\s+(?:(?:currently|now|still|also)\s+)?"
                     r"(?:expect|anticipate|plan|project|forecast|intend|target)(?:s)?\b|"
                     r"(?:is|are)\s+(?:expected|projected|forecast|anticipated)\s+to\b|"
                     r"(?:our|the company['’]s)\s+(?:(?:current|updated|revised|fiscal|annual|quarterly|"
                     r"full[- ]year|first[- ]quarter|20\d{2}|financial|revenue|sales|earnings|margin)\s+){0,5}"
                     r"(?:guidance|outlook)\b)", re.I)
DEFERRED_REVENUE = re.compile(r"\b(?:deferred|unearned)\s+(?:(?:service|subscription|maintenance)\s+)?revenues?\b", re.I)
RECOGNITION = re.compile(r"\b(?:recognition|recogni[sz]|reali[sz])", re.I)
METRICS = {
    "Revenue": re.compile(r"\b(?:revenue[s]?|net sales)\b", re.I),
    "Margins": re.compile(r"\b(?:(?:gross|operating|profit|EBITDA) margins?|gross profit)\b", re.I),
    "Capital expenditure": re.compile(r"\b(?:capital (?:expenditures?|spending)|capex)\b", re.I),
    "Operating expenses": re.compile(r"\b(?:operating expenses?|research and development expenses?)\b", re.I),
    "Taxes": re.compile(r"\b(?:effective tax rate|income tax expense)\b", re.I),
    "Cash flow": re.compile(r"\b(?:free cash flows?|operating cash flows?)\b", re.I),
    "Earnings": re.compile(r"\b(?:earnings per share|EPS|net income|operating income)\b", re.I),
}
BOILERPLATE = re.compile(r"forward[ -]looking statements?|safe harbor|actual (?:results|outcomes).{0,35}differ|"
                         r"risk factors|no assurance|no obligation to update|previously expected|if we expect|"
                         r"(?:unable to|cannot|do not) (?:provide|issue) (?:any )?(?:guidance|outlook)", re.I)
OUTCOME = re.compile(r"\d|\b(?:grow(?:th)?|increase|decline|decrease|expand|contract|improve|higher|lower|"
                     r"flat|stable|unchanged|consistent|rise|fall|invest|spend|significant|substantial)\b", re.I)
RETROSPECTIVE = re.compile(r"\b(?:last (?:year|quarter)|prior (?:year|quarter|period)|previously|historical)|"
                           r"\b(?:was|were|grew|declined|increased|decreased)\b", re.I)
PROSPECTIVE = re.compile(r"\b(?:will|next|upcoming|coming|going forward|to (?:grow|decline|increase|decrease|"
                         r"be|exceed|reach|invest|spend))\b", re.I)
BOUNDARY = re.compile(r"\n|(?<=[.!?])(?=\s|$)")


NUMBER = r"[0-9]{1,6}(?:\.[0-9]{1,4})?"
TAX_RANGE = re.compile(
    r"(?:(?P<condition>(?:absent|if) .{1,200}), )?we (?:expect|anticipate) our effective tax rate "
    r"for (?:the full year|fiscal year) (?P<year>20[0-9]{2}) to be (?:in the range of |between )?"
    rf"(?P<low>{NUMBER})%?\s*(?:[-–—]|to|and)\s*(?P<high>{NUMBER})%[.]?", re.I)
CAPEX_RANGE = re.compile(
    r"we (?:anticipate making|expect to make) capital expenditures of (?P<approx>approximately )?"
    rf"\$(?P<low>{NUMBER}) (?P<low_unit>million|billion) to \$(?P<high>{NUMBER}) (?P<high_unit>million|billion) "
    r"in (?:fiscal year )?(?P<year>20[0-9]{2})(?: to support [^.;!?0-9]{1,120})?[.]?", re.I)


def annual_outlook_range(quote):
    """Read only explicit annual ranges. The full quoted outlook remains authoritative."""
    tax = TAX_RANGE.fullmatch(quote)
    match = tax or CAPEX_RANGE.fullmatch(quote)
    if not match:
        return None
    low, high = float(match["low"]), float(match["high"])
    if tax:
        metric, unit = "effective_tax_rate", "percent"
        condition, approximate = tax["condition"], False
    else:
        metric, unit = "capital_expenditures", "million dollars as quoted"
        low *= 1000 if match["low_unit"].lower() == "billion" else 1
        high *= 1000 if match["high_unit"].lower() == "billion" else 1
        condition, approximate = None, bool(match["approx"])
    if low > high:
        return None
    return {"metric": metric, "lower": low, "upper": high, "unit": unit, "target_year": int(match["year"]),
            "condition": condition, "approximate": approximate, "claim_type": "Source Summary"}


def _visible_text(fragment):
    """Normalize whitespace within HTML blocks. Inline tags preserve surrounding word boundaries."""
    parser = html.HTMLParser(encoding="utf-8", no_network=True, remove_comments=True)
    # RawDocument is decoded text. SEC Inline XBRL often retains an XML
    # encoding declaration, which lxml rejects on a Unicode input string.
    tree = html.document_fromstring(fragment.encode("utf-8"), parser=parser)
    if any(error.type_name == "ERR_RESOURCE_LIMIT" for error in parser.error_log):
        raise ValueError("Filing exceeds HTML parser limits")
    parts = []
    walk = etree.iterwalk(tree, events=("start", "end"))
    for event, element in walk:
        tag = element.tag
        if event == "start":
            if (tag in HIDDEN or "hidden" in element.attrib or element.get("aria-hidden", "").lower() == "true"
                    or HIDDEN_STYLE.search(element.get("style", ""))):
                walk.skip_subtree()
                continue
            if tag in BLOCKS:
                parts.append("\n")
            if element.text:
                parts.append(re.sub(r"\s+", " ", element.text))
        else:
            if tag in BLOCKS:
                parts.append("\n")
            if element.tail:
                parts.append(re.sub(r"\s+", " ", element.tail))
    return "\n".join(line.strip() for line in re.sub(r" +", " ", "".join(parts)).split("\n") if line.strip())


def _matches(text, truncated):
    start = 0
    seen = set()
    for boundary in BOUNDARY.finditer(text + "\n"):
        end = boundary.start()
        left = start
        start = boundary.end()
        while left < end and text[left].isspace():
            left += 1
        if not 20 <= end - left <= MAX_SENTENCE:
            continue
        quote = text[left:end]
        if (quote.endswith("?") or (truncated and end == len(text) and not quote.endswith((".", "!")))
                or not FORWARD.search(quote) or not OUTCOME.search(quote) or BOILERPLATE.search(quote)
                or (RETROSPECTIVE.search(quote) and not PROSPECTIVE.search(quote)) or quote in seen):
            continue
        ordinary_revenue_text = DEFERRED_REVENUE.sub("", quote)
        labels = [name for name, pattern in METRICS.items()
                  if pattern.search(ordinary_revenue_text if name == "Revenue" else quote)]
        if ordinary_revenue_text != quote:
            labels.append("Deferred revenue recognition" if RECOGNITION.search(quote) else "Deferred revenue")
        if labels:
            seen.add(quote)
            yield {"start": left, "end": end, "quote": quote, "metric_labels": labels}


def _scan_original(company_id, document_id, raw, clipped):
    # The SEC document identity is filing metadata. Hash the bytes we actually
    # inspect so an in-place text repair invalidates this process-local entry.
    key = (VERSION, company_id, document_id, MAX_BYTES, MAX_SENTENCE, MAX_PER_FILING, clipped, sha256(raw).digest())
    with _cache_lock:
        cached = _scan_cache.get(key)
        if cached is not None:
            _scan_cache.move_to_end(key)
            return cached

    text = _visible_text(bytes(raw[:MAX_BYTES]).decode("utf-8", errors="ignore"))
    if not text:
        return None
    # The extra match preserves truncation reporting. Keep only bounded
    # immutable excerpts in memory, never the raw or normalized filing.
    matches = tuple((m["start"], m["end"], m["quote"], tuple(m["metric_labels"]))
                    for m in islice(_matches(text, clipped), MAX_PER_FILING + 1))
    result = (sha256(text.encode("utf-8")).hexdigest(), matches)
    with _cache_lock:
        _scan_cache[key] = result
        _scan_cache.move_to_end(key)
        if len(_scan_cache) > MAX_CACHED_FILINGS:
            _scan_cache.popitem(last=False)
    return result


def discover_filing_guidance(db, company_id, filings):
    result = {"version": VERSION, "range_parser_version": "annual-outlook-range-v1", "status": "not_available", "scope": (
        "Prospective financial language in the visible text of stored SEC 10-K and 10-K/A originals. "
        "Explicit annual tax-rate and capital-spending ranges retain their filing date and need review. Later interim guidance may revise them."),
        "documents_requested": len(filings), "documents_scanned": 0, "truncated": len(filings) > MAX_FILINGS,
        "passages": [], "documents": []}
    # Apply the UTF-8 byte cap in SQL, before any filing content reaches the worker.
    prefix = func.substr(RawDocument.raw_text, 1, MAX_BYTES + 1)
    encoded = func.convert_to(prefix, "UTF8") if db.get_bind().dialect.name == "postgresql" else cast(prefix, LargeBinary)
    for filing in filings[:MAX_FILINGS]:
        audit = {"accession": filing.accession_number, "status": "not_available", "truncated": False}
        result["documents"].append(audit)
        if filing.form_type not in {"10-K", "10-K/A"} or not SEC_ORIGINAL.fullmatch(filing.filing_url or ""):
            continue
        row = db.execute(select(RawDocument.id, func.substr(encoded, 1, MAX_BYTES + 1))
            .where(RawDocument.company_id == company_id, RawDocument.document_type == "sec_filing_metadata",
                   RawDocument.raw_payload_json["source_kind"].as_string() == "sec_edgar",
                   RawDocument.raw_payload_json["form_type"].as_string() == filing.form_type,
                   RawDocument.raw_payload_json["accession_number"].as_string() == filing.accession_number,
                   RawDocument.raw_payload_json["filing_date"].as_string() == filing.filing_date.isoformat(),
                   RawDocument.url == filing.filing_url, RawDocument.content_hash == build_sec_content_hash(filing))
        ).one_or_none()
        if row is None or not row[1]:
            continue
        document_id, raw = row
        clipped = len(raw) > MAX_BYTES
        audit.update(document_id=document_id, truncated=clipped)
        result["truncated"] |= clipped
        try:
            scan = _scan_original(company_id, document_id, raw, clipped)
        except (etree.ParserError, ValueError):
            continue
        if scan is None:
            continue
        result["documents_scanned"] += 1
        audit["status"] = "scanned"
        digest, matches = scan
        for index, (start, end, quote, labels) in enumerate(matches):
            if index == MAX_PER_FILING or len(result["passages"]) == MAX_PASSAGES:
                result["truncated"] = audit["truncated"] = True
                break
            result["passages"].append({"start": start, "end": end, "quote": quote, "metric_labels": list(labels),
                "annual_range": annual_outlook_range(quote),
                "document_id": document_id, "href": filing.filing_url,
                "publication_date": filing.filing_date.isoformat(), "cleaned_text_sha256": digest, "review_status": "needs_review"})
    if result["documents_scanned"]:
        result["status"] = "candidates_found" if result["passages"] else "no_match"
    return result
