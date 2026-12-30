"""
Hybrid Airport SERVQUAL Pipeline (Local NLP + DuckDB Advanced SQL + Logistic Driver Analysis)
Processes all 17,721 reviews in data/airport.csv across 741 global airports.
"""
from __future__ import annotations

import json
import re
from pathlib import Path

import duckdb
import numpy as np
import pandas as pd
from sklearn.linear_model import LogisticRegression
from sklearn.preprocessing import StandardScaler

BASE_DIR = Path(__file__).resolve().parents[1]
ONTOLOGY_PATH = BASE_DIR / "servqual_ontology.json"
CSV_PATH = BASE_DIR / "data" / "airport.csv"
OUT_DIR = BASE_DIR / "outputs"

SENT_SPLIT_RE = re.compile(r"[.!?;\n]+")
TOKEN_RE = re.compile(r"[a-z]+(?:-[a-z]+)?")

NEGATIONS = {"not", "no", "never", "hardly", "barely", "neither", "nor", "without", "lack", "lacking", "wasn", "weren", "isn", "aren", "don", "didn", "couldn", "wouldn"}

POS_WORDS = {
    "good": 1.0, "great": 1.5, "excellent": 1.8, "amazing": 1.8, "clean": 1.3, "spotless": 1.6,
    "fast": 1.4, "quick": 1.3, "quickly": 1.3, "efficient": 1.5, "smooth": 1.3, "easy": 1.2,
    "friendly": 1.5, "polite": 1.5, "helpful": 1.5, "kind": 1.4, "professional": 1.4,
    "comfortable": 1.3, "modern": 1.2, "spacious": 1.2, "pleasant": 1.3, "nice": 1.1,
    "best": 1.6, "love": 1.5, "welcoming": 1.4, "organized": 1.3, "prompt": 1.3, "free": 0.7,
    "impressive": 1.5, "wonderful": 1.6, "courteous": 1.5, "breeze": 1.4, "seamless": 1.5,
}

NEG_WORDS = {
    "bad": -1.2, "terrible": -1.8, "awful": -1.8, "horrible": -1.8, "worst": -1.9, "poor": -1.4,
    "dirty": -1.6, "filthy": -1.9, "disgusting": -1.9, "crowded": -1.2, "overcrowded": -1.5,
    "slow": -1.4, "sluggish": -1.4, "long": -0.9, "endless": -1.5, "wait": -0.7, "waiting": -0.7,
    "delay": -1.2, "delayed": -1.3, "delays": -1.3, "missed": -1.5, "lost": -1.6,
    "rude": -1.7, "unfriendly": -1.6, "arrogant": -1.7, "unhelpful": -1.6, "unprofessional": -1.7,
    "chaos": -1.7, "chaotic": -1.7, "disorganized": -1.6, "confusing": -1.3, "stressful": -1.4,
    "nightmare": -1.9, "disaster": -1.9, "broken": -1.4, "smelly": -1.6, "old": -0.7, "outdated": -1.2,
    "expensive": -0.9, "overpriced": -1.1, "uncomfortable": -1.4, "pathetic": -1.8, "useless": -1.7,
}


def score_sentence_sentiment(tokens: list[str]) -> float:
    """Negation-aware lexicon sentiment score mapped to [1.0, 5.0]."""
    score = 0.0
    hits = 0
    for i, tok in enumerate(tokens):
        val = POS_WORDS.get(tok, 0.0) or NEG_WORDS.get(tok, 0.0)
        if val != 0.0:
            window = tokens[max(0, i - 3) : i]
            if any(neg in window for neg in NEGATIONS):
                val = -val * 0.85
            score += val
            hits += 1
    if hits == 0:
        return 3.0
    avg = max(-2.0, min(2.0, score / hits))
    return round(3.0 + avg, 3)


def score_review_servqual(text: str, dim_keywords: dict[str, set[str]]) -> dict[str, float | None]:
    """Extract 5 SERVQUAL dimension scores (1.0-5.0) from unstructured review text."""
    dim_scores: dict[str, list[float]] = {d: [] for d in dim_keywords}
    for sent in SENT_SPLIT_RE.split((text or "").lower()):
        tokens = TOKEN_RE.findall(sent)
        if not tokens:
            continue
        tok_set = set(tokens)
        sent_l = sent
        matched_dims = []
        for dim, kws in dim_keywords.items():
            if tok_set & kws or any(" " in kw and kw in sent_l for kw in kws):
                matched_dims.append(dim)
        if not matched_dims:
            continue
        s_val = score_sentence_sentiment(tokens)
        for dim in matched_dims:
            dim_scores[dim].append(s_val)

    return {
        dim: (round(float(np.mean(vals)), 3) if vals else None)
        for dim, vals in dim_scores.items()
    }


