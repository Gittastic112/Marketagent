"""Qualified issuer-authored SEC call exhibits and stable passages in their prepared remarks."""

from dataclasses import dataclass
from datetime import datetime
from difflib import SequenceMatcher
from hashlib import sha256
import re

from lxml import html

from app.providers.research_sources.errors import SourceAdapterError
from app.providers.safe_http import fetch_public_json
from app.services.filing_guidance_passages import annual_outlook_range
from app.services.sec_ingestion import _sec_headers, fetch_sec_filing_text

CIK = "0000770944"
COVERAGE = "Two Bally Total Fitness prepared-remarks calls and their SEC amendments, June 2006 and March 2007. Selected management passages only."
EDGAR = "https://www.sec.gov/Archives/edgar/data/770944/"


@dataclass(frozen=True)
class Edition:
    call: str
    title: str
    accession: str
    exhibit: str
    accepted: str
    digest: str
    version: int

    @property
    def published(self):
        return datetime.fromisoformat(self.accepted)

    @property
    def call_id(self):
        return f"{CIK}:{self.call}"

    @property
    def url(self):
        return EDGAR + self.accession.replace("-", "") + "/" + self.exhibit


E = Edition
FIRST = "Fiscal 2005 and first-quarter 2006 earnings call"
SECOND = "March 2007 investor update"
EDITIONS = (
    E(
        "2006-06-28",
        FIRST,
        "0000950137-06-007366",
        "c06397exv99w1.htm",
        "2006-06-28T21:18:15+00:00",
        "66a86a4941dc5b46847198d834cd85c93848b15626181267545955e9f80ee10b",
        1,
    ),
    E(
        "2006-06-28",
        FIRST,
        "0000950137-06-007463",
        "c06452exv99w1.htm",
        "2006-06-29T21:03:28+00:00",
        "96317eed52b630b99174005e1dff0b787b2919805ae8f1d8f5e53ef0fc09c828",
        2,
    ),
    E(
        "2007-03-15",
        SECOND,
        "0000950137-07-003928",
        "c13365exv99w1.htm",
        "2007-03-16T16:23:01+00:00",
        "fdd9055fd08ec2b2979d5ea52acadb6eb05a4a30c3b37cdc98261cdb38971101",
        1,
    ),
    E(
        "2007-03-15",
        SECOND,
        "0000950137-07-003964",
        "c13365a1exv99w1.htm",
        "2007-03-16T19:17:11+00:00",
        "89532b6f55a673b6ef2297a4efe7a7f27642b063ccfd97d20ee03f569f77fccb",
        2,
    ),
)
# Exact <DOCUMENT> sections from the complete SEC submissions. See
# data/reviews/issuer-transcript-delivery-20261213.json for the independent captures.
SUBMISSION_DIGESTS = {
    "0000950137-06-007366": "233f1ad024b9f18e3466c7fc25844cc2050785c5ed7a8cce151c9fc22fa47c18",
    "0000950137-06-007463": "2c8f8b4ab7b3468088f84adaf106172d3cc3a28f2c29664a143681e13a0d4184",
    "0000950137-07-003928": "ac42c5ab32861903b7ff30550846253d3306b07e2af9f1c5e4ec66fbce2919ae",
    "0000950137-07-003964": "dc76e821736cd9e7e7f0b8dfde08b52416463bcb9fd709011519aacefdaa9603",
}
# Only the empty, same-origin script observed directly before the closing body.
# Keep the exact received text for storage, review and verification on every read.
_DELIVERY_SCRIPT = re.compile(
    r'<script type="text/javascript"  src="/[a-zA-Z0-9]{6}/[a-zA-Z0-9]{5}/[a-zA-Z0-9]{5}'
    r'/[a-zA-Z0-9]{4}/[a-zA-Z0-9]{14}/[a-zA-Z0-9]{8}/[a-zA-Z0-9]{6}/[a-zA-Z0-9]{6}"></script>(?=</BODY>)'
)
SUBMISSIONS = f"https://data.sec.gov/submissions/CIK{CIK}.json"


