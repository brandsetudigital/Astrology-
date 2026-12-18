# Personalized Kundli, life analysis and approved books

The existing case workflow remains the entry point. A telecaller records birth details and reported questions and assigns the case. The assigned astrologer generates, reviews and approves the analysis. Existing staff provisioning accepts `telecaller` and `astrologer`. Customers have no login in this workflow.

## API workflow

All paths start with `/api/v1`. Use the existing authenticated staff Bearer token.

| Step | Operation | Notes |
| --- | --- | --- |
| Generate case calculations | `POST /cases/{case_id}/generate-kundli` or `/generate-all-astrology` | Existing routes. The all-module route also accepts the optional method inputs documented below. |
| Validate an immutable calculation | `POST /cases/{case_id}/kundli/validate` | Defaults to the latest calculation. Pass `?calculation_run_id=...` to check a specific version in this case. The response has `valid`, `partial` or `invalid`, with errors and warnings. |
| Generate a draft | `POST /cases/{case_id}/life-analysis/generate` | Accepts existing fields plus `reference_datetime` (offset required), `dasha_year_days` (`365.2425` or `365.25`) and optional `method_inputs`. Persists a fresh linked calculation. |
| Read analysis and references | `GET /cases/{case_id}/life-analysis` and `GET /cases/{case_id}/analysis/references` | Structured sections extend the existing response. References include the recorded run, engine/settings, matched rule IDs and available source metadata. |
| Review | `POST /cases/{case_id}/life-analysis/review` | `confirmed_past_events` accepts an optional list of `{occurred_on, description}` entries recorded by the astrologer. Review preserves calculated data. |
| Approve | `POST /cases/{case_id}/life-analysis/approve` | Approval checks the linked calculation and birth profile. `approve_draft_remedies` only applies to eligible drafts linked to this analysis. |
| Publish a book | `POST /cases/{case_id}/books/generate` | Supply `start_date`, `duration_months` (`3`, `6`, `12`), optional `analysis_id` and optional `language` (`hi`, `hinglish`, `en`). The selected analysis must already be approved. |
| Download | `GET /books/{book_id}/download` | Uses the same case authorization and private PDF storage as other consultation reports. |

Example case generation request:

```json
{
  "language": "hinglish",
  "reference_datetime": "2026-12-15T12:00:00+05:30",
  "dasha_year_days": 365.25,
  "method_inputs": { "business_name": "Example Studio" }
}
```

The optional method input object accepts `kundli_milan` (`bride`, `groom` inputs), `muhurat` (event, date window and coordinates), `vastu` (direction and room placements), `omen_description`, `dream_description`, and `business_name`. These are also described by the existing schemas in OpenAPI. Birth time `unconfirmed` is normalized to `estimated`. The default reference timestamp is the request time, and the default Dasha year remains `365.2425` for compatibility.

Example book request:

```json
{ "start_date": "2026-12-15", "duration_months": 6, "language": "hi" }
```

The book uses the approved snapshot. Its edition interval uses the selected start date and a calendar-month boundary. A different edition does not silently recalculate or re-approve the analysis. New records reuse the existing `LifeAnalysisRun`, `CalculationRun`, `CustomerReport`, `ReportVersion` and JSON columns. No schema migration is needed for these changes.

## Calculation and interpretation boundaries

- The Astronomy Engine planetary pipeline passes J2000 equatorial vectors directly to `Ecliptic`, which returns true ecliptic-of-date coordinates. Older local-engine calculations lack this correction and require regeneration before new approval. Existing approved files remain accessible through their existing report routes. See the [Astronomy Engine Python API](https://github.com/cosinekitty/astronomy/blob/master/source/python/README.md).
- Swiss Ephemeris is optional. When installed, the report records the ephemeris returned for each body, including Moshier fallback. External APIs are supplementary inputs and the local engine produces the canonical chart. See the [Swiss Ephemeris programming reference](https://www.astro.com/swisseph/swephprg.htm).
- Unknown birth time limits time-sensitive report sections. Estimated time and proximity to a pada boundary produce explicit warnings. Traditional time windows and confirmed events remain independent in the result.
- See `knowledge_references` for approved matched rules. The book can only give an edition, verse or page when the stored source supplies one. Built-in Yoga/Dosha logic and approximate Shadbala scoring still need domain verification. An internally consistent calculation is not evidence of predictive accuracy.
- Customer-ready book remedies require both a matching eligibility rule and approval of the linked case remedy. A lack of eligible, approved remedies yields an empty section rather than an improvised remedy. Palm and face analysis remain separate consent-aware endpoints. Nadi is unavailable without licensed manuscripts and a specialist.
- Live AstrologyAPI, OpenAI, PostgreSQL, and every external knowledge source require separate verification in their target environments. The deterministic path runs locally. Existing legacy front-end screens were not changed, so the new book and reference routes are currently available through the backend API and OpenAPI docs.
