"""Compare filtered PostgreSQL passage search with a local latent-semantic challenger.

Run inside the adapter profile with --corpus data/reviews/retrieval-benchmark-v1.json.
The script reads no application records. PostgreSQL ranks the supplied passage strings.
Only benchmark text and opaque Mock Data owner identifiers are used.
"""

import argparse
from collections import defaultdict
from datetime import UTC, datetime
from hashlib import sha256
from importlib.metadata import version
import json
from math import ceil
from pathlib import Path
from statistics import mean, median
from time import perf_counter_ns

import numpy as np
from sklearn.decomposition import TruncatedSVD
from sklearn.feature_extraction.text import TfidfVectorizer
from sklearn.preprocessing import normalize
from sqlalchemy import text
from threadpoolctl import threadpool_limits

from app.db.session import SessionLocal
from app.providers.research_sources.issuer_transcripts import EDITIONS, passages as transcript_passages
from app.schemas.evidence_passages import PassageFilters
from app.services.passage_similarity import has_query_support
from app.services.evidence_passages import iter_passages, lexical_scores, search_passages


ENCODER = "filtered-local-tfidf-lsa-v1"
SEMANTIC_FLOOR = 0.45
FUSION_K = 60
EXPECTED_CORPUS_SHA256 = "efe7ac0561a83a82f6b848c4ba9da2c2fddc2f95315e21fc1d7e61985989f5f4"
GATES = {
    "recall_at_3": "strict improvement",
    "mrr_at_3": "strict improvement",
    "no_answer_false_positives": "no increase",
    "excluded_records_returned": 0,
    "warm_search_p95_budget_ms": 750,
}


def file_hash(data):
    return sha256(data).hexdigest()


def elapsed(start):
    return (perf_counter_ns() - start) / 1e6


def utc(value):
    return datetime.fromisoformat(value).astimezone(UTC)


def verify_public_originals(corpus, root, transcript):
    """Reopen original bytes at their recorded digests and check normalized offsets used for each excerpt."""
    checks = []
    for key, source in corpus["sources"].items():
        if source["owner"]:
            continue
        source_rows = [p for p in corpus["passages"] if p["source"] == key]
        if source.get("original_file") and root:
            original = (root / source["original_file"]).read_bytes()
            extracted = (root / source["extracted_file"]).read_bytes()
            assert file_hash(extracted) == source["text_version"]
            text_ = extracted.decode()
            for p in source_rows:
                assert text_[p["start_char"] : p["end_char"]] == p["text"], p["id"]
        elif source.get("origin_receipt") and transcript:
            original = transcript.read_bytes()
            edition = next(e for e in EDITIONS if e.digest == source["source_version"])
            normalized = {(p["start"], p["end"]): p["text"] for p in transcript_passages(edition, original)}
            for p in source_rows:
                assert normalized[p["start_char"], p["end_char"]] == p["text"], p["id"]
        else:
            checks.append({"source": key, "status": "archived_original_not_requested"})
            continue
        assert file_hash(original) == source["source_version"], key
        checks.append(
            {
                "source": key,
                "status": "exact_hash_and_normalized_spans_verified",
                "original_sha256": file_hash(original),
                "passages": len(source_rows),
            }
        )
    return checks


def permitted(source, source_key, filters):
    if source["owner"] and source["owner"] != filters.get("user_id", "bench-owner"):
        return False
    if any(
        filters.get(k, v) != v
        for k, v in {
            "issuer": source["issuer"],
            "source_kind": source["source_kind"],
            "source": source_key,
            "source_version": source["source_version"],
        }.items()
    ):
        return False
    published_day = utc(source["published_at"]).date().isoformat()
    if not filters.get("date_from", "0001-01-01") <= published_day <= filters.get("date_to", "9999-12-31"):
        return False
    cutoff = filters.get("known_at")
    return not cutoff or max(utc(source["published_at"]), utc(source["observed_at"])) <= utc(cutoff)


