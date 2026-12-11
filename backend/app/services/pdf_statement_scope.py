"""Entity coverage printed in a PDF's financial statement headings."""
import re


_SCOPE = r"(consolidated|stand[ -]?alone|separate|parent(?: company)?(?:[ -]only)?|company[ -]only)"
_STATEMENT = r"(?:financial statements?|statements? of|cash flow statements?|income statements?|balance sheets?|profit and loss accounts?)"
_HEADING = re.compile(rf"^(?:(?:condensed|audited|unaudited)\s+)*{_SCOPE}\s+{_STATEMENT}\b", re.I)
_SUFFIX = re.compile(rf"^{_STATEMENT}(?:\s+of\s+(?:the\s+)?|\s*\(){_SCOPE}\)?[.:]?$", re.I)
_PAGE = re.compile(r"^\[Page (\d+)\]\s*$", re.M)


def printed_entity_scope(text: str) -> str | None:
    scopes = set()
    for line in text.splitlines():
        line = " ".join(line.split())
        heading = _HEADING.match(line) or _SUFFIX.fullmatch(line)
        if heading:
            raw = heading[1].casefold()
            if raw.startswith("stand"):
                raw = "standalone"
            elif raw.startswith(("parent", "company")):
                raw = "parent_only"
            scopes.add(raw)
    if len(scopes) > 1:
        return "ambiguous"
    return next(iter(scopes), None)


def permits_group_annual_destination(candidate, page_scopes=None) -> bool:
    locator = candidate.source_locator_json or {}
    if not (str(locator.get("type", "")).startswith("pdf_") or candidate.extraction_method.startswith("pdf_")):
        return True
    continuation = locator.get("continuation") or {}
    if not isinstance(continuation, dict):
        return False
    if any(value is not None and not isinstance(value, str)
           for value in (locator.get("reporting_entity_scope"), continuation.get("statement_scope"))):
        return False
    scopes = {locator.get("reporting_entity_scope"), continuation.get("statement_scope"),
              printed_entity_scope(candidate.source_section or "")} - {None}
    # Older candidates may have been reviewed before the entity heading was recorded.
    # Recheck only the candidate's original page, never a different part of the same report.
    if not locator.get("reporting_entity_scope") and candidate.source_page and candidate.raw_document:
        cache = {} if page_scopes is None else page_scopes
        document_key = id(candidate.raw_document)
        if document_key not in cache:
            parts = _PAGE.split(candidate.raw_document.raw_text or "")
            per_page = {}
            for page, text in zip(parts[1::2], parts[2::2]):
                per_page.setdefault(int(page), set()).add(printed_entity_scope(text))
            cache[document_key] = per_page
        scopes.update(cache[document_key].get(candidate.source_page, set()))
    return not any(scope and scope != "consolidated" for scope in scopes)
