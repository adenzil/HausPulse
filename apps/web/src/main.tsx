import { createRoot } from "react-dom/client";
import { useEffect, useState } from "react";
import { ArrowRight, LockKeyhole, LogOut, Building2 } from "lucide-react";
import { api, type Schema } from "./api";
import { Intake } from "./features/Intake";
import { Desk } from "./features/Desk";
import "./style.css";

export function Brand() {
  return (
    <strong className="brand">
      <svg
        width="37"
        height="37"
        viewBox="0 0 40 40"
        fill="none"
        stroke="white"
        strokeWidth="2.3"
        strokeLinejoin="round"
        strokeLinecap="round"
      >
        <rect width="40" height="40" rx="12" stroke="none" fill="#08786f" />
        <path d="M8 20v-3L20 7l12 10v3M11 26v5h18v-5M6 23h9l3-7 4 11 3-6 2 2h7" />
      </svg>
      Haus<span>Pulse</span>
    </strong>
  );
}
function Manager() {
  const [session, set] = useState<Schema["Session"] | null>(),
    [error, fail] = useState(""),
    [busy, wait] = useState(false),
    [building, choose] = useState("A");
  useEffect(() => {
    api<Schema["Session"]>("session")
      .then(set)
      .catch(() => set(null));
  }, []);
  if (session === undefined)
    return <main role="status">Loading workspace…</main>;
  if (!session)
    return (
      <main className="center">
        <section className="login">
          <aside>
            <Brand />
            <h1>
              Building maintenance,
              <br />
              in one place.
            </h1>
            <p>
              Review resident reports, group related issues and prepare work
              orders.
            </p>
            <img src="/street.svg" alt="" />
          </aside>
          <form
            onSubmit={async (e) => {
              e.preventDefault();
              wait(true);
              try {
                set(
                  await api("session", {
                    password: new FormData(e.currentTarget).get("password"),
                  }),
                );
              } catch {
                fail("Sign-in failed. Check your password and connection.");
              } finally {
                wait(false);
              }
            }}
          >
            <span className="icon">
              <LockKeyhole />
            </span>
            <h2>Operator sign-in</h2>
            <p>Access your maintenance desk.</p>
            <label>
              Operator password
              <input
                type="password"
                autoComplete="current-password"
                name="password"
                placeholder="Enter password"
                required
              />
            </label>
            {error && <p role="alert">{error}</p>}
            <button disabled={busy}>
              Sign in <ArrowRight />
            </button>
            <small>Local demo · Fictional buildings only</small>
          </form>
        </section>
      </main>
    );
  return (
    <>
      <header>
        <Brand />
        <label className="switch">
          <Building2 size={18} />
          <select
            aria-label="Building"
            value={building}
            onChange={(e) => choose(e.target.value)}
          >
            {session.buildingIds.map((id) => (
              <option key={id} value={id}>
                {id === "A" ? "Lindenhof" : "Hofgarten"}
              </option>
            ))}
          </select>
        </label>
        <span className="badge">{session.matching}</span>
        <button
          className="plain"
          aria-label="Sign out"
          onClick={async () => {
            try {
              await api(
                "session",
                undefined,
                { "X-CSRF-Token": session.csrfToken },
                "DELETE",
              );
              set(null);
              fail("");
            } catch {
              alert("Could not sign out. Retry.");
            }
          }}
        >
          <LogOut size={18} />
        </button>
      </header>
      <Desk
        key={building}
        id={building}
        csrf={session.csrfToken}
        expire={() => set(null)}
      />
    </>
  );
}
createRoot(document.getElementById("root")!).render(
  location.pathname === "/report" ? <Intake /> : <Manager />,
);