def discover_filings(start, cutoff, user_agent):
    """Poll eligible SEC notices, including their historical shard when the recent window does not extend far enough."""
    try:
        headers = _sec_headers(user_agent)
    except ValueError:
        raise SourceAdapterError(
            "SEC_IDENTITY_NOT_CONFIGURED",
            "Live SEC transcript discovery requires a configured SEC contact identity.",
            503,
        ) from None
    try:
        data = fetch_public_json(SUBMISSIONS, headers=headers, max_bytes=16 * 1024 * 1024)
        if str(data["cik"]).zfill(10) != CIK:
            raise ValueError
        recent = data["filings"]["recent"]
        pages = [recent]
        shards = [
            item
            for item in data["filings"].get("files", [])
            if item["filingFrom"] <= cutoff.date().isoformat() and item["filingTo"] >= start.isoformat()
        ]
        if len(shards) > 4:
            raise SourceAdapterError(
                "TRANSCRIPT_DISCOVERY_BUDGET", "Select a shorter SEC discovery window.", 422
            )
        for item in shards:
            if not re.fullmatch(rf"CIK{CIK}-submissions-[0-9]+\.json", item["name"]):
                raise ValueError
            pages.append(
                fetch_public_json(
                    "https://data.sec.gov/submissions/" + item["name"],
                    headers=headers,
                    max_bytes=16 * 1024 * 1024,
                )
            )
        notices = {}
        for page in pages:
            for acc, form, filed, accepted in zip(
                *(page[k] for k in ("accessionNumber", "form", "filingDate", "acceptanceDateTime")),
                strict=True,
            ):
                if (
                    form not in {"8-K", "8-K/A"}
                    or not start.isoformat() <= filed <= cutoff.date().isoformat()
                ):
                    continue
                pub = datetime.fromisoformat(accepted)
                if pub.tzinfo is None or not re.fullmatch(r"[0-9]{10}-[0-9]{2}-[0-9]{6}", acc):
                    raise ValueError
                if pub <= cutoff:
                    notices[acc] = {
                        "accession": acc,
                        "form": form,
                        "filed": filed,
                        "published_at": pub.isoformat(),
                    }
        return notices, len(pages)
    except SourceAdapterError:
        raise
    except Exception:
        raise SourceAdapterError(
            "TRANSCRIPT_DISCOVERY_UNAVAILABLE",
            "The complete official SEC notice window could not be verified.",
            502,
            retryable=True,
        ) from None


EXECUTIVES = {
    "Paul Toback": "President, CEO and Chairman",
    "Ron Eidell": "Senior Vice President, Finance",
    "Bill Fanelli": "Senior Vice President, Planning and Development",
    "Barry Elson": "Acting CEO",
    "Don Kornstein": "Interim Chairman",
}
TOPICS = (
    ("Club closures", r"clos(?:ing|ed|ure).{0,45}clubs?"),
    ("Membership collections", r"cash collections?|cash sales|membership revenues?"),
    ("Operating costs", r"cost sav|operating expenses?|reducing expenses"),
    ("Cash and liquidity", r"liquidity|cash flow|free cash|financial position|financial leverage"),
    ("Revenue", r"\brevenues?\b|\bnet sales\b"),
    ("Club investment", r"capital expenditures?|capital investment|club upgrades"),
)
QUALIFIER = re.compile(
    r"do not (?:provide|give)|not (?:providing|giving) (?:any )?guidance|cannot (?:provide|project)|unable to (?:predict|quantify)",
    re.I,
)
OUTLOOK = re.compile(
    r"\b(?:we (?:expect|anticipate|forecast|project)|is expected to continue|we continue to expect|our outlook)\b",
    re.I,
)
AMBITION = re.compile(
    r"\b(?:our (?:goal|intent|ambition)|we (?:intend|aim|aspire|hope)|with a view to)\b", re.I
)
PAST = re.compile(
    r"\b(?:was|were|grew|fell|has|have|had|accomplished|reported|resulted|increased|decreased|completed)\b",
    re.I,
)


def verified_text(edition, text):
    if isinstance(text, str) and text.isascii():
        if sha256(text.encode("ascii")).hexdigest() == edition.digest:
            return text
        pinned = SUBMISSION_DIGESTS.get(edition.accession)
        if pinned:
            section = _DELIVERY_SCRIPT.sub("", text, count=1)
            if sha256(section.encode("ascii")).hexdigest() == pinned:
                return text
    raise SourceAdapterError(
        "TRANSCRIPT_ORIGINAL_CHANGED",
        "The retained or received exhibit does not match its qualified source hash.",
        409,
    )