def approved_passages(corpus, query):
    ordered = {name: pos for pos, name in enumerate(corpus["sources"], 1)}
    return sorted(
        [
            p
            for p in corpus["passages"]
            if permitted(corpus["sources"][p["source"]], p["source"], query["filters"])
        ],
        key=lambda p: (corpus["sources"][p["source"]]["source_kind"], ordered[p["source"]], p["start_char"]),
    )


def load_temporary_sources(db, corpus):
    """Only session-local benchmark relations exist on this search path; no live record is accessible."""
    db.execute(
        text(
            """CREATE TEMP TABLE raw_documents (
                id integer PRIMARY KEY, company_id integer, title text, raw_text text,
                content_hash text, published_at timestamptz, ingested_at timestamptz,
                created_at timestamptz, url text
            ) ON COMMIT DROP"""
        )
    )
    db.execute(
        text(
            """CREATE TEMP TABLE brief_sources (
                id integer PRIMARY KEY, company_id integer, title text, content_text text,
                source_sha256 text, as_of_date date, created_at timestamptz,
                extraction_json jsonb, user_id text, archived_at timestamptz, source_url text
            ) ON COMMIT DROP"""
        )
    )
    db.execute(text("SET LOCAL search_path TO pg_temp, pg_catalog"))
    issuers = {
        issuer: i for i, issuer in enumerate(sorted({s["issuer"] for s in corpus["sources"].values()}), 1)
    }
    records = {}
    for record_id, (source, metadata) in enumerate(corpus["sources"].items(), 1):
        items = [p for p in corpus["passages"] if p["source"] == source]
        body = "\n\n".join(p["text"] for p in items)
        params = dict(
            id=record_id,
            company=issuers[metadata["issuer"]],
            body=body,
            owner=metadata["owner"],
            title=source,
            digest=metadata["source_version"],
            url=metadata.get("url"),
            published=utc(metadata["published_at"]),
            observed=utc(metadata["observed_at"]),
        )
        records[source] = record_id
        if metadata["source_kind"] == "document":
            db.execute(
                text(
                    """INSERT INTO raw_documents
                    (id, company_id, title, raw_text, content_hash, published_at, ingested_at, created_at, url)
                    VALUES (:id, :company, :title, :body, :digest, :published, :observed, :observed, :url)"""
                ),
                params,
            )
        else:
            db.execute(
                text(
                    """INSERT INTO brief_sources
                    (id, company_id, title, content_text, source_sha256, as_of_date, created_at, user_id, source_url)
                    VALUES (:id, :company, :title, :body, :digest, :published, :observed, :owner, :url)"""
                ),
                params,
            )
    return issuers, records


def production_filters(filters, issuers, records):
    source = filters.get("source")
    return PassageFilters(
        company_id=issuers.get(filters.get("issuer")),
        record_id=records[source] if source else None,
        source_kind=filters.get("source_kind"),
        source_version=filters.get("source_version"),
        known_at=filters.get("known_at"),
        date_from=filters.get("date_from"),
        date_to=filters.get("date_to"),
    )


