import { useEffect, useState } from "react";
import { api, Failure, type Schema } from "../api";
import { formatBerlinTime, labels, stats } from "./incidentSummary";

export function Projector() {
  const building = new URLSearchParams(location.search).get("building") ?? "A";
  const [data, setData] = useState<Schema["ProjectorResponse"]>();
  const [lastRefresh, setLastRefresh] = useState<Date>();
  const [error, setError] = useState("");

  useEffect(() => {
    let active = true;
    let timer: ReturnType<typeof setTimeout> | undefined;
    async function refresh() {
      try {
        const result = await api<Schema["ProjectorResponse"]>(
          `buildings/${encodeURIComponent(building)}/projector`,
        );
        if (active) {
          setData(result);
          setLastRefresh(new Date());
          setError("");
        }
      } catch (failure) {
        if (!active) return;
        setData(undefined);
        if (failure instanceof Failure && [401, 404].includes(failure.status)) {
          setError(
            "Open the maintenance desk and sign in with access to this building.",
          );
          return;
        }
        setError("Connection unavailable. Reconnecting…");
      }
      if (active) timer = setTimeout(() => void refresh(), 2000);
    }
    void refresh();
    return () => {
      active = false;
      if (timer) clearTimeout(timer);
    };
  }, [building]);

  return (
    <main className="projector">
      <h1>{data?.buildingName ?? "HausPulse"}</h1>
      <h2>Approved incident summaries</h2>
      {data && <span className="badge">{data.matching}</span>}
      {error && <p role="status">{error}</p>}
      {error && lastRefresh && (
        <p>Last refreshed at {formatBerlinTime(lastRefresh)} Berlin</p>
      )}
      {!error && !data && <p role="status">Loading summaries…</p>}
      {data?.items.length === 0 && <p>No approved summaries yet.</p>}
      <ul className="projector-grid">
        {data?.items.map((row, index) => (
          <li key={`${row.category}-${row.status}-${index}`}>
            <h3>{labels[row.category]}</h3>
            <p>{stats(row)}</p>
            <span className="badge">
              {row.status === "open" ? "Open" : "Resolved"}
            </span>
          </li>
        ))}
      </ul>
    </main>
  );
}