def run_pipeline() -> dict:
    OUT_DIR.mkdir(parents=True, exist_ok=True)
    ontology = json.loads(ONTOLOGY_PATH.read_text(encoding="utf-8"))
    dim_keywords = {
        dim: set(cfg["keywords"])
        for dim, cfg in ontology["dimensions"].items()
    }

    df = pd.read_csv(CSV_PATH)
    # Score all 17,721 reviews
    extracted = [score_review_servqual(txt, dim_keywords) for txt in df["content"].fillna("")]
    ext_df = pd.DataFrame(extracted)
    for col in ext_df.columns:
        df[f"sq_{col}"] = ext_df[col]

    # Validate local NLP vs existing structured ratings where non-null
    rel_corr = df[["sq_reliability", "queuing_rating"]].dropna().corr().iloc[0, 1]
    tan_corr = df[["sq_tangibles", "terminal_cleanliness_rating"]].dropna().corr().iloc[0, 1]

    # DuckDB Advanced SQL: CTEs + Window Functions for airports with >= 20 reviews
    con = duckdb.connect(database=":memory:")
    con.register("reviews_scored", df)

    sql_query = """
    WITH airport_agg AS (
        SELECT
            airport_name,
            COUNT(*) AS review_count,
            ROUND(AVG(recommended), 4) AS recommend_rate,
            ROUND(AVG(overall_rating), 3) AS avg_overall_rating,
            ROUND(COALESCE(AVG(sq_tangibles), 3.0), 3) AS tangibles,
            ROUND(COALESCE(AVG(sq_reliability), 3.0), 3) AS reliability,
            ROUND(COALESCE(AVG(sq_responsiveness), 3.0), 3) AS responsiveness,
            ROUND(COALESCE(AVG(sq_assurance), 3.0), 3) AS assurance,
            ROUND(COALESCE(AVG(sq_empathy), 3.0), 3) AS empathy
        FROM reviews_scored
        GROUP BY airport_name
        HAVING COUNT(*) >= 20
    ),
    with_global AS (
        SELECT
            *,
            ROUND((tangibles + reliability + responsiveness + assurance + empathy) / 5.0, 3) AS servqual_composite,
            ROUND(AVG(tangibles) OVER (), 3) AS global_tangibles,
            ROUND(AVG(reliability) OVER (), 3) AS global_reliability,
            ROUND(AVG(responsiveness) OVER (), 3) AS global_responsiveness,
            ROUND(AVG(assurance) OVER (), 3) AS global_assurance,
            ROUND(AVG(empathy) OVER (), 3) AS global_empathy
        FROM airport_agg
    )
    SELECT
        *,
        ROUND(servqual_composite - ((global_tangibles + global_reliability + global_responsiveness + global_assurance + global_empathy) / 5.0), 3) AS gap_vs_global,
        RANK() OVER (ORDER BY servqual_composite DESC) AS servqual_rank
    FROM with_global
    ORDER BY servqual_rank ASC
    """
    airports_df = con.execute(sql_query).df()

    # Logistic Regression: which SERVQUAL dimension drives `recommended` (0/1) most?
    dims = ["sq_tangibles", "sq_reliability", "sq_responsiveness", "sq_assurance", "sq_empathy"]
    reg_df = df[dims + ["recommended"]].copy()
    for d in dims:
        reg_df[d] = reg_df[d].fillna(3.0)
    X = StandardScaler().fit_transform(reg_df[dims])
    y = reg_df["recommended"].astype(int).values
    clf = LogisticRegression(max_iter=500).fit(X, y)
    drivers = [
        {"dimension": d.replace("sq_", ""), "std_coef": round(float(c), 4)}
        for d, c in sorted(zip(dims, clf.coef_[0]), key=lambda x: abs(x[1]), reverse=True)
    ]

    summary = {
        "total_reviews": int(len(df)),
        "total_airports": int(df["airport_name"].nunique()),
        "qualified_airports_20plus": int(len(airports_df)),
        "validation_correlations": {
            "reliability_vs_queuing_rating_pearson": round(float(rel_corr), 4),
            "tangibles_vs_cleanliness_rating_pearson": round(float(tan_corr), 4),
        },
        "recommendation_drivers": drivers,
        "airports": json.loads(airports_df.to_json(orient="records")),
    }

    (OUT_DIR / "airport_servqual_summary.json").write_text(
        json.dumps(summary, ensure_ascii=False, indent=2), encoding="utf-8"
    )
    airports_df.to_csv(OUT_DIR / "airport_servqual_221.csv", index=False)
    print(f"[DONE] Scored {len(df)} reviews across {df['airport_name'].nunique()} airports ({len(airports_df)} with >=20 reviews).")
    print(f"[VALIDATION] Reliability vs Queuing r={rel_corr:.4f} | Tangibles vs Cleanliness r={tan_corr:.4f}")
    print("[DRIVERS OF RECOMMENDED=1]:", drivers)
    print("\nTOP 5 AIRPORTS BY SERVQUAL:")
    print(airports_df[["servqual_rank", "airport_name", "review_count", "servqual_composite", "recommend_rate"]].head(5).to_string(index=False))
    print("\nBOTTOM 5 AIRPORTS BY SERVQUAL:")
    print(airports_df[["servqual_rank", "airport_name", "review_count", "servqual_composite", "recommend_rate"]].tail(5).to_string(index=False))
    return summary


if __name__ == "__main__":
    run_pipeline()
