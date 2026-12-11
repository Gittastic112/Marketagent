"""Find an exact filing in SEC submissions, including the applicable historical shard."""
from datetime import date
import re

from app.providers.research_sources.errors import SourceAdapterError
from app.providers.safe_http import fetch_public_json
from app.services.sec_ingestion import SEC_SUBMISSIONS_URL, _sec_headers

from app.services.sec_filing_periods import FORMS


def _find(columns, accession, cik, source_url):
    numbers = columns.get("accessionNumber", [])
    if accession not in numbers:
        return None
    pos = numbers.index(accession)
    try:
        primary = columns["primaryDocument"][pos]
        filed = date.fromisoformat(columns["filingDate"][pos])
        end = date.fromisoformat(columns["reportDate"][pos])
        form = columns["form"][pos]
    except (TypeError, KeyError, IndexError, ValueError):
        raise SourceAdapterError("SEC_FILING_METADATA_INCOMPLETE", "SEC submissions lack complete filing metadata.") from None
    if form not in FORMS or end > filed or not re.fullmatch(r"[A-Za-z0-9_-][A-Za-z0-9_.-]*\.(?:htm|html)", primary or "", re.I):
        raise SourceAdapterError("SEC_FILING_UNSUPPORTED", "The filing lacks a supported interim or transition inline document.")
    directory = f"https://www.sec.gov/Archives/edgar/data/{int(cik)}/{accession.replace('-', '')}"
    return {"cik":cik, "accession":accession, "form":form, "filed":filed.isoformat(),
            "report_end":end.isoformat(), "filing_url":f"{directory}/{primary}",
            "index_url":f"{directory}/{accession}-index.htm", "submissions_url":source_url}


def fetch_period_filing(cik, accession, *, user_agent):
    url = SEC_SUBMISSIONS_URL.format(cik=cik)
    headers = _sec_headers(user_agent)
    data = fetch_public_json(url, headers=headers, max_bytes=16 * 1024 * 1024)
    if str(data.get("cik", "")).zfill(10) != cik:
        raise SourceAdapterError("SEC_FILING_ISSUER_MISMATCH", "SEC submissions returned a different issuer.")
    filings = data.get("filings", {})
    result = _find(filings.get("recent", {}), accession, cik, url)
    if result:
        return result
    year = int(accession.split("-")[1])
    # EDGAR accessions use the submitting entity's CIK; the archive directory uses the registrant's CIK.
    year += 1900 if year >= 90 else 2000
    shards = [s for s in filings.get("files", []) if isinstance(s, dict)
              and str(s.get("filingFrom", ""))[:4] <= str(year) <= str(s.get("filingTo", ""))[:4]
              and re.fullmatch(rf"CIK{cik}-submissions-[0-9]+\.json", s.get("name", ""))]
    if len(shards) > 4:
        raise SourceAdapterError("SEC_SUBMISSIONS_BUDGET", "The requested year spans too many submissions archives.")
    for shard in shards:
        source = "https://data.sec.gov/submissions/" + shard["name"]
        columns = fetch_public_json(source, headers=headers, max_bytes=16 * 1024 * 1024)
        result = _find(columns, accession, cik, source)
        if result:
            return result
    raise SourceAdapterError("SEC_FILING_NOT_FOUND", "The accession was not found in this issuer's submissions.", 404)
