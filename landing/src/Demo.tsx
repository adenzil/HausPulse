import React, { useState } from "react";
import {
  Check,
  RotateCcw,
  Undo2,
  ArrowRight,
  Droplets,
  ArrowUpDown,
  Workflow,
  Network,
  CheckCircle2,
} from "lucide-react";
const reports = [
  ["12", "en", "My shower only runs cold."],
  ["24", "de", "Seit heute Morgen habe ich kein warmes Wasser."],
  ["31", "tr", "Duştan sadece soğuk su geliyor."],
  ["16", "en", "There is no hot water in the kitchen."],
  ["08", "en", "The elevator isn't working."],
];
export function Demo() {
  const [history, setHistory] = useState<number[]>([]);
  const [selected, select] = useState(0);
  const [error, warn] = useState(false);
  const [phase, change] = useState(0);
  const [unit, lang, text] = reports[selected];
  const water = history.filter((i) => i !== 4).length;
  const lift = history.length - water;
  const done = history.length === 5;
  function focus(i: number) {
    select(i);
    warn(false);
  }
  function route(isLift: boolean) {
    if (isLift !== (selected === 4)) {
      warn(true);
      return;
    }
    const updated = [...history, selected];
    setHistory(updated);
    const next = reports.findIndex((_, i) => !updated.includes(i));
    focus(next < 0 ? selected : next);
  }
  function undo(reset = false) {
    focus(reset ? 0 : history[history.length - 1]);
    setHistory(reset ? [] : history.slice(0, -1));
    change(0);
  }
  return (
    <section className="wrap lab" id="demo">
      <small>Interactive demo</small>
      <h2>
        Take the <em>manager’s seat.</em>
      </h2>
      <p>
        Sort five fictional reports into two incidents, then review the German
        work order.
      </p>
      <div className="panel desk">
        <div className="toolbar">
          <strong>Lindenhof</strong>
          <span>Rules mode · Simulation</span>
          <button
            disabled={!history.length || phase === 3}
            onClick={() => undo()}
          >
            <Undo2 />
            Undo
          </button>
          <button onClick={() => undo(true)}>
            <RotateCcw />
            Reset
          </button>
        </div>
        <div className="meter">
          <div style={{ width: history.length * 20 + "%" }} />
        </div>
        <div className="workspace">
          <div className="queue">
            <strong>Inbox · {5 - history.length} left</strong>
            {reports.map(([u, l, t], i) => (
              <button
                key={u}
                disabled={history.includes(i)}
                aria-pressed={!done && selected === i}
                onClick={() => focus(i)}
              >
                <b>{history.includes(i) ? <Check /> : l.toUpperCase()}</b>
                <span>
                  Unit {u}
                  <span lang={l}>{t}</span>
                </span>
              </button>
            ))}
          </div>
          <div className="review" aria-live="polite">
            <div className="totals">
              <span>
                <Droplets />
                Hot water <b>{water}</b>
              </span>
              <span>
                <ArrowUpDown />
                Lift <b>{lift}</b>
              </span>
            </div>
            {!done ? (
              <div className="enter" key={selected}>
                <small>
                  Unit {unit} · 10:0{selected} · {lang}
                </small>
                <blockquote lang={lang}>“{text}”</blockquote>
                <p>
                  {selected === 4
                    ? "The resident reports a lift fault."
                    : water
                      ? "Suggested match · Compare with “" +
                        reports[history.find((i) => i !== 4)!][2] +
                        "”"
                      : "The resident reports cold water. Open an incident to start grouping."}
                </p>
                <div className="choices">
                  {["Hot water", "Lift"].map((name, i) => (
                    <button
                      className="btn"
                      key={name}
                      onClick={() => route(Boolean(i))}
                    >
                      {(i ? lift : water) ? "Link to" : "Open"} {name}
                      <ArrowRight />
                    </button>
                  ))}
                </div>
                {error && (
                  <p role="alert">
                    {selected === 4
                      ? "The lift needs a separate incident."
                      : "This report describes a water issue. Choose Hot water."}{" "}
                    The counts haven’t changed.
                  </p>
                )}
              </div>
            ) : (
              <div className="enter" key={phase}>
                {phase === 0 ? (
                  <>
                    <small>Inbox clear</small>
                    <h3>Four homes reported no hot water.</h3>
                    <p>
                      The lift is a separate job. Prepare a brief for the water
                      incident.
                    </p>
                  </>
                ) : phase === 3 ? (
                  <>
                    <CheckCircle2 />
                    <h3>Hot water incident resolved</h3>
                    <p>
                      The lift stays open. Nothing was sent. Reset to try a
                      different review order.
                    </p>
                  </>
                ) : (
                  <>
                    <small>
                      {phase === 1 ? "Draft preview" : "Approved locally"} ·
                      Nothing sent
                    </small>
                    <div className="brief" lang="de">
                      Prüfauftrag – Lindenhof
                      <br />
                      Gemeldete Störung: Fehlendes Warmwasser
                      <br />
                      Erste Meldung: 17.12.2026 um 10:00 Uhr
                      <br />
                      Anzahl der Meldungen: 4<br />
                      Betroffene Wohnungen laut Meldungen: 4<br />
                      <br />
                      Die Ursache ist noch unklar. Bitte prüfen Sie die
                      gemeldete Störung und teilen Sie uns den nächsten
                      möglichen Termin mit.
                    </div>
                  </>
                )}
                <button
                  className="btn primary"
                  onClick={() => (phase === 3 ? undo(true) : change(phase + 1))}
                >
                  {
                    [
                      "Generate draft",
                      "Approve draft",
                      "Resolve water incident",
                      "Try again",
                    ][phase]
                  }
                  <ArrowRight />
                </button>
              </div>
            )}
          </div>
        </div>
      </div>
      <div className="jump">
        <a href="/how-it-works/#workflow">
          <Workflow />
          Workflow chart
        </a>
        <a href="/how-it-works/#technical">
          <Network />
          API & AI flowchart
        </a>
      </div>
    </section>
  );
}
