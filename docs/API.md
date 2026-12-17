# HTTP contract v1

Base path /api/v1. JSON uses camelCase, RFC 3339 UTC timestamps and opaque string IDs. Reject unknown input fields. Generate OpenAPI from FastAPI. Use Cache-Control no-store for private and intake responses. The examples below are proposed contracts.

## Public and session routes

| Method and path | Request | Result |
|---|---|---|
| GET /health | None | 200 with ready boolean, 503 if storage unavailable |
| POST /intake/context | invite | 200 building display name, allowed unit codes and mode details. Audience mode includes preset choices by language |
| POST /reports | invite, unitCode, text and Idempotency-Key UUID header | 201 receipt, identical retry 200 |
| POST /session | operator secret as password field | 200 buildingIds, buildings (`id`, `name`), and csrfToken, set opaque HttpOnly SameSite=Strict cookie |
| GET /session | Cookie | 200 buildingIds, buildings, and csrfToken for reload |
| DELETE /session | Cookie and CSRF header | 204, invalidate token |

~~~http
POST /api/v1/reports HTTP/1.1
Content-Type: application/json
Idempotency-Key: 17d8717a-47c4-48b3-aad2-bccd6a70e502

{"invite":"example-only","unitCode":"24","text":"Seit heute Morgen habe ich kein warmes Wasser."}
~~~

~~~json
{"receipt":"r02","receivedAt":"2026-12-17T09:06:00Z"}
~~~

The receipt grants no read access. Validate invite expiry and unit membership server-side. Reusing the key with a different payload yields 409. Regenerate it only for an intentional new submission or edited payload.

## Operator routes

Prefix every route below with /api/v1/buildings/{buildingId}. Require an authorised session, same-origin requests and X-CSRF-Token on writes. Scope every lookup. Return 404 for inaccessible IDs. Lists return items and nextCursor, default 25, maximum 100. Use a stable time and ID cursor.

| Method and path | Input | Success |
|---|---|---|
| GET /reports | unassigned=true, cursor | 200 latest first with match and version |
| GET /incidents | status=open, cursor | 200 sorted by updatedAt descending, with counts |
| GET /incidents/{id} | None | 200 incident, draft, counts and chronological reports |
| GET /projector | None | 200 with matching configuration and up to 25 approved summaries |
| GET /audience | None | 200 active expiry or null, operator origin only |
| POST /audience | None | 200 fresh one-hour invitation with expiry, HTTPS intake URL and QR image |
| DELETE /audience | None | 204 immediately revoke the current audience invitation |
| POST /reports/{id}/route | One of the commands below | 201 for create, otherwise 200 with reportId, incidentId nullable and reportVersion |
| POST /incidents/{id}/draft | expectedVersion | 200 updated incident including draft |
| POST /incidents/{id}/approve | expectedVersion | 200 updated incident with approvedAt in draft |
| POST /incidents/{id}/resolve | expectedVersion | 200 updated resolved incident |

### Routing commands

~~~json
[
  {"action":"create","reportVersion":1,"category":"hot_water","title":"No hot water"},
  {"action":"attach","reportVersion":1,"incidentId":"i01","incidentVersion":2},
  {"action":"dismiss","reportVersion":1},
  {"action":"detach","reportVersion":2,"incidentId":"i01","incidentVersion":3}
]
~~~

Send one object per request. Create requires a 3–80 character title and one allowed category. Create, attach and dismiss require an unassigned report. Dismiss clears all hints for that report. Detach must match the current link. Each successful command increments report version. Membership changes increment existing incident versions. Resolved and archived incidents reject all edits.

### Example incident summary

~~~json
{"id":"i01","version":2,"buildingId":"A","title":"No hot water","category":"hot_water","status":"open","reports":2,"unitCount":2,"firstSeen":"2026-12-17T09:04:00Z","updatedAt":"2026-12-17T09:06:20Z","draft":null}
~~~

In detail responses add timeline as an array of report DTOs. Report DTO fields are id, unitCode, text, createdAt, version, incidentId and match as in the storage example. Never serialize vectors, raw tokens, hashes or full database records. Draft rendering reads authoritative reports in a consistent transaction. A second approval or absent draft is a conflict.

The projector uses operator session and building scope checks. It returns `buildingName`, `matching` and `items`. Each item contains only `category`, `status`, `reports` and `unitCount` for an approved open or resolved incident. Items are newest updated first. The browser maps categories to fixed labels. Intake invitations grant no access to this endpoint.

## Error contract

~~~json
{"error":{"code":"stale_version","message":"This incident changed. Refresh and review.","requestId":"req_17"}}
~~~

| Status | Example codes | Client recovery |
|---|---|---|
| 401 / 403 | session_required, invalid_invite, csrf_failed | Sign in again or request a new invitation |
| 404 | not_found | Refresh current scope |
| 409 | stale_version, key_reused, invalid_transition | Refresh before acting. Never silently reroute |
| 422 | invalid_unit, invalid_text | Inline correction, no reflection of raw input |
| 429 | rate_limited | Honour Retry-After |
| 503 | storage_unavailable | Keep typed text and retry key |

## Local implementation notes

List responses also include a scoped integer `total`. The client follows cursors to retrieve all pages. The three revision endpoints share one typed action path in OpenAPI. Send the configured `Origin` for all POST and DELETE requests. Same-origin GET requests can omit this header. Every response includes `X-Request-Id` matching structured API logs. Static content-hashed bundles under `/assets/` use immutable caching; all API and HTML responses use `Cache-Control: no-store`.

When enabled, the public HTTPS origin serves only the intake page, its assets, and the two intake POST endpoints. It accepts a separate audience invitation and server-defined preset text. The operator origin accepts rehearsal invitations. Audience requests over the limit receive 429 and a `Retry-After` header. The signed-in desk can issue or revoke audience invitations on the operator origin using the standard CSRF and building scope checks.

## Matching fields

Session responses include `matching` for configuration display. Intake context adds `hosted` for the processing notice. Incident detail adds `anchorReportId` to identify the original text to compare. For ready reports, `match.mode` identifies the result source. The optional `fallbackReason` explains a rules fallback without exposing provider responses. A semantic candidate has reason `semantic_similarity`, a numeric ranking score and a boolean `preferred` flag. The default is false. The human routing contract is unchanged. Read responses omit vectors, keys and internal candidate anchor IDs.
