"""Run the opt-in related search against the same frozen questions, in temporary PostgreSQL tables."""
import json
from pathlib import Path
from time import perf_counter_ns

from evaluate_passage_retrieval import (
    EXPECTED_CORPUS_SHA256, approved_passages, elapsed, file_hash,
    load_temporary_sources, production_filters, score,
)
from app.db.session import SessionLocal
from app.services.evidence_passages import search_passages


def evaluate(db, corpus):
    issuers, records = load_temporary_sources(db, corpus)
    identities = {p["text"]: p["id"] for p in corpus["passages"]}
    if len(identities) != len(corpus["passages"]):
        raise ValueError("Passage text is ambiguous")
    rows = []
    for query in corpus["queries"]:
        eligible = {p["id"] for p in approved_passages(corpus, query)}
        filters = production_filters(query["filters"], issuers, records)
        owner = query["filters"].get("user_id", "bench-owner")
        result = {**{k: query[k] for k in ("id", "split", "relevant")}, "warm_ms": {}, "top3": {}}
        for related, method in ((False, "lexical"), (True, "related")):
            times = []
            for _ in range(4):
                start = perf_counter_ns()
                response = search_passages(db, query["q"], user_id=owner, filters=filters, limit=3, related=related)
                times.append(elapsed(start))
                ids = [identities[hit.quote] for hit in response.results]
                if not set(ids) <= eligible or result["top3"].setdefault(method, ids) != ids:
                    raise ValueError("Ineligible or unstable passage")
            result["warm_ms"][method] = times[1:]
        if result["top3"]["lexical"] and result["top3"]["lexical"] != result["top3"]["related"]:
            raise ValueError("First-pass matches were changed")
        rows.append(result)
    metrics = {split: {arm: score([r for r in rows if r["split"] == split], arm)
                    for arm in ("lexical", "related")} for split in ("development", "held_out")}
    return metrics, [row["id"] for row in rows if not row["relevant"] and row["top3"]["related"]]


if __name__ == "__main__":
    raw = Path("data/reviews/retrieval-benchmark-v1.json").read_bytes()
    if file_hash(raw) != EXPECTED_CORPUS_SHA256:
        raise ValueError("Benchmark hash mismatch")
    with SessionLocal() as db:
        if db.get_bind().dialect.name != "postgresql" or not db.get_bind().url.database.endswith("_e2e"):
            raise ValueError("Run in the disposable PostgreSQL E2E environment")
        metrics, false_positives = evaluate(db, json.loads(raw))
        print(json.dumps({"method": "local_tfidf_fallback_v1", "corpus_sha256": file_hash(raw),
            "qualification": "Internal comparison only. This benchmark informed the choice of threshold.",
            "metrics": metrics, "unsupported_result_queries": false_positives}, indent=2))
