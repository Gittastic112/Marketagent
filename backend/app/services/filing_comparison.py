"""Compare annual observations in authenticated, retained Company Facts captures."""
from collections import defaultdict
from datetime import date
import math
import re

from app.services.sec_xbrl_extractor import ANNUAL_DURATION_METRICS, _annual_observations


def _days(end, start):
    return (date.fromisoformat(end) - date.fromisoformat(start)).days


def _unique(items):
    if len(items) != 1:
        return None
    concept, unit, start, amount, invalid = next(iter(items))
    return None if invalid else (concept, unit, start, amount)


def compare_filings(history, currency, cik):
    # The same accession can occur in many captures and can repeat prior-year comparatives.
    by_filing = defaultdict(lambda: defaultdict(set))
    annual_ends = defaultdict(set)
    for native in history:
        for item in _annual_observations(native, currency):
            row, metric = item["observation"], item["metric_code"]
            accession, filed, end = row.get("accn"), row.get("filed"), row["end"]
            if not re.fullmatch(r"[0-9]{10}-[0-9]{2}-[0-9]{6}", str(accession)):
                continue
            try:
                if _days(filed, end) < 0:
                    continue
            except (TypeError, ValueError):
                continue
            key = (filed, accession, row["form"])
            start = row.get("start")
            invalid = bool(row.get("dimensions") or row.get("segment"))
            if metric in ANNUAL_DURATION_METRICS:
                invalid |= not (349 <= _days(end, start) <= 379)
                if not invalid:
                    annual_ends[key].add(end)
            elif start is not None:
                invalid = True
            by_filing[key][metric, end].add((item["concept"], item["unit"], str(start or ""), row["val"], invalid))

    order = sorted(by_filing, reverse=True)
    if len(order) < 2 or len({key[0] for key in order[:3]}) != len(order[:3]):
        return None
    new, old = order[:2]
    if new[1] == old[1] or not annual_ends[new] or not annual_ends[old]:
        return None
    after, before = max(annual_ends[new]), max(annual_ends[old])
    if after != before and not 350 <= _days(after, before) <= 380:
        return None

    def source(key, end):
        path = f"{int(cik)}/{key[1].replace('-', '')}/{key[1]}-index.html"
        return dict(filed=key[0], accession=key[1], form=key[2], end=end,
                    url=f"https://www.sec.gov/Archives/edgar/data/{path}")

    changes, held, unchanged = [], set(), 0
    pairs = [("revision", end, end) for end in sorted(annual_ends[new] & annual_ends[old], reverse=True)]
    if after != before:
        pairs.append(("annual", before, after))
    for basis, left, right in pairs:
        previous = {m for m, d in by_filing[old] if d == left}
        current = {m for m, d in by_filing[new] if d == right}
        for metric in sorted(previous | current if right == after else previous & current):
            a = _unique(by_filing[old].get((metric, left), set()))
            b = _unique(by_filing[new].get((metric, right), set()))
            if (not a or not b or a[:2] != b[:2] or
                    (basis == "revision" and a[2] != b[2]) or
                    (a[2] and abs(_days(left, a[2]) - _days(right, b[2])) > 8)):
                held.add(metric)
                continue
            delta = b[3] - a[3]
            if not math.isfinite(delta):
                held.add(metric)
            elif delta == 0:
                unchanged += 1
            else:
                changes.append(dict(basis=basis, metric=metric, concept=a[0], unit=a[1],
                                    previous=a[3], latest=b[3], delta=delta, previous_end=left, latest_end=right))
    return dict(previous=source(old, before), latest=source(new, after),
                changes=changes, unchanged=unchanged, held=sorted(held))
