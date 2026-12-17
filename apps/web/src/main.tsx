import { Component, type ReactNode, useEffect, useState } from "react";
import { createRoot } from "react-dom/client";
import { ArrowRight, Building2, LockKeyhole, LogOut } from "lucide-react";
import { api, type Schema } from "./api";
import { Brand } from "./Brand";
import { AudienceInvite } from "./features/AudienceInvite";
import { Desk } from "./features/Desk";
import { Intake } from "./features/Intake";
import { Projector } from "./features/Projector";
import "./style.css";

class ErrorBoundary extends Component<
  { children: ReactNode },
  { failed: boolean }
> {
  state = { failed: false };

  static getDerivedStateFromError() {
    return { failed: true };
  }

  render() {
    if (this.state.failed) {
      return (
        <main className="center">
          <section className="intake">
            <Brand />
            <p role="alert">
              Something went wrong. Reload the page to continue.
            </p>
            <button onClick={() => location.reload()}>Reload</button>
          </section>
        </main>
      );
    }
    return this.props.children;
  }
}

function Manager() {
  const [session, setSession] = useState<Schema["Session"] | null>();
  const [error, setError] = useState("");
  const [signOutError, setSignOutError] = useState("");
  const [busy, setBusy] = useState(false);
  const [building, setBuilding] = useState("");

  useEffect(() => {
    api<Schema["Session"]>("session")
      .then((loaded) => {
        setSession(loaded);
        setBuilding((current) =>
          loaded.buildingIds.includes(current)
            ? current
            : (loaded.buildingIds[0] ?? ""),
        );
      })
      .catch(() => setSession(null));
  }, []);

  if (session === undefined) {
    return <main role="status">Loading workspace…</main>;
  }

  if (!session) {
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
              setBusy(true);
              setError("");
              try {
                const loaded = await api<Schema["Session"]>("session", {
                  password: new FormData(e.currentTarget).get("password"),
                });
                setSession(loaded);
                setBuilding(loaded.buildingIds[0] ?? "");
              } catch {
                setError("Sign-in failed. Check your password and connection.");
              } finally {
                setBusy(false);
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
  }

  const activeBuilding = session.buildingIds.includes(building)
    ? building
    : (session.buildingIds[0] ?? "A");

  return (
    <>
      <header>
        <Brand />
        <label className="switch">
          <Building2 size={18} />
          <select
            aria-label="Building"
            value={activeBuilding}
            onChange={(e) => setBuilding(e.target.value)}
          >
            {session.buildings.map((item) => (
              <option key={item.id} value={item.id}>
                {item.name}
              </option>
            ))}
          </select>
        </label>
        <span className="badge">{session.matching}</span>
        <a
          className="nav-link"
          href={`/present?building=${encodeURIComponent(activeBuilding)}`}
          target="_blank"
          rel="noopener"
        >
          Projector
        </a>
        <button
          className="plain"
          aria-label="Sign out"
          onClick={async () => {
            setSignOutError("");
            try {
              await api(
                "session",
                undefined,
                { "X-CSRF-Token": session.csrfToken },
                "DELETE",
              );
              setSession(null);
              setError("");
            } catch {
              setSignOutError(
                "Could not sign out. Check your connection and retry.",
              );
            }
          }}
        >
          <LogOut size={18} />
        </button>
      </header>
      {signOutError && (
        <div role="alert" className="header-alert">
          {signOutError}
        </div>
      )}
      {session.audienceEnabled && (
        <AudienceInvite
          key={activeBuilding}
          building={activeBuilding}
          csrf={session.csrfToken}
          expire={() => setSession(null)}
        />
      )}
      <Desk
        key={activeBuilding}
        id={activeBuilding}
        csrf={session.csrfToken}
        expire={() => setSession(null)}
      />
    </>
  );
}

const routePath = location.pathname.replace(/\/+$/, "");

createRoot(document.getElementById("root")!).render(
  <ErrorBoundary>
    {routePath === "/report" ? (
      <Intake />
    ) : routePath === "/present" ? (
      <Projector />
    ) : (
      <Manager />
    )}
  </ErrorBoundary>,
);
