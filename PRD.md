# HausPulse | Product requirements

Draft 0.1 · 16 December 2026 · Berlin buildathon · Owner role — founding engineer

## 1. Decision to test

Can a property manager confidently combine reports about the same fault across languages, while keeping unrelated faults separate? The first test is a supervised demonstration involving two fictional buildings and five incoming reports. A manager should be able to explain each grouping using the original messages.

### Example

At 08:04 a resident writes “My shower only runs cold.” At 08:06 another writes “Seit heute Morgen habe ich kein warmes Wasser.” A third reports a stuck lift. The manager needs to know how many homes reported loss of hot water, whether the lift is a separate job and what to tell a contractor. The cause of the water problem is unknown.

We hypothesise that reading and reconciling duplicate messages consumes staff time. Validate this with managers before promising savings. A report count alone cannot establish a building-wide failure.

## 2. Users and jobs

| Person | Job | Success from their perspective |
|---|---|---|
| Resident, using a phone | Describe a problem without finding the right German technical term | A receipt appears in a few seconds and private neighbours’ messages stay hidden |
| Hausverwaltung coordinator | Triage an inbox and avoid double dispatch | See originals, compare scope, accept or reject a suggestion and undo mistakes |
| Contractor | Understand what was observed and where | A concise German brief separates observed symptoms from unknown causes |
| Open-source contributor | Reproduce and inspect the decision | A local run works without keys and uses the same approval flow |

The contractor receives no message in this release. The coordinator previews the work order.

## 3. Product boundaries

**P0 — local vertical slice.** One demo operator, two buildings, mobile intake, durable MongoDB writes, rules covering English, German and Turkish examples, review queue, manual grouping, correction, distinct-unit counts, German draft, approval and resolution. A two-second refresh is enough.

**P1 — preferred stage version.** Atlas Vector Search and multilingual embeddings, top candidates with evidence, live submissions through a time-limited invitation, a projector view and English, German and Turkish acknowledgement previews. Prioritise working vector retrieval before audience access. Label the active mode.

**Later.** Change Streams with server-sent events, optional translation, tenant accounts, staff roles, contractor integration, attachments, recurring faults, verified messaging and additional languages. Real residents require separate readiness review.

**Excluded.** Automatic dispatch, diagnosis, emergency monitoring, rent or payment decisions, legal advice, maps and a contractor marketplace. No blanket promise that a language is supported based on a single example.

## 4. Core journey

1. The operator seeds building A, Lindenhof, and building B, Hofgarten. Each has different invitation codes. A code fixes the building server-side.
2. The resident chooses a fictional unit and writes a message. The intake page explains that this is a simulation. The resident receives an opaque reference.
3. The coordinator sees a new report even if the matching service fails. A suggested incident carries supporting text and its building. Until reviewed, the report contributes to the queue only.
4. The coordinator opens a new incident or attaches the report to an existing one. The card displays confirmed reports, distinct units and earliest report time.
5. The coordinator checks the German draft, approves a specific revision and optionally previews acknowledgements. Approval changes the local record only.
6. If a link is wrong, the coordinator returns the report to review. A changed evidence set invalidates any previous approval. Resolution removes the incident from future suggestions.

## 5. Functional requirements and acceptance

| ID | Priority | Behaviour | Acceptance example |
|---|---|---|---|
| HP01 | P0 | Scope intake to a valid invitation and unit | An expired code or unknown unit produces no report |
| HP02 | P0 | Trim and validate 5–1000 characters, preserve Unicode, handle retries | A lost response followed by the same request returns one receipt and one stored report |
| HP03 | P0 | Persist before enrichment | An unavailable provider leaves a visible reviewable row |
| HP04 | P0 | Separate suggestions from confirmed evidence | A candidate never changes confirmed counts until the operator acts |
| HP05 | P0 | Create or attach, including manual selection | An ambiguous report can be reviewed and routed manually within its building |
| HP06 | P0 | Count distinct units and show the supporting chronology | Four accepted reports from three units read “4 reports · 3 units” |
| HP07 | P0 | Reverse a mistaken link | Detach removes it from counts, requeues it and invalidates the draft |
| HP08 | P0 | Generate a deterministic German preview | It includes building, symptom, distinct units, first observation and a request to investigate |
| HP09 | P0 | Approve only a current draft and allow resolution | A stale approval returns a conflict. Resolved incidents receive no new links |
| HP10 | P0 | Protect private reads and writes | An intake user cannot view the queue, incidents or another receipt |
| HP11 | P1 | Retrieve candidates by meaning | A German report can surface an English incident in the same building. A closer result in B is excluded |
| HP12 | P1 | Support a supervised audience run | QR opens intake only. The projector displays approved summaries without raw audience text |
| HP13 | P1 | Preview resident replies | Operator chooses DE, EN or TR. Copy promises no visit date and sends nothing |

## 6. State and edge cases

- A report is either unassigned or linked to one incident. Suggestions are disposable hints. Dismissing a hint leaves manual options available.
- Incidents begin open. A draft can be generated once at least one report is linked. Approval records a timestamp and evidence revision. An open incident can be resolved with or without a draft. Resolved records are read-only.
- Detaching the last report archives the empty incident. A newly reported recurrence starts fresh. A duplicate retry must never reopen anything.
- Two reports in one apartment may concern different systems. Never deduplicate by unit alone. Multiple symptoms in one message go to human review. Ask for separate reports in the form.
- A manager who sees “no heating” and “no hot water” may investigate a shared cause later. Preserve them as separate symptom types in the demo.
- If a provider fails, keep manual routing usable. If MongoDB fails, preserve form contents in memory and show a retry action. Never claim successful intake without persistence.

## 7. Measures and decision criteria

These are targets for testing, with no results claimed.

| Measure | Target | Method |
|---|---|---|
| Core story | 5 reports → 2 incidents, hot water affecting 4 units | Replay F01–F05 and accept correct links |
| Scope isolation | Zero foreign or resolved candidates | Run automated negative cases for every matching mode |
| Reproducibility | First submission within 15 minutes after prerequisites | Fresh clone, local setup, no hosted keys |
| Intake latency | p95 under 1 second locally | 50 warm requests, exclude asynchronous enrichment |
| Queue freshness | Visible within 4 seconds on a healthy local connection | Measure submit to first visible row across 20 runs |
| Review quality | No incorrect top suggestion on the tiny held-out set, report coverage too | Follow the fixture protocol. Abstentions are visible |
| Human usability | A new operator finishes without coaching in 2 minutes | Observe three test runs and record where they pause |

## 8. Pilot questions

Interview three Berlin property managers. Ask for the last duplicate ticket story, how they identify a shared fault, preferred dispatch wording, current ticketing tools and what they would need to trust a suggested grouping. Use invented examples until data handling is agreed.

Compare time to prepare a brief from the same five messages with and without HausPulse, alternating the order. Record incorrect groupings alongside time. Prioritise better review controls if users cannot explain or reverse a decision. Consider external integrations only after the workflow is useful on its own.

## 9. Release gate

For the local demo, pass HP01–HP10 and the core story with networking disabled after dependencies are installed. For a live AI claim, show a real retrieved candidate and record the model and retrieval mode. For an audience QR, separately pass the access and privacy checks. See [testing](docs/TESTING.md).
