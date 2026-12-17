import { useEffect, useState, useRef } from "react";
import {
  Inbox,
  Layers,
  Clock3,
  Plus,
  Undo2,
  Droplets,
  Heater,
  ArrowUpDown,
  Waves,
  Wrench,
  Check,
  Link2,
  FileText,
  Building2,
  ChevronRight,
  ClipboardList,
} from "lucide-react";
import { api, Failure, type Schema } from "../api";
type Incident = Schema["Incident"];
type Report = Schema["Report"];
type Category = Incident["category"];
const labels = {
  hot_water: "No hot water",
  lift: "Lift malfunction",
  heating: "No heating",
  leak: "Water leak",
  other: "Other issue",
};
const icons = {
  hot_water: Droplets,
  lift: ArrowUpDown,
  heating: Heater,
  leak: Waves,
  other: Wrench,
};
const fallback: Record<string, string> = {
  configuration: "Hosted matching disabled or unconfigured",
  provider: "Embedding service unavailable",
  privacy: "Private details detected",
  excluded: "Manual review needed",
  anchor_pending: "Incident evidence is being indexed",
  no_anchor: "No matching evidence yet",
  no_indexed_match: "No suitable indexed result",
  index_unavailable: "Search index unavailable",
};
const tabs = ["Review queue", "Incidents", "Details"];
const date = (value: string) =>
  new Date(value).toLocaleString("en-GB", {
    timeZone: "Europe/Berlin",
    day: "numeric",
    month: "short",
    hour: "2-digit",
    minute: "2-digit",
  });
