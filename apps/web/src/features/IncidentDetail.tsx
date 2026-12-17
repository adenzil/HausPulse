import { Check, FileText, Undo2 } from "lucide-react";
import type { Schema } from "../api";
import { Acknowledgement } from "./Acknowledgement";
import { stats } from "./incidentSummary";
import { Original } from "./Original";

export function IncidentDetail({
  detail,
  disabled,
  onEdit,
  onDetach,
}: {
  detail: Schema["Detail"];
  disabled: boolean;
  onEdit: (
    incident: Schema["Incident"],
    action: "draft" | "approve" | "resolve",
  ) => void;
  onDetach: (report: Schema["Report"], incident: Schema["Detail"]) => void;
}) {
  return (
    <>
      <h3>{detail.title}</h3>
      <b>{stats(detail)}</b>
      <div className="work">
        <h4>
          <FileText size={17} /> German work order
        </h4>
        {detail.draft ? (
          <>
            <p lang="de">{detail.draft.text}</p>
            {detail.draft.approvedAt ? (
              <b>Approved locally · Nothing sent</b>
            ) : (
              <button
                disabled={disabled}
                onClick={() => onEdit(detail, "approve")}
              >
                <Check />
                Approve draft
              </button>
            )}
          </>
        ) : (
          <>
            <small>Based on confirmed reports. Nothing will be sent.</small>
            <button disabled={disabled} onClick={() => onEdit(detail, "draft")}>
              Generate draft
            </button>
          </>
        )}
      </div>
      {detail.draft?.approvedAt && <Acknowledgement key={detail.id} />}
      <button
        className="secondary"
        disabled={disabled}
        onClick={() => onEdit(detail, "resolve")}
      >
        Resolve incident
      </button>
      <h4>Confirmed reports</h4>
      {detail.timeline.map((report) => (
        <div key={report.id} className="timeline">
          <Original report={report} />
          <button
            className="plain"
            disabled={disabled}
            onClick={() => onDetach(report, detail)}
          >
            <Undo2 />
            Return to review
          </button>
        </div>
      ))}
    </>
  );
}
