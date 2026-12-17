import { useState } from "react";
import { ChevronRight, Link2, Plus } from "lucide-react";
import type { Schema } from "../api";
import { formatBerlinDateTime, labels } from "./incidentSummary";
import { Original } from "./Original";

type Category = Schema["Incident"]["category"];

const fallbackMessages: Record<string, string> = {
  configuration: "Hosted matching disabled or unconfigured",
  provider: "Embedding service unavailable",
  privacy: "Private details detected",
  excluded: "Manual review needed",
  anchor_pending: "Incident evidence is being indexed",
  no_anchor: "No matching evidence yet",
  no_indexed_match: "No suitable indexed result",
  index_unavailable: "Search index unavailable",
};

export function ReportReview({
  report,
  incidents,
  options,
  semantic,
  suggestion,
  manual,
  target,
  detail,
  disabled,
  onPick,
  onRoute,
}: {
  report: Schema["Report"];
  incidents: Schema["Incident"][];
  options: Schema["Candidate"][];
  semantic: boolean;
  suggestion?: string;
  manual: string;
  target?: string;
  detail?: Schema["Detail"];
  disabled: boolean;
  onPick: (incidentId: string) => void;
  onRoute: (
    report: Schema["Report"],
    command: Schema["Create"] | Schema["Link"] | Schema["Dismiss"],
    message: string,
  ) => void;
}) {
  const [creating, setCreating] = useState(false);
  const [category, setCategory] = useState<Category>(report.match.category);
  const [title, setTitle] = useState(labels[report.match.category]);

  const anchor = detail
    ? (detail.timeline.find((item) => item.id === detail.anchorReportId) ??
      detail.timeline[0])
    : undefined;

  return (
    <>
      <Original report={report} />
      {report.match.fallbackReason && (
        <p className="notice">
          Rules fallback ·{" "}
          {fallbackMessages[report.match.fallbackReason] ??
            "Semantic matching unavailable"}
        </p>
      )}
      {semantic && options.length > 0 && (
        <div className="alternatives">
          <b>Similar reports · Atlas</b>
          <small>
            {suggestion
              ? "Review the highlighted match."
              : "Compare the evidence before linking."}
          </small>
          {options.map((candidate) => (
            <button
              key={candidate.incidentId}
              className="secondary"
              aria-pressed={target === candidate.incidentId}
              onClick={() => onPick(candidate.incidentId)}
            >
              {incidents.find((i) => i.id === candidate.incidentId)?.title}
              <ChevronRight />
            </button>
          ))}
        </div>
      )}
      {target && (
        <div className="compare">
          <b>
            {semantic && options.some((c) => c.incidentId === target)
              ? "Semantic similarity · Atlas"
              : manual
                ? "Selected incident"
                : "Same symptom · Rules"}
          </b>
          {detail && (
            <>
              <h3>{detail.title}</h3>
              {anchor && <Original report={anchor} />}
              <button
                disabled={disabled}
                onClick={() =>
                  onRoute(
                    report,
                    {
                      action: "attach",
                      reportVersion: report.version,
                      incidentId: detail.id,
                      incidentVersion: detail.version,
                    },
                    "Report attached." +
                      (detail.draft ? " Previous draft cleared." : ""),
                  )
                }
              >
                <Link2 />
                Attach to this incident
              </button>
            </>
          )}
        </div>
      )}
      {incidents.length > 0 && (
        <label>
          {suggestion ? "Choose another" : "Choose an incident"}
          <select value={manual} onChange={(e) => onPick(e.target.value)}>
            <option value="">
              {suggestion ? "Suggested incident" : "Select manually"}
            </option>
            {incidents.map((incident) => (
              <option key={incident.id} value={incident.id}>
                {incident.title} ·{" "}
                {incident.firstSeen && formatBerlinDateTime(incident.firstSeen)}
              </option>
            ))}
          </select>
        </label>
      )}
      {creating ? (
        <form
          onSubmit={(e) => {
            e.preventDefault();
            onRoute(
              report,
              {
                action: "create",
                reportVersion: report.version,
                category,
                title,
              },
              "Incident created.",
            );
          }}
        >
          <label>
            Symptom
            <select
              value={category}
              onChange={(e) => {
                const next = e.target.value as Category;
                setCategory(next);
                setTitle(labels[next]);
              }}
            >
              {Object.entries(labels).map(([key, label]) => (
                <option key={key} value={key}>
                  {label}
                </option>
              ))}
            </select>
          </label>
          <label>
            Incident title
            <input
              value={title}
              onChange={(e) => setTitle(e.target.value)}
              required
              minLength={3}
              maxLength={80}
            />
          </label>
          <button disabled={disabled || title.trim().length < 3}>
            Create incident
          </button>
        </form>
      ) : (
        <button
          className={target ? "secondary" : ""}
          onClick={() => {
            setCategory(report.match.category);
            setTitle(labels[report.match.category]);
            setCreating(true);
          }}
        >
          <Plus />
          Create separate incident
        </button>
      )}
      {options.length > 0 && (
        <button
          className="plain"
          disabled={disabled}
          onClick={() =>
            onRoute(
              report,
              { action: "dismiss", reportVersion: report.version },
              "Suggestion dismissed. Report remains in review.",
            )
          }
        >
          Dismiss suggestion
        </button>
      )}
    </>
  );
}