def fetch_edition(edition, user_agent):
    try:
        text = fetch_sec_filing_text(edition.url, user_agent=user_agent)
    except Exception:
        raise SourceAdapterError(
            "TRANSCRIPT_SOURCE_UNAVAILABLE",
            "The official SEC transcript exhibit could not be retrieved.",
            502,
            retryable=True,
        ) from None
    return verified_text(edition, text)


def classify(line):
    if QUALIFIER.search(line):
        return "explicit_non_guidance"
    if AMBITION.search(line):
        return "aspiration"
    if OUTLOOK.search(line) or annual_outlook_range(line):
        return "management_guidance"
    return "historical" if PAST.search(line) else "unclassified"


def passages(edition, source):
    tree = html.fromstring(source, parser=html.HTMLParser(no_network=True, remove_comments=True))
    speaker, position, segments = None, 0, []
    for element in tree.xpath("//div[not(.//div) and not(ancestor::table)]"):
        block = " ".join(element.text_content().split())
        block_start = position
        position += len(block) + 1
        if not block:
            continue
        heading = next(
            (
                name
                for name in EXECUTIVES
                if re.fullmatch(re.escape(name) + r"(?:\s*(?:\(.*\)|- Bally Total.*))?", block, re.I)
            ),
            None,
        )
        if heading:
            speaker = heading
            continue
        if block == "Operator" or "open the line for questions" in block.lower():
            speaker = None
        if not speaker or "forward-looking statement" in block.lower():
            continue
        for match in re.finditer(r".+?(?:[.!?](?=\s+[A-Z]|$)|$)", block):
            line = match[0].strip()
            topic = next((name for name, pattern in TOPICS if re.search(pattern, line, re.I)), None)
            if not topic or not 12 <= len(line) <= 900:
                continue
            start = block_start + match.start() + len(match[0]) - len(match[0].lstrip())
            segments.append(
                {
                    "speaker": speaker,
                    "speaker_role": EXECUTIVES[speaker],
                    "section": "prepared_remarks",
                    "text": line,
                    "start": start,
                    "end": start + len(line),
                    "classification": classify(line),
                    "topic": topic,
                    "numeric_assumption_allowed": False,
                }
            )
    return segments


def align(edition, current, previous):
    """Exact matches first. An edited passage inherits an anchor only on an unambiguous mutual match."""
    remaining = set(range(len(previous)))
    matches = {}
    for i, row in enumerate(current):
        exact = [
            j
            for j in remaining
            if (row["text"], row["speaker"]) == (previous[j]["text"], previous[j]["speaker"])
        ]
        if len(exact) == 1:
            matches[i] = exact[0]
            remaining.remove(exact[0])

    def similarity(row, old):
        if row["speaker"] != old["speaker"] or row["topic"] != old["topic"]:
            return 0.0
        return SequenceMatcher(None, row["text"].lower(), old["text"].lower(), autojunk=False).ratio()

    scores = {
        (i, j): similarity(row, previous[j])
        for i, row in enumerate(current)
        if i not in matches
        for j in remaining
    }
    for i in sorted({i for i, j in scores}):
        choices = sorted(((s, j) for (k, j), s in scores.items() if k == i), reverse=True)
        if not choices or choices[0][0] < 0.72 or len(choices) > 1 and choices[0][0] - choices[1][0] < 0.08:
            continue
        score, j = choices[0]
        if any(other > score - 0.08 for (k, jj), other in scores.items() if jj == j and k != i):
            continue
        matches[i] = j
    for i, row in enumerate(current):
        prior = previous[matches[i]] if i in matches else None
        row["anchor"] = (
            prior["anchor"]
            if prior
            else sha256(
                f"{edition.call_id}|{edition.accession}|{row['speaker']}|{row['start']}|{row['text']}".encode()
            ).hexdigest()[:32]
        )
        row["change"] = (
            ("unchanged" if prior["text"] == row["text"] else "corrected")
            if prior
            else ("original" if edition.version == 1 else "added")
        )
    return current
