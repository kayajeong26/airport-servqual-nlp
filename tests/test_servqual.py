import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

from servqual_pipeline import score_review_servqual, score_sentence_sentiment


def test_negation_flips_sentiment():
    pos = score_sentence_sentiment(["the", "restroom", "was", "very", "clean"])
    neg = score_sentence_sentiment(["the", "restroom", "was", "not", "clean"])
    assert pos > 3.5
    assert neg < 2.5


def test_servqual_dimension_extraction():
    kws = {
        "tangibles": {"clean", "restroom", "wifi"},
        "reliability": {"queue", "baggage"},
        "responsiveness": {"slow", "fast"},
        "assurance": {"staff", "rude"},
        "empathy": {"wheelchair"},
    }
    review = "The restroom was dirty. Long queue at baggage claim. Staff were polite and helpful."
    res = score_review_servqual(review, kws)
    assert res["tangibles"] is not None and res["tangibles"] < 3.0
    assert res["reliability"] is not None and res["reliability"] < 3.0
    assert res["assurance"] is not None and res["assurance"] > 3.0
    assert res["empathy"] is None
