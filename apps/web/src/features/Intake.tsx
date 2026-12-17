import { useEffect, useRef, useState } from "react";
import { ArrowRight, CheckCircle2 } from "lucide-react";
import { api, Failure, type Schema } from "../api";
import { Brand } from "../Brand";

interface Copy {
  simulated: string;
  notice: string;
  hostedNotice: string;
  unitLabel: string;
  chooseUnit: string;
  issueLabel: string;
  chooseExample: string;
  issueHint: string;
  submit: string;
  sending: string;
  received: string;
  noContractor: string;
  reportAnother: string;
  invalidError: string;
  connectionError: string;
  retry: string;
  rateLimited: string;
}

type Lang = "EN" | "DE" | "TR";
type ErrorKey = "invalidError" | "connectionError" | "rateLimited";

const copy: Record<Lang, Copy> = {
  EN: {
    simulated: "Simulated building",
    notice:
      "Demo only. Use fictional details. This form is not monitored for emergencies.",
    hostedNotice:
      "Your issue description may be sent to Voyage AI for matching. Omit personal details.",
    unitLabel: "Fictional unit",
    chooseUnit: "Choose a unit",
    issueLabel: "What stopped working?",
    chooseExample: "Choose an example",
    issueHint: "Describe one issue in 5–1000 characters.",
    submit: "Report issue",
    sending: "Sending…",
    received: "Report received",
    noContractor: "No contractor has been contacted.",
    reportAnother: "Report another issue",
    invalidError: "Check the invitation and form.",
    connectionError: "Connection failed. Retry.",
    retry: "Retry",
    rateLimited: "Too many requests. Wait a minute and try again.",
  },
  DE: {
    simulated: "Simuliertes Gebäude",
    notice: "Nur Demo. Bitte nur erfundene Angaben. Nicht für Notfälle.",
    hostedNotice:
      "Für den Abgleich kann der Meldungstext an Voyage AI gehen. Keine persönlichen Angaben.",
    unitLabel: "Fiktive Wohnung",
    chooseUnit: "Wohnung wählen",
    issueLabel: "Was funktioniert nicht?",
    chooseExample: "Beispiel wählen",
    issueHint: "Ein Problem in 5–1000 Zeichen.",
    submit: "Problem melden",
    sending: "Wird gesendet…",
    received: "Meldung erhalten",
    noContractor: "Kein Handwerker wurde kontaktiert.",
    reportAnother: "Weiteres Problem melden",
    invalidError: "Einladung und Angaben prüfen.",
    connectionError: "Verbindung fehlgeschlagen.",
    retry: "Erneut versuchen",
    rateLimited:
      "Zu viele Anfragen. Bitte warte eine Minute und versuche es erneut.",
  },
  TR: {
    simulated: "Simülasyon binası",
    notice:
      "Sadece demo. Hayali bilgiler kullanın. Acil durumlar için takip edilmez.",
    hostedNotice:
      "Eşleştirme için açıklamanız Voyage AI’a gönderilebilir. Kişisel bilgi girmeyin.",
    unitLabel: "Hayali daire",
    chooseUnit: "Daire seçin",
    issueLabel: "Ne çalışmıyor?",
    chooseExample: "Bir örnek seçin",
    issueHint: "Tek sorun yazın (5–1000 karakter).",
    submit: "Sorunu bildir",
    sending: "Gönderiliyor…",
    received: "Bildirim alındı",
    noContractor: "Hiçbir yükleniciyle iletişime geçilmedi.",
    reportAnother: "Başka sorun bildir",
    invalidError: "Daveti ve bilgileri kontrol edin.",
    connectionError: "Bağlantı hatası.",
    retry: "Tekrar dene",
    rateLimited:
      "Çok fazla istek gönderildi. Bir dakika bekleyip tekrar deneyin.",
  },
};

function takeInvite() {
  const invite = new URLSearchParams(location.hash.slice(1)).get("invite");
  if (invite) history.replaceState(null, "", location.pathname);
  return invite;
}

export function Intake() {
  const [visit, setVisit] = useState(() => ({
    invite: takeInvite(),
    revision: 0,
  }));
  useEffect(() => {
    function rescan() {
      const invite = takeInvite();
      if (invite) {
        setVisit((previous) => ({ invite, revision: previous.revision + 1 }));
      }
    }
    window.addEventListener("hashchange", rescan);
    return () => window.removeEventListener("hashchange", rescan);
  }, []);
  return <IntakeForm key={visit.revision} invite={visit.invite} />;
}

