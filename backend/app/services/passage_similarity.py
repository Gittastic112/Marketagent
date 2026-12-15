"""Local TF-IDF fallback for plain questions. Fit only inside the caller's authorized scope."""
from collections import Counter
from itertools import islice
from math import log, sqrt
import re

from app.schemas.evidence_passages import PassageSearchRead

MAX_PASSAGES = 4000
WORDS = re.compile(r"[a-z0-9]+")
FILLER = frozenset(("a an and are as at be been being by can did do does for from had has have how i in is it its "
    "of on that the their these this to was were what when where which who why will with would").split())
OPERATORS = {"or", "no", "not", "without", "except", "never"}


def _terms(words):
    for word in words:
        if word in FILLER:
            continue
        if len(word) > 5 and word.isalpha():
            for ending in ("ing", "ed", "s"):
                if word.endswith(ending) and not word.endswith("ss"):
                    word = word[:-len(ending)]
                    break
        yield word


def query_terms(query):
    if not re.fullmatch(r"[a-zA-Z0-9 ]+\??", query):
        return set()
    words = WORDS.findall(query.casefold())
    if OPERATORS.intersection(words):
        return set()
    terms = tuple(dict.fromkeys(_terms(words)))
    return terms if 3 <= len(terms) <= 16 else set()


def _supported(terms, matched):
    required = {terms[0]} | {word for word in terms if any(c.isdigit() for c in word)}
    return len(matched) >= 2 and len(matched) * 2 >= len(terms) and required <= matched


def has_query_support(query, text):
    """Offline semantic experiment using the same topic and number rules as related passages."""
    terms = query_terms(query)
    return bool(terms) and _supported(terms, set(terms).intersection(_terms(WORDS.findall(text.casefold()))))


def local_matches(passages, terms, limit):
    candidates = list(islice(passages, MAX_PASSAGES + 1))
    if len(candidates) > MAX_PASSAGES:
        return PassageSearchRead(ranking_method="related_scope_too_large", results=[])
    counts = [Counter(_terms(WORDS.findall(row.quote.casefold()))) for row in candidates]
    frequency = Counter(word for doc in counts for word in doc)
    weights = {word: (1 + log((1 + len(counts)) / (1 + frequency[word]))) ** 2
               for word in frequency.keys() | set(terms)}
    query_norm = sqrt(sum(weights[word] for word in sorted(terms)))
    ranked = []
    # Do not answer a question about a missing topic with a match on generic
    # measurement words later in the question. Keep every numeric qualifier.
    for row, doc in zip(candidates, counts, strict=True):
        matched = set(terms).intersection(doc)
        if not _supported(terms, matched):
            continue
        # Sublinear term frequency reduces the influence of repeated boilerplate.
        dot = sum(weights[w] * (1 + log(doc[w])) for w in sorted(matched))
        norm = sqrt(sum(weights[w] * (1 + log(tf)) ** 2 for w, tf in doc.items()))
        row.rank = dot / (query_norm * norm)
        if row.rank >= 0.12:
            ranked.append(row)
    ranked.sort(key=lambda hit: (-hit.rank, hit.source_kind, hit.record_id, hit.start_char))
    return PassageSearchRead(ranking_method="local_tfidf_fallback_v1", results=ranked[:limit])
