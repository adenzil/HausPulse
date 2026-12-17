# Matching evaluation · 16 December 2026

`make evaluate` runs the rules baseline against local MongoDB with frozen A anchors F01, F05, F08 and F10. B has no open incidents. The evaluator stores ranks, expected and selected categories, mode and elapsed milliseconds in an ignored file at `.local/rules-evaluation.json`. Rules have no numeric scores. A selection in this report means the top suggestion, never an assignment.

| Rules sample | Correct | Incorrect | Abstained | Precision | Coverage | Positive recall |
|---|---:|---:|---:|---:|---:|---:|
| Development, 16 queries | 8 | 0 | 8 | 100% | 50% | 100% |
| Held out, 10 queries | 0 | 0 | 10 | N/A | 0% | 0% |

F02 and F03 surfaced the English F01 anchor using explicit rules. No held-out phrasing produced a suggestion. The small phrase list misses all four eligible held-out positives. Manual grouping remains essential.

## Vector tests

The Atlas Local test executes the real vector index, filter, score projection and scoped re-read. Its controlled vectors make the foreign and resolved documents closer than the permitted anchor. Only the permitted incident survived. A second browser run exercised manual comparison, confirmation, approval and correction. The Voyage HTTP transport returned synthetic vectors in these tests.

`make evaluate-atlas-local` exercised the development split, frozen thresholds, held-out split and anchor cleanup using fixture-derived vectors and the real Atlas Local index. The scripted vectors yielded eight correct preferred matches on development and four on held-out, with zero wrong preferred matches. The vectors encode fixture categories, so these results verify the runner. Live Voyage model quality remains unmeasured. Use [the evaluation protocol](MATCHING.md) when authorising a live run.