function IntakeForm({ invite }: { invite: string | null }) {
  const [lang, setLang] = useState<Lang>("EN");
  const t = copy[lang];
  const [building, setBuilding] = useState<Schema["Building"]>();
  const [text, setText] = useState("");
  const [unitCode, setUnitCode] = useState("");
  const [busy, setBusy] = useState(false);
  const [receipt, setReceipt] = useState("");
  const [error, setError] = useState<ErrorKey | null>(null);
  const receiptRef = useRef<HTMLDivElement>(null);
  const idempotencyKey = useRef(crypto.randomUUID());
  const noteRef = useRef<HTMLParagraphElement>(null);

  useEffect(() => {
    if (receipt) receiptRef.current?.focus();
  }, [receipt]);

  function handleFailure(err: unknown) {
    setError(
      err instanceof Failure && err.status === 429
        ? "rateLimited"
        : err instanceof Failure && err.status < 500
          ? "invalidError"
          : "connectionError",
    );
    requestAnimationFrame(() => noteRef.current?.focus());
  }

  async function loadContext() {
    if (!invite) {
      setError("invalidError");
      requestAnimationFrame(() => noteRef.current?.focus());
      return;
    }
    setError(null);
    try {
      setBuilding(await api<Schema["Building"]>("intake/context", { invite }));
    } catch (err) {
      handleFailure(err);
    }
  }

  useEffect(() => {
    void loadContext();
  }, []);

  function resetKey() {
    idempotencyKey.current = crypto.randomUUID();
    setError(null);
  }

  const count = Array.from(text).length;
  const presets = building?.choices?.[lang] ?? [];

  return (
    <main className="center" lang={lang.toLowerCase()}>
      <section className="intake">
        <div className="row">
          <Brand />
          <select
            aria-label="Language"
            value={lang}
            onChange={(e) => {
              if (building?.choices) {
                resetKey();
                setText("");
              }
              setLang(e.target.value as Lang);
            }}
          >
            {(Object.keys(copy) as Lang[]).map((code) => (
              <option key={code}>{code}</option>
            ))}
          </select>
        </div>
        {building && (
          <>
            <h2>{building.name}</h2>
            <small>{t.simulated}</small>
          </>
        )}
        {error && (
          <p role="alert" tabIndex={-1} ref={noteRef}>
            {t[error]}
          </p>
        )}
        {!building ? (
          error &&
          invite && (
            <button onClick={() => void loadContext()}>{t.retry}</button>
          )
        ) : receipt ? (
          <div ref={receiptRef} tabIndex={-1} role="status">
            <CheckCircle2 />
            <h2>{t.received}</h2>
            <code>#{receipt.slice(0, 10)}</code>
            <p>{t.noContractor}</p>
            <button
              onClick={() => {
                resetKey();
                setReceipt("");
                setText("");
                setUnitCode("");
              }}
            >
              {t.reportAnother}
            </button>
          </div>
        ) : (
          <form
            onSubmit={async (e) => {
              e.preventDefault();
              setBusy(true);
              setError(null);
              try {
                const res = await api<Schema["Receipt"]>(
                  "reports",
                  { invite, text, unitCode },
                  { "Idempotency-Key": idempotencyKey.current },
                );
                setReceipt(res.receipt);
              } catch (err) {
                handleFailure(err);
              } finally {
                setBusy(false);
              }
            }}
          >
            <p className="notice">
              {t.notice} {building.hosted && t.hostedNotice}
            </p>
            <label>
              {t.unitLabel}
              <select
                required
                disabled={busy}
                value={unitCode}
                onChange={(e) => {
                  resetKey();
                  setUnitCode(e.target.value);
                }}
              >
                <option value="">{t.chooseUnit}</option>
                {building.unitCodes.map((unit) => (
                  <option key={unit}>{unit}</option>
                ))}
              </select>
            </label>
            <label>
              {t.issueLabel}
              {building.choices ? (
                <select
                  required
                  disabled={busy}
                  value={text}
                  onChange={(e) => {
                    resetKey();
                    setText(e.target.value);
                  }}
                >
                  <option value="">{t.chooseExample}</option>
                  {presets.map((message) => (
                    <option key={message}>{message}</option>
                  ))}
                </select>
              ) : (
                <textarea
                  required
                  disabled={busy}
                  value={text}
                  onChange={(e) => {
                    resetKey();
                    setText(Array.from(e.target.value).slice(0, 1000).join(""));
                  }}
                />
              )}
            </label>
            {!building.choices && (
              <div className="row">
                <small>{t.issueHint}</small>
                <small>{count}/1000</small>
              </div>
            )}
            <button
              disabled={busy || !unitCode || Array.from(text.trim()).length < 5}
            >
              {busy ? t.sending : error ? t.retry : t.submit}
              <ArrowRight />
            </button>
          </form>
        )}
      </section>
    </main>
  );
}
