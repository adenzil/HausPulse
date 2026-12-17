import type { Schema } from "../api";

export const labels: Record<Schema["Incident"]["category"], string> = {
  hot_water: "No hot water",
  lift: "Lift malfunction",
  heating: "No heating",
  leak: "Water leak",
  other: "Other issue",
};

export function stats({
  reports,
  unitCount,
}: Schema["ProjectorSummary"] | Schema["Incident"]) {
  return [
    reports + " report" + (reports === 1 ? "" : "s"),
    unitCount + " unit" + (unitCount === 1 ? "" : "s"),
  ].join(" · ");
}

export function formatBerlinDateTime(value: string) {
  return new Date(value).toLocaleString("en-GB", {
    timeZone: "Europe/Berlin",
    day: "numeric",
    month: "short",
    hour: "2-digit",
    minute: "2-digit",
  });
}

export function formatBerlinTime(value: Date | string) {
  return new Date(value).toLocaleTimeString("en-GB", {
    timeZone: "Europe/Berlin",
    hour: "2-digit",
    minute: "2-digit",
    second: "2-digit",
  });
}
