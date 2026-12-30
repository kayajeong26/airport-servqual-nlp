# Global Airport Review SERVQUAL BI Dashboard (Hybrid NLP + DuckDB + LLM)

Recovers **99.8%-missing** service quality dimensions (staff assurance, empathy, signage, seating) from **17,721 unstructured Skytrax airport reviews across 741 global airports** (`221` hubs with 20+ reviews) using the **SERVQUAL 5-Dimension Framework** (Parasuraman et al., 1988).

- **Live BI Dashboard:** [airport_servqual.html](https://kayajeong26.github.io/demos/airport_servqual.html)

## Architecture

1. **Hybrid Local NLP (`src/servqual_pipeline.py`)**: Negation-aware sentence-level SERVQUAL lexicon scoring across all `17,721` reviews (`0` API cost). Validated against existing numeric ratings (`Reliability vs Queuing r = 0.4645`, `Tangibles vs Cleanliness r = 0.4640`).
2. **DuckDB Advanced SQL**: `CTEs` + `Window Functions` (`RANK()`, `AVG() OVER ()`) computing 5-dimension profiles and global expectation gaps for all `221` qualified hubs.
3. **Recommendation Driver Model**: Standardized Logistic Regression on `recommended=1` reveals **Tangibles (`+0.3615`)** and **Assurance (`+0.2686`, recovered from 99.8%-missing staff ratings)** as the top drivers.
4. **LLM CoT + Pydantic Validation (`src/llm_servqual_validator.py`)**: Stratified Gemini CoT + Pydantic schema-constrained extraction on global hubs (`SIN`, `LHR`, `LAX`, `DXB`, `CDG`) for qualitative pain points.
5. **Interactive BI Dashboard (`src/build_dashboard.py`)**: 5-axis SERVQUAL radar comparison + searchable 221-hub leaderboard.

## Quickstart & Tests

```bash
python -c "import sys; sys.path.insert(0, 'tests'); import test_servqual as t; t.test_negation_flips_sentiment(); t.test_servqual_dimension_extraction()"
python src/servqual_pipeline.py
python src/build_dashboard.py
```

*Dataset source: `quankiquanki/skytrax-reviews-dataset` (`data/airport.csv`).*
