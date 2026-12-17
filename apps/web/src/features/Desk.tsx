import { useEffect, useRef, useState } from "react";
import { Check, ClipboardList, FileText } from "lucide-react";
import { api, Failure, type Schema } from "../api";
import { IncidentDetail } from "./IncidentDetail";
import { IncidentList } from "./IncidentList";
import { formatBerlinTime } from "./incidentSummary";
import { ReportReview } from "./ReportReview";
import { ReviewQueue } from "./ReviewQueue";

type Incident = Schema["Incident"];
type Report = Schema["Report"];
type RouteCommand = Schema["Create"] | Schema["Link"] | Schema["Dismiss"];
type Selection = { kind: "report" | "incident"; key: string };

const tabs = ["Review queue", "Incidents", "Details"];

async function all<T extends { id: string }>(path: string): Promise<T[]> {
  let cursor: string | null = null;
  const seen = new Set<string>();
  const items: T[] = [];
  do {
    const page: { items: T[]; nextCursor: string | null } = await api(
      path +
        "?limit=100" +
        (cursor ? "&cursor=" + encodeURIComponent(cursor) : ""),
    );
    for (const item of page.items) {
      if (!seen.has(item.id)) {
        seen.add(item.id);
        items.push(item);
      }
    }
    cursor = page.nextCursor;
  } while (cursor);
  return items;
}

