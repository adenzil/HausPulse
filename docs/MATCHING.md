# Matching and evaluation

## Contract

Input is one trimmed message and a server-resolved building. Return a category, zero to three suggestions, retrieval mode and a short reason code. Categories are hot_water, heating, lift, leak and other. The fixture label review means abstain and leave assignment to a person. Map unknowns to other. Never infer severity, root cause or the number of people affected.

## Keyless path

Normalise Unicode, case and whitespace on a separate copy. Preserve the original. Begin with phrase lists derived from F01–F20. Examples include “shower only runs cold”, “kein warmes Wasser”, “sadece soğuk su”, “Aufzug fährt nicht”, “radiators are cold” and “tropft von der Decke”. Use Unicode-aware matching. Avoid broad tokens like water.

Skip matching for explicit recovery messages, conflicting symptoms or instructions unrelated to maintenance. If exactly one symptom matches, list up to three same-category open incidents in the building ordered by latest edit. Label same_symptom with null score. No candidate means offer creation. Never read fixture IDs at runtime.

Audience submissions use rules even after changing modes. The stored source marker also blocks using an audience report as an embedding anchor.

## Atlas path

1. Apply the same exclusions. Remove likely phone and email strings before sending fictional text to Voyage. Skip provider calls for suspected personal data. Send only symptom text. Never send unit, building or operator data.
2. Use voyage-4-lite at 1024 dimensions. Embed reports as queries for retrieval. Embed the first confirmed report as a document for the incident anchor. Cache per purpose, model and text digest. Use the oldest remaining report after anchor removal. Write an anchor only if its ID and incident version still match.
3. Run the [scoped vector query](MONGODB.md). Drop incompatible known categories and stale IDs. A candidate may explain an unknown synonym. Use reason semantic_similarity. Show the matched title and evidence to the operator.
4. Tune minimum score and top-two margin on development cases. Start with no automatic top recommendation until calibrated. Below threshold or near ties, withhold a preferred match and offer manual search. Scores are ranking signals, never percentages of certainty. Always require confirmation.
5. On provider failure, missing index or absent anchors use labelled rule results. Allow two seconds per provider request and at most one retry for transient failures. Keep a manual selector available. Revalidate incident status at attach time.

## Evaluation protocol

Seed open incidents in A from F01, F05, F08 and F10 only. Freeze membership. Query every other development row independently. Expect no match in B or for review rows. Record candidate ranks, top score, runner-up, mode, accepted suggestion and elapsed time. Select thresholds maximising correct coverage with no wrong preferred matches on development. If none work, leave preferred ranking disabled.

Freeze settings and repeat once on F21–F30. Publish raw counts of correct, incorrect and abstained results for rules and Atlas separately. Precision is correct divided by all preferred matches. Coverage is preferred matches divided by queries. Positive recall is correct preferred matches divided by eligible positive cases. Report undefined ratios as N/A. Zero suggestions cannot pass a useful retrieval demo. Require at least one correct cross-language result. Expand with unseen paraphrases before drawing conclusions.

Use `make evaluate` for the rules baseline and `make evaluate-atlas-local` for a dry run with fixture-derived embeddings. After explicit authorization, use `make evaluate-atlas` with the dedicated database in [Setup](SETUP.md#hosted-matching-opt-in). The runner selects thresholds from development scores before querying held-out cases. Atlas fallbacks count as abstentions in the Atlas metrics. The ignored result file records the embedding source, candidate ranks, scores, fallback reasons, thresholds and eligible held-out cross-language matches. The command exits unsuccessfully if the held-out run has an incorrect preferred result or lacks a correct cross-language result.

Reference — [Voyage text embeddings](https://docs.voyageai.com/docs/embeddings).

## Implemented safeguards

The [Voyage REST adapter](../apps/api/app/matching/voyage.py) sends just the symptom text and model parameters. It skips likely contact details and other detected identifiers entirely. Screening is heuristic and cannot guarantee anonymity. Never enable it for real resident data. The cache holds up to 256 entries keyed by model, purpose and text digest. Invalid responses and transient failures after one retry fall back to rules.

The worker embeds at most one missing anchor remotely per pass while skipping local exclusions (`privacy`, `excluded`) without starving other anchors. Transient provider failures expire after 60 seconds and retry automatically. One unindexed or excluded incident does not block vector search against other indexed anchors in the same building. When a new incident is created or an anchor is newly embedded, unassigned reports waiting on `no_anchor`, `anchor_pending`, or `no_indexed_match` are requeued so unseen paraphrases can be matched. An empty search gets one delayed database retry using the same vector. Set both VECTOR_MIN_SCORE and VECTOR_MIN_MARGIN to calibrated values in (0, 1] to highlight a preferred candidate. With blank settings, the operator chooses which semantic evidence to inspect. See [evaluation](EVALUATION.md).
