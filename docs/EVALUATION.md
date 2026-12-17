# Matching evaluation · 16 December 2026

`make evaluate` runs the rules baseline against local MongoDB with frozen A anchors F01, F05, F08 and F10. B has no open incidents. The evaluator stores ranks, expected and selected categories, mode and elapsed milliseconds in an ignored file at `.local/rules-evaluation.json`. Rules have no numeric scores. A selection in this report means the top suggestion, never an assignment.

| Rules sample | Correct | Incorrect | Abstained | Precision | Coverage | Positive recall |
|---|---:|---:|---:|---:|---:|---:|
| Development, 16 queries | 8 | 0 | 8 | 100% | 50% | 100% |
| Held out, 10 queries | 0 | 0 | 10 | N/A | 0% | 0% |

F02 and F03 surfaced the English F01 anchor using explicit rules. No held-out phrasing produced a suggestion. The small phrase list misses all four eligible held-out positives. Manual grouping remains essential.

## Vector tests

The Atlas Local test executes the real vector index, filter, score projection and scoped re-read. Its controlled vectors make the foreign and resolved documents closer than the permitted anchor. Only the permitted incident survived. A second browser run exercised manual comparison, confirmation, approval and correction. The Voyage HTTP transport returned synthetic vectors in these tests.

No hosted Atlas or Voyage requests were made. There is no model quality result, calibrated threshold or claim of real multilingual vector retrieval. A future authorised evaluation must freeze thresholds after development and report held-out results separately for actual Atlas responses and rules fallback. Follow [the evaluation protocol](MATCHING.md).
