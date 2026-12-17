# MongoDB storage and retrieval

Use database hauspulse_demo. Store string IDs, BSON UTC dates, integer versions starting at 1 and explicit nulls for unassigned links. All mutable records carry buildingId except buildings, where _id is the building ID. Example dates below use ISO strings for readability.

## Collections

| Collection | Fields and invariants |
|---|---|
| buildings | _id A or B, name, unitCodes array of strings 01 through 40, inviteHash, inviteExpiresAt, acceptingReports. Generate a different random invitation for each building |
| reports | _id, buildingId, unitCode, text, createdAt, requestKey, payloadHash, version, incidentId nullable, match object, optional embedding and model |
| incidents | _id, buildingId, category, title, status open/resolved/archived, version, createdAt, updatedAt, anchorReportId, optional embedding and model, draft nullable, resolvedAt nullable |
| operatorSessions | _id hashed token, buildingIds, expiresAt. Reject expired sessions on every read |

~~~json
{
  "_id": "r02",
  "buildingId": "A",
  "unitCode": "24",
  "text": "Seit heute Morgen habe ich kein warmes Wasser.",
  "createdAt": "2026-12-17T09:06:00Z",
  "requestKey": "17d8717a-47c4-48b3-aad2-bccd6a70e502",
  "payloadHash": "illustrative-digest",
  "version": 1,
  "incidentId": null,
  "match": {
    "state": "ready",
    "mode": "rules",
    "category": "hot_water",
    "candidates": [{"incidentId": "i01", "reason": "same_symptom", "score": null}]
  }
}
~~~

match.state is pending, ready, dismissed or skipped. mode is rules, atlas or null while pending. A linked report has no active hints. An incident draft holds text, basedOnVersion, createdAt and approvedAt nullable. Record the version produced by draft generation in basedOnVersion. Approval checks it against the current incident version, stamps approvedAt and increments version. Evidence edits clear the whole draft.

## Standard indexes

~~~javascript
db.buildings.createIndex({inviteHash:1}, {unique:true})
db.buildings.createIndex({"audienceInvite.hash":1}, {sparse:true})
db.reports.createIndex({buildingId:1,requestKey:1}, {unique:true})
db.reports.createIndex({buildingId:1,incidentId:1,createdAt:1})
db.reports.createIndex({"match.state":1,incidentId:1,createdAt:1})
db.incidents.createIndex({buildingId:1,status:1,updatedAt:-1})
db.operatorSessions.createIndex({expiresAt:1}, {expireAfterSeconds:0})
~~~

Hash canonical trimmed unit and text with a null-byte delimiter for retry comparison. On a duplicate key, look up the scoped record and compare the payload hash. Never expire linked reports independently. Reset the complete isolated demo dataset after rehearsal.

An enabled building may also hold `audienceInvite`, with a token hash and one-hour expiry. The rehearsal invitation remains separate. Audience submissions update the building's `audienceReportSequence` and insert the report in one transaction. The building update rechecks the active hash, expiry and unit, so a concurrent revocation and write are ordered. Audience receipts are retryable only under the issuing invitation. Audience reports keep a `source` marker so matching stays local even if the configuration later changes.

## Compute evidence

For an authorised building and a validated incident ID use this pipeline on reports. Return zero counts when the group is absent. Fetch the ordered report timeline separately. For list views group by incidentId in one pass across the page of incident IDs.

~~~javascript
[
  {$match:{buildingId:"A",incidentId:"i01"}},
  {$group:{_id:"$incidentId", units:{$addToSet:"$unitCode"},
    reports:{$sum:1}, firstSeen:{$min:"$createdAt"}}},
  {$project:{reports:1,firstSeen:1,unitCount:{$size:"$units"}}}
]
~~~

The projector reads approved open and resolved incidents and aggregates their confirmed report counts in the same transaction. The response exposes only fixed categories, statuses and counts. Membership changes clear the approval and remove the summary from the next projector refresh. No separate presentation collection is needed.

## Atlas setup

Create a Vector Search index named incident_v1 on incidents. Use manually supplied embeddings. Store 1024 finite floats per indexed incident. Omit the field for unembedded incidents. Keep the provider and index dimension consistent.

~~~json
{
  "fields": [
    {"type":"vector","path":"embedding","numDimensions":1024,"similarity":"cosine"},
    {"type":"filter","path":"buildingId"},
    {"type":"filter","path":"status"},
    {"type":"filter","path":"model"}
  ]
}
~~~

First stage of the aggregation, with typed server-side variables, followed by a minimal projection:

~~~javascript
[
  {$vectorSearch:{
    index:"incident_v1", path:"embedding", queryVector:vector,
    filter:{buildingId:scope,status:"open",model:"voyage-4-lite"},
    numCandidates:60,limit:3
  }},
  {$project:{title:1,category:1,score:{$meta:"vectorSearchScore"}}}
]
~~~

Re-read matched IDs under the same building and open state before presentation and at confirmation. Search indexing can lag writes. If a freshly created incident is missing, show the manual selector and rule candidates. Test index readiness with a known anchor before the demo. Do not mix scores across providers.

References — [MongoDB Vector Search](https://www.mongodb.com/docs/vector-search/), [index definition](https://www.mongodb.com/docs/vector-search/indexes/vector-search-type/), [unique indexes](https://www.mongodb.com/docs/manual/core/index-unique/).

The checked-in [index definition](../infra/incident_v1.json) is used by the local smoke run. The implemented pipeline projects the current anchor ID and score and then re-reads category and anchor under the same building, model and open-state constraints. The UI obtains the title and evidence from authorised incident reads. Stored semantic hints retain the matched anchor ID for invalidation on later reads. Query embeddings remain in a bounded in-process cache. Only confirmed incident anchors receive stored vectors.
