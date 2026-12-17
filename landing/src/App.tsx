import React, { useState } from "react";

import {
  ArrowRight,
  ArrowUpRight,
  Play,
  MessagesSquare,
  Layers,
  FileCheck2,
  Plus,
  Menu,
  X,
  DoorOpen,
  Inbox,
  SearchCheck,
  Undo2,
  CheckCircle2,
} from "lucide-react";
import "@fontsource-variable/manrope/index.css";
import "@fontsource/instrument-serif/latin-400-italic.css";
import "./style.css";
import "./interactive.css";
import { Demo } from "./Demo";
import { Flows } from "./Flows";

const logo = (
  <a className="brand" href="/">
    <img src="/haus.svg" alt="" width="38" height="38" />
    HausPulse
  </a>
);
const demoLink = (
  <a className="btn dark" href="/#demo">
    Try the demo <ArrowUpRight />
  </a>
);
function Header({ guide }: { guide: boolean }) {
  const [open, setOpen] = useState(false);
  return (
    <header>
      <div className="wrap bar">
        {logo}
        <nav
          id="links"
          className={open ? "open" : ""}
          onClick={() => setOpen(false)}
        >
          <a aria-current={!guide ? "page" : undefined} href="/">
            Overview
          </a>
          <a aria-current={guide ? "page" : undefined} href="/how-it-works/">
            How it works
          </a>
          <a href="/how-it-works/#technical">AI & API</a>
          <a href="/#faq">FAQ</a>
        </nav>
        {demoLink}
        <button
          className="menu"
          aria-label="Toggle navigation"
          aria-controls="links"
          aria-expanded={open}
          onClick={() => setOpen(!open)}
        >
          {open ? <X /> : <Menu />}
        </button>
      </div>
    </header>
  );
}

const highlights = [
  [
    MessagesSquare,
    "Multilingual reports",
    "Residents describe a problem in their own words, right from their phone.",
  ],
  [
    Layers,
    "Incident grouping",
    "Compare original messages and confirm which reports belong together.",
  ],
  [
    FileCheck2,
    "German work orders",
    "Review a German draft with the symptoms, unit count and first report time.",
  ],
] as const;
function Film() {
  const dialog = React.useRef<HTMLDialogElement>(null);
  const player = React.useRef<HTMLVideoElement>(null);
  return (
    <>
      <a
        className="btn"
        href="/hauspulse.mp4"
        aria-haspopup="dialog"
        onClick={(event) => {
          if (event.metaKey || event.ctrlKey || event.shiftKey || event.altKey)
            return;
          event.preventDefault();
          dialog.current?.showModal();
          void player.current?.play().catch(() => {
            // Native controls remain available if playback requires another gesture.
          });
        }}
      >
        <Play fill="currentColor" />
        Watch the film
      </a>
      <dialog
        className="film"
        ref={dialog}
        aria-labelledby="film-title"
        onClose={() => {
          const video = player.current;
          if (video) {
            video.pause();
            video.currentTime = 0;
          }
        }}
      >
        <div>
          <strong id="film-title">From report to resolution</strong>
          <button
            aria-label="Close video"
            onClick={() => dialog.current?.close()}
          >
            <X />
          </button>
        </div>
        <video
          ref={player}
          src="/hauspulse.mp4"
          controls
          playsInline
          preload="none"
          aria-label="Lindenhof maintenance demo"
          aria-describedby="film-summary"
        >
          <track
            kind="captions"
            src="/hauspulse.en.vtt"
            srcLang="en"
            label="English"
            default
          />
        </video>
        <details>
          <summary>
            Video description <Plus />
          </summary>
          <p id="film-summary">
            In a dramatization at Lindenhof, four residents report missing hot
            water in English, German and Turkish. A fifth reports a lift fault.
            MongoDB saves the reports. Voyage AI embeddings and Atlas Vector
            Search suggest the same hot-water incident for reports written in
            different languages. The film captures this with the local
            voyage-4-nano model and Atlas Local. The coordinator checks the
            original messages, confirms the links from four apartments and
            opens a separate lift incident. She approves a German work order
            locally. Nothing is sent. After a fictional repair, she marks the
            hot water incident resolved. The lift remains open.
          </p>
        </details>
      </dialog>
    </>
  );
}
function Overview() {
  return (
    <>
      <section className="wrap hero">
        <div>
          <small>For property managers</small>
          <h1>
            Many reports.
            <br />
            <em>One clear view.</em>
          </h1>
          <p>
            HausPulse helps property managers group maintenance reports across
            languages, spot shared issues and prepare German work orders.
          </p>
          <div className="actions">
            <a className="btn primary" href="#demo">
              Try the demo <ArrowRight />
            </a>
            <Film />
          </div>
        </div>
        <div className="scene">
          <img
            src="/berlin.webp"
            alt="Berlin apartment building with five windows lit in orange"
            fetchPriority="high"
          />
          {[
            ["DE", "Kein warmes Wasser."],
            ["EN", "My shower only runs cold."],
            ["TR", "Sıcak su yok."],
          ].map(([code, text]) => (
            <div
              key={code}
              className={"note " + code}
              lang={code.toLowerCase()}
            >
              <b>{code}</b>
              {text}
            </div>
          ))}
        </div>
      </section>
      <div className="strip">
        <section className="wrap features">
          {highlights.map(([Icon, title, body]) => (
            <article key={title}>
              <span className="icon">
                <Icon />
              </span>
              <h3>{title}</h3>
              <p>{body}</p>
            </article>
          ))}
        </section>
      </div>
      <Demo />
      <section className="wrap faq" id="faq">
        <div>
          <small>FAQ</small>
          <h2>Common questions</h2>
        </div>
        <div>
          {[
            [
              "What does HausPulse match?",
              "The local demo uses rules for example phrases in English, German and Turkish. It suggests open incidents in the same building. A manager can always review the original and choose manually.",
            ],
            [
              "Can residents see other reports?",
              "No. In the app, an invitation limits intake to one building. Residents get a private reference for their own report. Only the operator can open the review queue.",
            ],
            [
              "What if two people report from one home?",
              "Both reports stay visible. If you link them to the same incident, the home counts once. The count only covers homes that reported the issue.",
            ],
            [
              "Does approval contact a contractor?",
              "No. Approval records the version you reviewed. If the evidence changes, you need to review a fresh draft. Nothing is sent.",
            ],
            [
              "Can I use this for a real building?",
              "HausPulse is a local demonstration with fictional buildings. This preview accepts no personal details and cannot handle real maintenance requests or emergencies.",
            ],
          ].map(([q, a]) => (
            <details key={q}>
              <summary>
                {q}
                <Plus />
              </summary>
              <p>{a}</p>
            </details>
          ))}
        </div>
      </section>
    </>
  );
}