class LocalIndex:
    """Unsupervised dense passage embeddings. Fit separately inside each authorized candidate set."""

    def __init__(self, passages):
        self.fingerprint = None
        self.vectorizer = None
        if not passages:
            return
        self.vectorizer = TfidfVectorizer(
            ngram_range=(1, 2),
            stop_words="english",
            strip_accents="unicode",
            sublinear_tf=True,
        )
        sparse = self.vectorizer.fit_transform(p["text"] for p in passages)
        rank = min(16, max(1, len(passages) // 2), sparse.shape[1] - 1)
        self.model = None
        if len(passages) > 1:
            self.model = TruncatedSVD(n_components=rank, n_iter=7, random_state=11)
            self.vectors = normalize(self.model.fit_transform(sparse))
        else:
            # With one passage a rank-one projection maps all in-vocabulary words onto the same axis.
            self.vectors = sparse
        digest = sha256()
        digest.update(json.dumps(self.vectorizer.get_feature_names_out().tolist()).encode())
        digest.update(np.round(self.vectorizer.idf_, 10).astype("<f8").tobytes())
        if self.model is not None:
            digest.update(np.round(self.model.components_, 10).astype("<f8").tobytes())
        self.fingerprint = digest.hexdigest()

    def similarities(self, query):
        if self.vectorizer is None:
            return {}
        features = self.vectorizer.transform([query])
        if not features.nnz:
            return {}
        if self.model is None:
            scores = (self.vectors @ features.T).toarray().ravel()
        else:
            projected = normalize(self.model.transform(features))[0]
            scores = self.vectors @ projected
        return {i: float(value) for i, value in enumerate(scores) if value >= SEMANTIC_FLOOR}


def ranked(scores):
    # The corpus sequence is the stable input position; score sorts descending.
    return sorted(scores, key=lambda i: (-scores[i], i))


def combine(lexical, dense):
    merged = defaultdict(float)
    for order in (lexical, dense):
        for rank, pos in enumerate(order, start=1):
            merged[pos] += 1.0 / (FUSION_K + rank)
    return sorted(merged, key=lambda pos: (-merged[pos], pos))


def evaluate(db, corpus, repeats):
    cache, outcomes = {}, []
    methods = ("lexical", "hybrid", "guarded")
    issuers, records = load_temporary_sources(db, corpus)
    corpus_ids = {p["text"]: p["id"] for p in corpus["passages"]}
    assert len(corpus_ids) == len(corpus["passages"])
    # The frozen questions include a wrong-edition filter. Also verify each real edition
    # directly, including its original link, before timing either ranker.
    for source, metadata in corpus["sources"].items():
        filters = PassageFilters(source_kind=metadata["source_kind"], record_id=records[source],
                                 source_version=metadata["source_version"])
        hits = list(iter_passages(db, user_id=metadata["owner"] or "bench-owner", filters=filters))
        expected = [p["text"] for p in corpus["passages"] if p["source"] == source]
        assert [hit.quote for hit in hits] == expected, f"Edition filter mismatch for {source}"
        assert all(hit.source_url == metadata.get("url") for hit in hits), f"Original link mismatch for {source}"
    for query in corpus["queries"]:
        passages = approved_passages(corpus, query)
        ids = tuple(p["id"] for p in passages)
        if not set(query["relevant"]) <= set(ids):
            raise ValueError(f"Inaccessible gold label in {query['id']}")
        filters = production_filters(query["filters"], issuers, records)
        owner = query["filters"].get("user_id", "bench-owner")
        authorized = list(iter_passages(db, user_id=owner, filters=filters))
        actual_ids = tuple(
            corpus_ids[hit.quote]
            for hit in sorted(authorized, key=lambda h: (h.source_kind, h.record_id, h.start_char))
        )
        assert actual_ids == ids, f"Stored candidate filter mismatch for {query['id']}"
        started = perf_counter_ns()
        native = search_passages(db, query["q"], user_id=owner, filters=filters, limit=3)
        native_ms = elapsed(started)
        native_top = [corpus_ids[hit.quote] for hit in native.results]
        if ids not in cache:
            start = perf_counter_ns()
            index = LocalIndex(passages)
            cache[ids] = (index, elapsed(start))
        index = cache[ids][0]
        candidate_text = [p["text"] for p in passages]
        timings = {name: [] for name in methods}
        rankings = {}
        for iteration in range(repeats + 1):
            # Alternate execution order to avoid consistently assigning warmer DB caches to one arm.
            shift = iteration % len(methods)
            arms = methods[shift:] + methods[:shift]
            for arm in arms:
                start = perf_counter_ns()
                lex = ranked(lexical_scores(db, query["q"], candidate_text))
                order = lex
                if arm != "lexical":
                    semantic = ranked(index.similarities(query["q"]))
                    if arm == "guarded":
                        semantic = [i for i in semantic if has_query_support(query["q"], candidate_text[i])]
                    order = combine(lex, semantic)
                if iteration:
                    timings[arm].append(elapsed(start))
                ranked_ids = [ids[i] for i in order[:3]]
                if arm in rankings and rankings[arm] != ranked_ids:
                    raise RuntimeError(f"Unstable ranking {query['id']} {arm}")
                rankings[arm] = ranked_ids
        assert rankings["lexical"] == native_top, f"Stored lexical ranking mismatch for {query['id']}"
        outcomes.append(
            {
                "id": query["id"],
                "kind": query["kind"],
                "split": query["split"],
                "relevant": query["relevant"],
                "eligible_count": len(ids),
                "eligible_ids_sha256": file_hash(json.dumps(ids).encode()),
                "top3": rankings,
                "warm_ms": timings,
                "stored_baseline_ms": round(native_ms, 3),
            }
        )
    indexes = [
        {
            "eligible_ids_sha256": file_hash(json.dumps(ids).encode()),
            "size": len(ids),
            "index_ms": round(ms, 3),
            "encoder_state_sha256": model.fingerprint,
        }
        for ids, (model, ms) in cache.items()
    ]
    return outcomes, indexes


def score(rows, arm):
    answerable = [r for r in rows if r["relevant"]]
    negatives = [r for r in rows if not r["relevant"]]
    recall, reciprocal = [], []
    for row in answerable:
        gold, top = set(row["relevant"]), row["top3"][arm]
        recall.append(len(gold.intersection(top)) / len(gold))
        reciprocal.append(next((1.0 / rank for rank, id_ in enumerate(top, 1) if id_ in gold), 0))
    samples = sorted(ms for row in rows for ms in row["warm_ms"][arm])
    return {
        "queries": len(rows),
        "answerable": len(answerable),
        "no_answer": len(negatives),
        "recall_at_3": round(mean(recall), 6) if recall else None,
        "mrr_at_3": round(mean(reciprocal), 6) if reciprocal else None,
        "no_answer_false_positives": sum(bool(r["top3"][arm]) for r in negatives),
        "warm_ms_p50": round(median(samples), 3),
        "warm_ms_p95": round(samples[ceil(0.95 * len(samples)) - 1], 3),
    }


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--corpus", required=True, type=Path)
    parser.add_argument(
        "--originals-root",
        type=Path,
        help="Repository root containing the archived original filings and text extractions.",
    )
    parser.add_argument(
        "--transcript-original",
        type=Path,
        help="Original c13365a1exv99w1.htm SEC exhibit for the second March 2007 Bally edition.",
    )
    parser.add_argument("--repeats", default=7, type=int, choices=range(1, 51))
    args = parser.parse_args()
    content = args.corpus.read_bytes()
    if file_hash(content) != EXPECTED_CORPUS_SHA256:
        raise ValueError("Use the frozen v1 relevance corpus matching this benchmark.")
    corpus = json.loads(content)
    originals = verify_public_originals(corpus, args.originals_root, args.transcript_original)
    if any(file_hash(p["text"].encode()) != p["text_sha256"] for p in corpus["passages"]):
        raise ValueError("Stored passage hash mismatch")
    with SessionLocal() as db, threadpool_limits(limits=1):
        if db.get_bind().dialect.name != "postgresql":
            raise ValueError("A PostgreSQL connection is required for the shipped lexical baseline.")
        pg = db.scalar(text("SHOW server_version"))
        pgvector = (
            db.execute(
                text(
                    "SELECT default_version, installed_version FROM pg_available_extensions WHERE name='vector'"
                )
            )
            .mappings()
            .first()
        )
        outcomes, indexes = evaluate(db, corpus, args.repeats)
    metrics = {}
    for split in ("development", "held_out"):
        subset = [r for r in outcomes if r["split"] == split]
        metrics[split] = {
            kind: {arm: score(rows, arm) for arm in ("lexical", "hybrid", "guarded")}
            for kind, rows in [
                ("all", subset),
                *((k, [r for r in subset if r["kind"] == k]) for k in sorted({r["kind"] for r in subset})),
            ]
        }
    baseline, challenger = (metrics["held_out"]["all"][name] for name in ("lexical", "hybrid"))
    passed = {
        "recall_at_3": challenger["recall_at_3"] > baseline["recall_at_3"],
        "mrr_at_3": challenger["mrr_at_3"] > baseline["mrr_at_3"],
        "no_answer_false_positives": challenger["no_answer_false_positives"]
        <= baseline["no_answer_false_positives"],
        "excluded_records_returned": all(
            set(out["top3"][arm]) <= {p["id"] for p in approved_passages(corpus, query)}
            for out, query in zip(outcomes, corpus["queries"], strict=True)
            for arm in ("lexical", "hybrid", "guarded")
        ),
        "warm_search_p95_budget_ms": challenger["warm_ms_p95"] < GATES["warm_search_p95_budget_ms"],
    }
    for row in outcomes:
        row.pop("warm_ms")
    result = {
        "checked_at": datetime.now(UTC).isoformat(),
        "corpus_version": corpus["version"],
        "corpus_sha256": EXPECTED_CORPUS_SHA256,
        "source_originals": originals,
        "scorer": "PostgreSQL english to_tsvector and websearch_to_tsquery with ts_rank_cd on passage bodies",
        "challenger": {
            "id": ENCODER,
            "method": "word unigram/bigram sublinear TF-IDF, English stop list, local truncated SVD up to 16 dimensions, cosine threshold and equal reciprocal rank fusion",
            "min_cosine": SEMANTIC_FLOOR,
            "fusion_constant": FUSION_K,
            "random_seed": 11,
            "query_or_label_training": False,
            "external_requests": 0,
        },
        "guarded": {
            "scope": "Exploratory only. Developed after inspection of these questions. Needs a new holdout.",
            "method": "Preserve lexical hits. Require topical and numeric word support for semantic additions.",
        },
        "environment": {
            "postgresql": pg,
            "pgvector_available": dict(pgvector) if pgvector else None,
            "packages": {p: version(p) for p in ("scikit-learn", "numpy", "scipy", "threadpoolctl")},
        },
        "measurement": {
            "k": 3,
            "warm_repetitions_per_query_per_arm": args.repeats,
            "candidate_selection": "One filter pass before all three rankers. A separate local index is fitted for each exact authorized candidate set. Identity, source type, source version, observed time, public date, and owner filters are independently checked in production route tests.",
            "latency": "Timer includes PostgreSQL scoring round trip and, for the challenger, local query embedding/ranking. Excludes request transport, passage parsing, initial index fit and statement setup. One warm-up per arm. Index fit and one native stored search time per query are separate.",
            "stored_baseline": "Transaction-local PostgreSQL relations store each source's selected excerpts, corpus edition identifier and source URL where supplied. The production passage filter, chunker and search function compute text digests on the excerpt bodies. Historical dates simulate the source's known observation. For every query the full eligible set and ordered baseline top three must match independent eligibility and PostgreSQL scoring. No permanent rows are read or written.",
        },
        "gates": GATES,
        "gate_results": passed,
        "all_gates_passed": all(passed.values()),
        "decision": (
            "Eligible for independent deployment review." if all(passed.values())
            else "Retain PostgreSQL lexical retrieval. The challenger failed one or more declared gates."
        ),
        "metrics": metrics,
        "index_builds": indexes,
        "per_query": outcomes,
        "limitations": [
            "Small, deliberately selected single-author English sample with no inter-rater agreement study. No claims for a broader universe of filings, languages or portfolios.",
            "Private-record checks use separately labeled Mock Data. Source filters and answer relevance measure different things; a wrong issuer is never an acceptable semantic match.",
            "These embeddings are fitted locally on the eligible corpus using LSA. They do not qualify a pretrained neural model, vector database index, production throughput or scale. Source text stayed within the local evaluation process and PostgreSQL service.",
            "The ranking comparison uses normalized selected excerpts from the original documents. Live intake of SEC HTML, full-filing paragraph boundaries and page mapping require separate checks.",
        ],
    }
    print(json.dumps(result, indent=2))


if __name__ == "__main__":
    main()