function Symptom({ kind }: { kind: Category }) {
  const Icon = icons[kind];
  return (
    <span className={"symbol " + kind}>
      <Icon size={21} />
    </span>
  );
}
function stats(i: Incident) {
  return [
    i.reports + " report" + (i.reports === 1 ? "" : "s"),
    i.unitCount + " unit" + (i.unitCount === 1 ? "" : "s"),
  ].join(" · ");
}
function Original({ r }: { r: Report }) {
  return (
    <>
      <div className="row">
        <b>Unit {r.unitCode}</b>
        <small>{date(r.createdAt)}</small>
      </div>
      <p dir="auto">{r.text}</p>
    </>
  );
}
async function all<T>(path: string) {
  let cursor: string | null = null;
  const items: T[] = [];
  do {
    const page: { items: T[]; nextCursor: string | null } = await api(
      path +
        "?limit=100" +
        (cursor ? "&cursor=" + encodeURIComponent(cursor) : ""),
    );
    items.push(...page.items);
    cursor = page.nextCursor;
  } while (cursor);
  return items;
}
type Selection = { kind: "report" | "incident"; key: string };
type View = {
  queue: Report[];
  incidents: Incident[];
  detail?: Schema["Detail"];
  time: string;
};
export function Desk({
  id,
  csrf,
  expire,
}: {
  id: string;
  csrf: string;
  expire: () => void;
}) {
  const base = "buildings/" + id + "/";
  const [data, set] = useState<View>(),
    [offline, fail] = useState(false),
    [busy, wait] = useState(false),
    [notice, say] = useState(""),
    [error, warn] = useState(""),
    [tab, show] = useState(0);
  const [selection, select] = useState<Selection>(),
    [manual, pick] = useState(""),
    [form, toggle] = useState(false),
    [category, choose] = useState<Category>("other"),
    [title, write] = useState("");
  const flight = useRef(false),
    revision = useRef(0);
  const queue = data?.queue ?? [],
    incidents = data?.incidents ?? [];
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
  const detail = data?.detail?.id === selectedId ? data?.detail : undefined;
  function open(next?: Selection) {
    select(next);
    pick("");
    toggle(false);
    show(next ? 2 : 0);
    warn("");
    say("");
  }
  useEffect(() => {
    let active = true;
    const rev = ++revision.current;
    async function refresh() {
      if (!active || busy) return;
      if (flight.current) {
        setTimeout(refresh, 100);
        return;
      }
      flight.current = true;
      try {
        const [queue, incidents] = await Promise.all([
          all<Report>(base + "reports"),
          all<Incident>(base + "incidents"),
        ]);
        const detail =
          selectedId && incidents.some((i) => i.id === selectedId)
            ? await api<Schema["Detail"]>(base + "incidents/" + selectedId)
            : undefined;
        if (active && rev === revision.current) {
          set({
            queue,
            incidents,
            detail,
            time: new Date().toLocaleTimeString("en-GB", {
              timeZone: "Europe/Berlin",
            }),
          });
          fail(false);
          if (
            selection &&
            !(selection.kind === "report" ? queue : incidents).some(
              (x) => x.id === selection.key,
            )
          ) {
            open();
            warn("This item changed. Review the refreshed list.");
          }
        }
      } catch (e) {
        if (active) {
          fail(true);
          if (e instanceof Failure && e.status === 401) expire();
        }
      } finally {
        flight.current = false;
      }
    }
    void refresh();
    const timer = setInterval(() => {
      if (!flight.current) void refresh();
    }, 2000);
    return () => {
      active = false;
      clearInterval(timer);
    };
  }, [selection, selectedId, busy]);
  async function change(
    path: string,
    body: unknown,
    message: string,
    next?: Selection,
  ) {
    wait(true);
    warn("");
    say("");
    try {
      const res = await api<Schema["Result"]>(base + path, body, {
        "X-CSRF-Token": csrf,
      });
      open(res.incidentId ? { kind: "incident", key: res.incidentId } : next);
      say(message);
    } catch (e) {
      if (e instanceof Failure && e.status === 401) expire();
      else
        warn(
          e instanceof Failure && e.status === 409
            ? "This item changed. Review the latest version before trying again."
            : "Could not save. Check the connection and retry.",
        );
    } finally {
      wait(false);
    }
  }
  function route(r: Report, action: string, extra: object, message: string) {
    return change(
      "reports/" + r.id + "/route",
      { action, reportVersion: r.version, ...extra },
      message,
    );
  }
  function edit(i: Incident, action: "draft" | "approve" | "resolve") {
    if (
      action === "resolve" &&
      !confirm(
        "Resolve this incident? It will become read-only and leave the open list.",
      )
    )
      return;
    return change(
      "incidents/" + i.id + "/" + action,
      { expectedVersion: i.version },
      {
        draft: "German draft prepared.",
        approve: "Approved locally · Nothing sent",
        resolve: "Incident resolved.",
      }[action],
      action === "resolve" ? undefined : { kind: "incident", key: i.id },
    );
  }
  const disabled = busy || offline;
  return (
    <main className="desk">
      <div className="heading">
        <div>
          <h1>Maintenance desk</h1>
          <p aria-live="polite">
            {data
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
          {offline ? "Reconnecting · " : ""}Last sync {data?.time ?? "—"} Berlin
        </small>
      </div>
      {error && <div role="alert">{error}</div>}
      {notice && (
        <div role="status" className="success">
          <Check size={18} />
          {notice}
        </div>
      )}
      <nav>
        {tabs.map((t, i) => (
          <button key={t} aria-pressed={tab === i} onClick={() => show(i)}>
            {t}
          </button>
        ))}
      </nav>
      <div className="columns" data-tab={tab}>
        <section>
          <h2>
            <Inbox /> Review queue <em>{queue.length}</em>
          </h2>
          {queue.map((r) => (
            <button
              key={r.id}
              className="card"
              aria-pressed={current?.id === r.id}
              onClick={() => open({ kind: "report", key: r.id })}
            >
              <Original r={r} />
              <span className="review">
                {r.match.state === "pending"
                  ? "Checking…"
                  : r.match.candidates.some((c) =>
                        incidents.some((i) => i.id === c.incidentId),
                      )
                    ? r.match.mode === "atlas"
                      ? "Compare · Atlas"
                      : "Match suggested"
                    : "Needs review"}
              </span>
              {r.match.fallbackReason && (
                <small className="fallback">Rules fallback</small>
              )}
            </button>
          ))}
          {data && !queue.length && (
            <div className="empty">
              <Inbox />
              Queue clear<small>New resident reports will appear here.</small>
            </div>
          )}
        </section>
        <section>
          <h2>
            <Layers /> Open incidents <em>{incidents.length}</em>
          </h2>
          {incidents.map((i) => (
            <button
              key={i.id}
              className="card"
              aria-pressed={selectedId === i.id}
              onClick={() => open({ kind: "incident", key: i.id })}
            >
              <div className="row">
                <Symptom kind={i.category} />
                <strong>{i.title}</strong>
                <ChevronRight />
              </div>
              <div className="metrics">
                <Building2 size={16} />
                {stats(i)}
              </div>
              <div className="row">
                <small>
                  <Clock3 size={14} /> Since {i.firstSeen && date(i.firstSeen)}
                </small>
                <span className="badge">
                  {i.draft?.approvedAt
                    ? "Approved locally"
                    : i.draft
                      ? "Draft ready"
                      : "Open"}
                </span>
              </div>
            </button>
          ))}
          {data && !incidents.length && (
            <div className="empty">
              <Layers />
              No open incidents
              <small>Create an incident from a report in review.</small>
            </div>
          )}
        </section>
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
                <>
                  <Original r={current} />
                  {current.match.fallbackReason && (
                    <p className="notice">
                      Rules fallback ·{" "}
                      {fallback[current.match.fallbackReason] ??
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
                      {options.map((c) => (
                        <button
                          key={c.incidentId}
                          className="secondary"
                          aria-pressed={target === c.incidentId}
                          onClick={() => pick(c.incidentId)}
                        >
                          {incidents.find((i) => i.id === c.incidentId)?.title}
                          <ChevronRight />
                        </button>
                      ))}
                    </div>
                  )}
                  {target && (
                    <div className="compare">
                      <b>
                        {semantic &&
                        options.some((c) => c.incidentId === target)
                          ? "Semantic similarity · Atlas"
                          : manual
                            ? "Selected incident"
                            : "Same symptom · Rules"}
                      </b>
                      {detail && (
                        <>
                          <h3>{detail.title}</h3>
                          <Original
                            r={
                              detail.timeline.find(
                                (r) => r.id === detail.anchorReportId,
                              ) ?? detail.timeline[0]
                            }
                          />
                          <button
                            disabled={disabled}
                            onClick={() =>
                              route(
                                current,
                                "attach",
                                {
                                  incidentId: detail.id,
                                  incidentVersion: detail.version,
                                },
                                "Report attached." +
                                  (detail.draft
                                    ? " Previous draft cleared."
                                    : ""),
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
                      <select
                        value={manual}
                        onChange={(e) => pick(e.target.value)}
                      >
                        <option value="">
                          {suggestion
                            ? "Suggested incident"
                            : "Select manually"}
                        </option>
                        {incidents.map((i) => (
                          <option key={i.id} value={i.id}>
                            {i.title} · {i.firstSeen && date(i.firstSeen)}
                          </option>
                        ))}
                      </select>
                    </label>
                  )}
                  {form ? (
                    <form
                      onSubmit={(e) => {
                        e.preventDefault();
                        route(
                          current,
                          "create",
                          { category, title },
                          "Incident created.",
                        );
                      }}
                    >
                      <label>
                        Symptom
                        <select
                          value={category}
                          onChange={(e) => {
                            const k = e.target.value as Category;
                            choose(k);
                            write(labels[k]);
                          }}
                        >
                          {Object.entries(labels).map(([k, v]) => (
                            <option key={k} value={k}>
                              {v}
                            </option>
                          ))}
                        </select>
                      </label>
                      <label>
                        Incident title
                        <input
                          value={title}
                          onChange={(e) => write(e.target.value)}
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
                        toggle(true);
                        choose(current.match.category);
                        write(labels[current.match.category]);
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
                        route(
                          current,
                          "dismiss",
                          {},
                          "Suggestion dismissed. Report remains in review.",
                        )
                      }
                    >
                      Dismiss suggestion
                    </button>
                  )}
                </>
              )}
              {!current && detail && (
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
                            onClick={() => edit(detail, "approve")}
                          >
                            <Check />
                            Approve draft
                          </button>
                        )}
                      </>
                    ) : (
                      <>
                        <small>
                          Based on confirmed reports. Nothing will be sent.
                        </small>
                        <button
                          disabled={disabled}
                          onClick={() => edit(detail, "draft")}
                        >
                          Generate draft
                        </button>
                      </>
                    )}
                  </div>
                  <button
                    className="secondary"
                    disabled={disabled}
                    onClick={() => edit(detail, "resolve")}
                  >
                    Resolve incident
                  </button>
                  <h4>Confirmed reports</h4>
                  {detail.timeline.map((r) => (
                    <div key={r.id} className="timeline">
                      <Original r={r} />
                      <button
                        className="plain"
                        disabled={disabled}
                        onClick={() =>
                          route(
                            r,
                            "detach",
                            {
                              incidentId: detail.id,
                              incidentVersion: detail.version,
                            },
                            "Returned to review." +
                              (detail.draft ? " Previous draft cleared." : ""),
                          )
                        }
                      >
                        <Undo2 />
                        Return to review
                      </button>
                    </div>
                  ))}
                </>
              )}
              {!current && !detail && "Loading…"}
            </article>
          )}
        </section>
      </div>
    </main>
  );
}
