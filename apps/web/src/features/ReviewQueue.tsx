import { Inbox } from "lucide-react";
import type { Schema } from "../api";
import { Original } from "./Original";

export function ReviewQueue({
  queue,
  incidents,
  loaded,
  selectedId,
  onSelect,
}: {
  queue: Schema["Report"][];
  incidents: Schema["Incident"][];
  loaded: boolean;
  selectedId?: string;
  onSelect: (reportId: string) => void;
}) {
  return (
    <section>
      <h2>
        <Inbox /> Review queue <em>{queue.length}</em>
      </h2>
      {queue.map((report) => (
        <button
          key={report.id}
          className="card"
          aria-pressed={selectedId === report.id}
          onClick={() => onSelect(report.id)}
        >
          <Original report={report} />
          <span className="review">
            {report.match.state === "pending"
              ? "Checking…"
              : report.match.candidates.some((c) =>
                    incidents.some((i) => i.id === c.incidentId),
                  )
                ? report.match.mode === "atlas"
                  ? "Compare · Atlas"
                  : "Match suggested"
                : "Needs review"}
          </span>
          {report.match.fallbackReason && (
            <small className="fallback">Rules fallback</small>
          )}
        </button>
      ))}
      {loaded && !queue.length && (
        <div className="empty">
          <Inbox />
          Queue clear<small>New resident reports will appear here.</small>
        </div>
      )}
    </section>
  );
}
