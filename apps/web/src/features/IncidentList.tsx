import { Building2, ChevronRight, Clock3, Layers } from "lucide-react";
import type { Schema } from "../api";
import { formatBerlinDateTime, stats } from "./incidentSummary";
import { Symptom } from "./Original";

export function IncidentList({
  incidents,
  loaded,
  selectedId,
  onSelect,
}: {
  incidents: Schema["Incident"][];
  loaded: boolean;
  selectedId?: string;
  onSelect: (incidentId: string) => void;
}) {
  return (
    <section>
      <h2>
        <Layers /> Open incidents <em>{incidents.length}</em>
      </h2>
      {incidents.map((incident) => (
        <button
          key={incident.id}
          className="card"
          aria-pressed={selectedId === incident.id}
          onClick={() => onSelect(incident.id)}
        >
          <div className="row">
            <Symptom kind={incident.category} />
            <strong>{incident.title}</strong>
            <ChevronRight />
          </div>
          <div className="metrics">
            <Building2 size={16} />
            {stats(incident)}
          </div>
          <div className="row">
            <small>
              <Clock3 size={14} /> Since{" "}
              {incident.firstSeen && formatBerlinDateTime(incident.firstSeen)}
            </small>
            <span className="badge">
              {incident.draft?.approvedAt
                ? "Approved locally"
                : incident.draft
                  ? "Draft ready"
                  : "Open"}
            </span>
          </div>
        </button>
      ))}
      {loaded && !incidents.length && (
        <div className="empty">
          <Layers />
          No open incidents
          <small>Create an incident from a report in review.</small>
        </div>
      )}
    </section>
  );
}