export function Desk({
  id,
  csrf,
  expire,
}: {
  id: string;
  csrf: string;
  expire: () => void;
}) {
  const base = `buildings/${encodeURIComponent(id)}/`;
  const [lists, setLists] = useState<{
    queue: Report[];
    incidents: Incident[];
    time: string;
  }>();
  const [detail, setDetail] = useState<Schema["Detail"]>();
  const [offline, setOffline] = useState(false);
  const [busy, setBusy] = useState(false);
  const [notice, setNotice] = useState("");
  const [error, setError] = useState("");
  const [tab, setTab] = useState(0);
  const [selection, setSelection] = useState<Selection>();
  const [manual, setManual] = useState("");
  const [refreshTick, setRefreshTick] = useState(0);

  const selectionRef = useRef(selection);
  selectionRef.current = selection;
  const expireRef = useRef(expire);
  expireRef.current = expire;

  const queue = lists?.queue ?? [];
  const incidents = lists?.incidents ?? [];
  const current =
    selection?.kind === "report"
      ? queue.find((r) => r.id === selection.key)
      : undefined;
  const options =
    current?.match.candidates.filter((c) =>
      incidents.some((i) => i.id === c.incidentId),
    ) ?? [];
  const semantic = current?.match.mode === "atlas";
  const suggestion = options.find((c) => !semantic || c.preferred)?.incidentId;
  const target = manual || suggestion;
  const selectedId = selection?.kind === "incident" ? selection.key : target;
  const selectedIncident = selectedId
    ? incidents.find((i) => i.id === selectedId)
    : undefined;
  const selectedDetail = detail?.id === selectedId ? detail : undefined;

  function open(next?: Selection) {
    setSelection(next);
    setManual("");
    setTab(next ? 2 : 0);
    setError("");
    setNotice("");
  }

  useEffect(() => {
    let active = true;
    let inFlight = false;
    let timer: ReturnType<typeof setInterval> | undefined;

    async function refreshLists() {
      if (!active || busy || inFlight) return;
      inFlight = true;
      try {
        const [nextQueue, nextIncidents] = await Promise.all([
          all<Report>(base + "reports"),
          all<Incident>(base + "incidents"),
        ]);
        if (!active) return;
        setLists({
          queue: nextQueue,
          incidents: nextIncidents,
          time: formatBerlinTime(new Date()),
        });
        setOffline(false);
        const currentSelection = selectionRef.current;
        if (
          currentSelection &&
          !(
            currentSelection.kind === "report" ? nextQueue : nextIncidents
          ).some((item) => item.id === currentSelection.key)
        ) {
          open();
          setError("This item changed. Review the refreshed list.");
        }
      } catch (err) {
        if (!active) return;
        setOffline(true);
        if (err instanceof Failure && err.status === 401) {
          expireRef.current();
        }
      } finally {
        inFlight = false;
      }
    }

    void refreshLists();
    timer = setInterval(() => void refreshLists(), 2000);
    return () => {
      active = false;
      if (timer) clearInterval(timer);
    };
  }, [base, busy, refreshTick]);

  const selectedVersion = selectedIncident?.version;
  useEffect(() => {
    if (!selectedId || !selectedVersion) {
      setDetail(undefined);
      return;
    }
    let active = true;
    api<Schema["Detail"]>(base + "incidents/" + encodeURIComponent(selectedId))
      .then((loaded) => {
        if (active) setDetail(loaded);
      })
      .catch((err) => {
        if (!active) return;
        if (err instanceof Failure && err.status === 401) {
          expireRef.current();
        }
      });
    return () => {
      active = false;
    };
  }, [base, selectedId, selectedVersion, refreshTick]);

  function handleMutationError(err: unknown) {
    if (err instanceof Failure && err.status === 401) {
      expire();
    } else if (err instanceof Failure && err.status === 409) {
      setError(
        "This item changed. Review the latest version before trying again.",
      );
      setRefreshTick((n) => n + 1);
    } else {
      setError("Could not save. Check the connection and retry.");
    }
  }

  async function routeReport(
    report: Report,
    command: RouteCommand,
    message: string,
  ) {
    setBusy(true);
    setError("");
    setNotice("");
    try {
      const result = await api<Schema["Result"]>(
        `${base}reports/${encodeURIComponent(report.id)}/route`,
        command,
        { "X-CSRF-Token": csrf },
      );
      open(
        result.incidentId
          ? { kind: "incident", key: result.incidentId }
          : undefined,
      );
      setNotice(message);
      setRefreshTick((n) => n + 1);
    } catch (err) {
      handleMutationError(err);
    } finally {
      setBusy(false);
    }
  }

  async function editIncident(
    incident: Incident,
    action: "draft" | "approve" | "resolve",
  ) {
    if (
      action === "resolve" &&
      !confirm(
        "Resolve this incident? It will become read-only and leave the open list.",
      )
    ) {
      return;
    }
    setBusy(true);
    setError("");
    setNotice("");
    try {
      await api<Schema["Incident"]>(
        `${base}incidents/${encodeURIComponent(incident.id)}/${action}`,
        { expectedVersion: incident.version },
        { "X-CSRF-Token": csrf },
      );
      open(
        action === "resolve"
          ? undefined
          : { kind: "incident", key: incident.id },
      );
      setNotice(
        {
          draft: "German draft prepared.",
          approve: "Approved locally · Nothing sent",
          resolve: "Incident resolved.",
        }[action],
      );
      setRefreshTick((n) => n + 1);
    } catch (err) {
      handleMutationError(err);
    } finally {
      setBusy(false);
    }
  }

  const disabled = busy || offline;

  return (
    <main className="desk">
      <div className="heading">
        <div>
          <h1>Maintenance desk</h1>
          <p aria-live="polite">
            {lists
              ? queue.length +
                " unassigned · " +
                incidents.length +
                " open incident" +
                (incidents.length === 1 ? "" : "s")
              : "Loading reports…"}
          </p>
        </div>
        <small className="sync">
          <i className={offline ? "off" : ""} />
          {offline ? "Reconnecting · " : ""}Last sync {lists?.time ?? "—"}{" "}
          Berlin
        </small>
      </div>
      {error && <div role="alert">{error}</div>}
      {notice && (
        <div role="status" className="success">
          <Check size={18} />
          {notice}
        </div>
      )}
      <nav role="tablist" aria-label="Workspace panels">
        {tabs.map((label, index) => (
          <button
            key={label}
            role="tab"
            aria-selected={tab === index}
            onClick={() => setTab(index)}
          >
            {label}
          </button>
        ))}
      </nav>
      <div className="columns" data-tab={tab}>
        <ReviewQueue
          queue={queue}
          incidents={incidents}
          loaded={Boolean(lists)}
          selectedId={current?.id}
          onSelect={(reportId) => open({ kind: "report", key: reportId })}
        />
        <IncidentList
          incidents={incidents}
          loaded={Boolean(lists)}
          selectedId={selectedId}
          onSelect={(incidentId) => open({ kind: "incident", key: incidentId })}
        />
        <section>
          <h2>
            <ClipboardList /> {current ? "Review report" : "Incident details"}
          </h2>
          {!selection ? (
            <div className="empty">
              <FileText />
              Select a report or incident
              <small>
                Inspect the original messages and decide what belongs together.
              </small>
            </div>
          ) : (
            <article>
              {current && (
                <ReportReview
                  key={current.id}
                  report={current}
                  incidents={incidents}
                  options={options}
                  semantic={semantic}
                  suggestion={suggestion}
                  manual={manual}
                  target={target}
                  detail={selectedDetail}
                  disabled={disabled}
                  onPick={setManual}
                  onRoute={(report, cmd, msg) =>
                    void routeReport(report, cmd, msg)
                  }
                />
              )}
              {!current && selectedDetail && (
                <IncidentDetail
                  detail={selectedDetail}
                  disabled={disabled}
                  onEdit={(incident, action) =>
                    void editIncident(incident, action)
                  }
                  onDetach={(report, incident) =>
                    void routeReport(
                      report,
                      {
                        action: "detach",
                        reportVersion: report.version,
                        incidentId: incident.id,
                        incidentVersion: incident.version,
                      },
                      "Returned to review." +
                        (incident.draft ? " Previous draft cleared." : ""),
                    )
                  }
                />
              )}
              {!current && !selectedDetail && "Loading…"}
            </article>
          )}
        </section>
      </div>
    </main>
  );
}
