import { ArrowUpDown, Droplets, Heater, Waves, Wrench } from "lucide-react";
import type { Schema } from "../api";
import { formatBerlinDateTime } from "./incidentSummary";

type Category = Schema["Incident"]["category"];

const icons = {
  hot_water: Droplets,
  lift: ArrowUpDown,
  heating: Heater,
  leak: Waves,
  other: Wrench,
};

export function Symptom({ kind }: { kind: Category }) {
  const Icon = icons[kind];
  return (
    <span className={"symbol " + kind}>
      <Icon size={21} />
    </span>
  );
}

export function Original({ report }: { report: Schema["Report"] }) {
  return (
    <>
      <div className="row">
        <b>Unit {report.unitCode}</b>
        <small>{formatBerlinDateTime(report.createdAt)}</small>
      </div>
      <p dir="auto">{report.text}</p>
    </>
  );
}