const steps = [
  [
    DoorOpen,
    "Enter the right building",
    "A resident opens a private invitation on their phone. The app checks that the invitation is valid and fixes the building to Lindenhof. The resident selects unit 12 from that building’s fictional units.",
  ],
  [
    MessagesSquare,
    "Report one problem",
    "The resident writes “My shower only runs cold.” The app saves the original before returning a reference. If saving fails, the text stays on screen for a retry. Retrying the same submission won’t create a duplicate.",
  ],
  [
    Inbox,
    "Review the inbox",
    "The manager sees the original message in the review queue and opens a hot water incident. New reports appear as the desk refreshes every two seconds, even if matching is unavailable.",
  ],
  [
    SearchCheck,
    "Check a suggested match",
    "Unit 24 writes “Seit heute Morgen habe ich kein warmes Wasser.” Rules suggest the open hot water incident at Lindenhof. The manager compares both messages. Suggestions leave the confirmed count unchanged.",
  ],
  [
    Layers,
    "Confirm or separate",
    "The manager links matching reports from units 24, 31 and 16. That makes four reports from four homes. A lift fault in unit 08 gets its own incident. The manager can dismiss a suggestion and choose manually.",
  ],
  [
    Undo2,
    "Correct a mistake",
    "A manager can return a wrongly linked message to review. The counts update and any draft and approval are cleared. Removing the last report archives the empty incident.",
  ],
  [
    FileCheck2,
    "Review the German draft",
    "The draft lists the building, symptom, first report time and counts. It asks a contractor to investigate and leaves the cause open. Approval applies only to the current version and sends nothing.",
  ],
  [
    CheckCircle2,
    "Resolve the incident",
    "The manager can close an incident with or without a draft. It becomes read-only and disappears from future suggestions. A later recurrence starts fresh.",
  ],
] as const;
function Guide() {
  return (
    <section className="wrap guide">
      <small>How it works</small>
      <h1>
        From report <em>to resolution.</em>
      </h1>
      <p>
        Explore the manager’s workflow, then trace the requests and see how
        optional AI matching works.
      </p>
      <Flows />
      <small>Walkthrough</small>
      <h2>A morning at Lindenhof</h2>
      <ol>
        {steps.map(([Icon, title, body], i) => (
          <li key={title}>
            <span className="icon">
              <Icon />
            </span>
            <div>
              <small>Step 0{i + 1}</small>
              <h3>{title}</h3>
              <p>{body}</p>
            </div>
          </li>
        ))}
      </ol>
      {demoLink}
    </section>
  );
}
export function App({ guide }: { guide: boolean }) {
  return (
    <>
      <Header guide={guide} />
      <main>{guide ? <Guide /> : <Overview />}</main>
      <footer>
        <div className="wrap bar">
          {logo}
          <a href="/how-it-works/">How it works</a>
          <a href="/how-it-works/#technical">AI & API</a>
          <a href="/#faq">FAQ</a>
        </div>
      </footer>
    </>
  );
}
