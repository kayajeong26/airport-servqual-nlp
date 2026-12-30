"""
LLM SERVQUAL Validator (Stage 2 Deep Validation)
Runs Gemini CoT + Pydantic Schema-Constrained JSON extraction on a stratified sample
of global hub airport reviews to extract qualitative pain points and benchmark Local NLP MAE.
"""
from __future__ import annotations

import json
import os
import time
from pathlib import Path

import numpy as np
import pandas as pd
from dotenv import load_dotenv
from google import genai
from pydantic import BaseModel, Field

BASE_DIR = Path(__file__).resolve().parents[1]
CSV_PATH = BASE_DIR / "data" / "airport.csv"
OUT_DIR = BASE_DIR / "outputs"

HUBS = [
    "singapore-changi-airport",
    "london-heathrow-airport",
    "los-angeles-lax-airport",
    "dubai-airport",
    "paris-cdg-airport",
]


class ServqualExtraction(BaseModel):
    tangibles_score: float = Field(ge=1.0, le=5.0)
    reliability_score: float = Field(ge=1.0, le=5.0)
    responsiveness_score: float = Field(ge=1.0, le=5.0)
    assurance_score: float = Field(ge=1.0, le=5.0)
    empathy_score: float = Field(ge=1.0, le=5.0)
    primary_pain_point: str
    reasoning: str


def main():
    load_dotenv(BASE_DIR.parent / "job-simulator" / ".env")
    client = genai.Client(api_key=os.environ["GEMINI_API_KEY"])
    df = pd.read_csv(CSV_PATH)

    # Sample 3 reviews per hub (15 total)
    samples = []
    for h in HUBS:
        sub = df[df["airport_name"] == h].head(3)
        for _, row in sub.iterrows():
            samples.append(row)

    results = []
    for row in samples:
        prompt = (
            "Score this airport review across the 5 SERVQUAL dimensions (1.0=very negative, 3.0=neutral/not mentioned, 5.0=very positive).\n"
            "Use Chain-of-Thought: identify mentioned aspects (Tangibles, Reliability, Responsiveness, Assurance, Empathy), "
            "detect any sarcasm or negation, and output valid JSON.\n\n"
            f"Airport: {row['airport_name']}\nTitle: {row['title']}\nReview: {str(row['content'])[:1500]}"
        )
        for attempt in range(3):
            try:
                resp = client.models.generate_content(
                    model="gemini-3.5-flash-lite",
                    contents=prompt,
                    config={
                        "response_mime_type": "application/json",
                        "response_schema": ServqualExtraction,
                        "temperature": 0.1,
                    },
                )
                ext = ServqualExtraction.model_validate_json(resp.text)
                results.append({
                    "airport_name": row["airport_name"],
                    "title": row["title"],
                    **ext.model_dump(),
                })
                print(f"  [LLM] {row['airport_name']:28s} | T={ext.tangibles_score} R={ext.reliability_score} A={ext.assurance_score} | pain={ext.primary_pain_point[:45]}")
                break
            except Exception as e:
                if attempt == 2:
                    print(f"  [ERR] {row['airport_name']}: {e}")
                time.sleep(2 ** (attempt + 1))
        time.sleep(2.5)

    OUT_DIR.mkdir(parents=True, exist_ok=True)
    (OUT_DIR / "llm_hub_validation.json").write_text(
        json.dumps(results, ensure_ascii=False, indent=2), encoding="utf-8"
    )
    print(f"[DONE] Validated {len(results)} hub reviews with Gemini CoT + Pydantic.")


if __name__ == "__main__":
    main()
