import { useEffect, useRef, useState } from "react";
import { api, Failure, type Schema } from "../api";
import { formatBerlinTime } from "./incidentSummary";

export function AudienceInvite({
  building,
  csrf,
  expire,
}: {
  building: string;
  csrf: string;
  expire: () => void;
}) {
  const [expires, setExpires] = useState<string | null>();
  const [invite, setInvite] = useState<Schema["AudienceInvite"]>();
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState("");
  const expireRef = useRef(expire);
  expireRef.current = expire;
  const endpoint = `buildings/${encodeURIComponent(building)}/audience`;

  useEffect(() => {
    let active = true;
    api<Schema["AudienceStatus"]>(endpoint)
      .then(({ expiresAt }) => {
        if (active) setExpires(expiresAt);
      })
      .catch((err) => {
        if (!active) return;
        if (err instanceof Failure && err.status === 401) {
          expireRef.current();
          return;
        }
        setError("Could not check the audience invitation.");
      });
    return () => {
      active = false;
    };
  }, [endpoint]);

  useEffect(() => {
    if (!expires) return;
    const timer = setTimeout(
      () => {
        setExpires(null);
        setInvite(undefined);
      },
      Math.max(0, Date.parse(expires) - Date.now()),
    );
    return () => clearTimeout(timer);
  }, [expires]);

  async function change(method: "POST" | "DELETE") {
    setBusy(true);
    setError("");
    try {
      const result = await api<Schema["AudienceInvite"] | undefined>(
        endpoint,
        undefined,
        { "X-CSRF-Token": csrf },
        method,
      );
      setInvite(result);
      setExpires(result?.expiresAt ?? null);
    } catch (err) {
      if (err instanceof Failure && err.status === 401) {
        expire();
        return;
      }
      setError("Could not update the audience invitation. Retry.");
    } finally {
      setBusy(false);
    }
  }

  return (
    <details className="audience-invite">
      <summary>
        <span>Audience intake</span>
        {expires !== undefined && (
          <span className={expires ? "badge" : "review"}>
            {expires ? `Open until ${formatBerlinTime(expires)}` : "Closed"}
          </span>
        )}
      </summary>
      <div className="audience-body">
        {invite && (
          <figure>
            <img
              src={invite.qrImage}
              alt="Scan to open the fictional issue form"
              width="216"
              height="216"
            />
            <figcaption>
              <a href={invite.url} target="_blank" rel="noopener noreferrer">
                Open intake link
              </a>
              {" · "}
              <a href={invite.qrImage} download="hauspulse-intake-qr.svg">
                Download QR
              </a>
            </figcaption>
          </figure>
        )}
        <div className="audience-controls">
          <p>
            {expires
              ? `Open until ${formatBerlinTime(expires)} Berlin`
              : "Audience intake is closed."}
          </p>
          <div className="audience-actions">
            <button
              disabled={busy || expires === undefined}
              onClick={() => void change("POST")}
            >
              {expires ? "Replace QR code" : "Create QR code"}
            </button>
            {expires && (
              <button
                className="secondary"
                disabled={busy}
                onClick={() => void change("DELETE")}
              >
                Close audience intake
              </button>
            )}
          </div>
          {error && <p role="alert">{error}</p>}
        </div>
      </div>
    </details>
  );
}
