import React, { useState } from "react";
import { ChevronDown, ArrowDown, Network, Workflow } from "lucide-react";

type Node = [string, string, string];
type Chart = Node[][];
const workflow: Chart = [
  [
    [
      "Resident",
      "Invitation → report",
      "The invitation fixes the building. A resident chooses a unit and describes one problem in their own words.",
    ],
  ],
  [
    [
      "Saved",
      "Private receipt + review queue",
      "After saving, the app returns a reference to the resident. The manager sees the original even if matching fails.",
    ],
  ],
  [
    [
      "Manager review",
      "Same building and symptom?",
      "Compare the original with an open incident. A suggestion alone changes no counts. Dismiss it to choose manually.",
    ],
  ],
  [
    [
      "Same issue",
      "Link report",
      "A German message about missing hot water can join the English shower report.",
    ],
    [
      "Separate issue",
      "Open incident",
      "Create a separate lift incident. A shared address alone doesn’t connect two faults.",
    ],
  ],
  [
    [
      "Confirmed evidence",
      "Count distinct homes",
      "Two reports from one home count as one unit. Detach an incorrect link to return it to review and clear any draft and approval.",
    ],
  ],
  [
    [
      "Optional",
      "Draft → approve",
      "Review a German template based on the confirmed reports. Approval records the current revision locally. Nothing is sent.",
    ],
  ],
  [
    [
      "Manager",
      "Resolve incident",
      "Close the incident even without a draft. Resolved incidents are read-only and excluded from future suggestions.",
    ],
  ],
];
const technical: Chart = [
  [
    [
      "Resident · FastAPI",
      "POST /intake/context",
      "All routes start with /api/v1. The server validates the invitation and returns the building name and permitted unit codes.",
    ],
  ],
  [
    [
      "Intake",
      "POST /reports",
      "Send invite, unitCode and text with an Idempotency-Key UUID. The server rechecks the invitation and unit. Invalid requests create no report.",
    ],
  ],
  [
    [
      "MongoDB",
      "Persist original + pending status",
      "A failed write returns no receipt. Keep the text and retry key. Matching runs separately from the intake request.",
    ],
  ],
  [
    [
      "HTTP response",
      "201 · Receipt",
      "An identical retry returns 200 with the original receipt. Changing the payload under the same key returns 409.",
    ],
    [
      "Background task",
      "Process pending report",
      "The app checks the configured matching mode. External model calls run outside the write transaction.",
    ],
  ],
  [
    [
      "Matching worker",
      "Which path is available?",
      "Rules are the default. The optional hosted path requires explicit configuration. Suspected personal details skip the provider. Screening is imperfect, so use fictional reports only.",
    ],
  ],
  [
    [
      "Default / fallback",
      "Phrase rules",
      "Normalize a copy of the message. A single known symptom can surface open incidents in the same building. Conflicting symptoms go to manual review. There is no model score.",
    ],
    [
      "Optional AI",
      "Voyage → Atlas",
      "Voyage turns the incoming symptom into a query vector. Atlas compares it with vectors of confirmed incident messages. Expand the AI diagram below for details.",
    ],
  ],
  [
    [
      "Operator desk",
      "GET /reports + /incidents",
      "After POST /session, the desk polls every two seconds under /api/v1/buildings/{buildingId}. Reports remain visible while matching is pending. The mode and fallback reason explain the suggestions.",
    ],
  ],
  [
    [
      "Human decision",
      "POST /reports/{id}/route",
      "Create, attach, dismiss or detach. Writes require a valid session, origin and CSRF token. The server checks building, current status and versions. A stale revision returns 409 for review.",
    ],
  ],
  [
    [
      "Incident actions",
      "Draft → approve → resolve",
      "POST /incidents/{id}/draft, /approve or /resolve with expectedVersion. The server calculates counts and fills the German template. Resolution can skip drafting and approval.",
    ],
  ],
];
const ai: Chart = [
  [
    [
      "New report · query",
      "“Kein warmes Wasser”",
      "For eligible fictional reports, the adapter sends symptom text and model settings to Voyage without building or unit fields.",
    ],
    [
      "Open incident · document",
      "“My shower only runs cold.”",
      "The earliest linked report supplies the incident vector. The worker checks the source ID and version before saving it and replaces the source if detached.",
    ],
  ],
  [
    [
      "Voyage · voyage-4-lite",
      "Encode text as 1,024 numbers",
      "An embedding represents meaning numerically. Query and document vectors are produced separately and cached by model, purpose and text digest. This example illustrates the process without calling Voyage.",
    ],
  ],
  [
    [
      "Atlas Vector Search",
      "Compare by cosine similarity",
      "Filter by building, open status and model. Compare vector directions, recheck current records and discard incompatible symptoms or stale matches.",
    ],
  ],
  [
    [
      "Eligible results",
      "Up to 3 suggestions",
      "Scores rank candidates. They don’t express certainty. A preferred suggestion requires both a minimum score and a sufficient lead over the next result. The defaults leave that preference off.",
    ],
    [
      "No usable result",
      "Labelled rules fallback",
      "If the provider fails, the index is unavailable or compatible evidence is missing, use rules. Manual review remains available even when no rule matches.",
    ],
  ],
  [
    [
      "Manager",
      "Compare originals → decide",
      "The operator confirms or rejects a grouping. The model neither diagnoses the fault nor writes or sends a work order.",
    ],
  ],
];
function Diagram({ rows }: { rows: Chart }) {
  const [all, toggle] = useState(false);
  return (
    <div className="diagram">
      <button className="expand" onClick={() => toggle(!all)}>
        {all ? "Collapse all" : "Expand all"}
      </button>
      <div key={String(all)}>
        {rows.map((row, i) => {
          const previous = rows[i - 1];
          const split = row.length === 2;
          return (
            <React.Fragment key={i}>
              {i > 0 &&
                (split || previous.length === 2 ? (
                  <svg
                    className="fork"
                    viewBox="0 0 100 32"
                    preserveAspectRatio="none"
                    aria-hidden="true"
                  >
                    <path
                      vectorEffect="non-scaling-stroke"
                      d={
                        split
                          ? "M50 0V15H24V31M50 15H76V31"
                          : previous[0][0] === "HTTP response"
                            ? "M76 0V15H50V31"
                            : "M24 0V15H76V0M50 15V31"
                      }
                    />
                  </svg>
                ) : i > 0 ? (
                  <ArrowDown className="down" />
                ) : null)}
              <div className={split ? "nodes split" : "nodes"}>
                {row.map(([label, title, body]) => (
                  <details open={all} key={label}>
                    <summary>
                      <span>
                        <b>{label}</b>
                        {title}
                      </span>
                      <ChevronDown />
                    </summary>
                    <p>{body}</p>
                  </details>
                ))}
              </div>
            </React.Fragment>
          );
        })}
      </div>
    </div>
  );
}
export function Flows() {
  return (
    <>
      <div className="jump">
        <a href="#workflow">
          <Workflow />
          Workflow
        </a>
        <a href="#technical">
          <Network />
          API requests
        </a>
        <a href="#ai">AI matching ↓</a>
      </div>
      <section id="workflow">
        <small>01 · Workflow</small>
        <h2>One report, two paths</h2>
        <p>
          Select a step to see what happens. Follow either branch back to the
          confirmed incident.
        </p>
        <Diagram rows={workflow} />
      </section>
      <section id="technical">
        <small>02 · Technical flowchart</small>
        <h2>How requests move</h2>
        <p>
          The app saves a report before it looks for matches. The resident can
          leave with a receipt while the manager reviews the inbox.
        </p>
        <a className="inline" href="#ai">
          Jump to AI matching <ArrowDown />
        </a>
        <Diagram rows={technical} />
      </section>
      <section id="ai">
        <small>03 · Optional AI flowchart</small>
        <h2>Matching across languages</h2>
        <p>
          These two messages describe the same symptom. Here’s how the optional
          search compares them. Local tests used synthetic vectors. Live
          multilingual retrieval is still unverified.
        </p>
        <Diagram rows={ai} />
      </section>
    </>
  );
}
