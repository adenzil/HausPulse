import { useEffect, useRef, useState } from "react";
import { ArrowRight, CheckCircle2 } from "lucide-react";
import { api, Failure, type Schema } from "../api";
import { Brand } from "../main";
const copy = {
  EN: [
    "Simulated building",
    "Demo only. Use fictional details. This form is not monitored for emergencies.",
    "Fictional unit",
    "Choose a unit",
    "What stopped working?",
    "Describe one issue in 5–1000 characters.",
    "Report issue",
    "Sending…",
    "Report received",
    "No contractor has been contacted.",
    "Report another issue",
    "Check the invitation and form.",
    "Connection failed. Retry.",
    "Retry",
  ],
  DE: [
    "Simuliertes Gebäude",
    "Nur Demo. Bitte nur erfundene Angaben. Nicht für Notfälle.",
    "Fiktive Wohnung",
    "Wohnung wählen",
    "Was funktioniert nicht?",
    "Ein Problem in 5–1000 Zeichen.",
    "Problem melden",
    "Wird gesendet…",
    "Meldung erhalten",
    "Kein Handwerker wurde kontaktiert.",
    "Weiteres Problem melden",
    "Einladung und Angaben prüfen.",
    "Verbindung fehlgeschlagen.",
    "Erneut versuchen",
  ],
  TR: [
    "Simülasyon binası",
    "Sadece demo. Hayali bilgiler kullanın. Acil durumlar için takip edilmez.",
    "Hayali daire",
    "Daire seçin",
    "Ne çalışmıyor?",
    "Tek sorun yazın (5–1000 karakter).",
    "Sorunu bildir",
    "Gönderiliyor…",
    "Bildirim alındı",
    "Hiçbir yükleniciyle iletişime geçilmedi.",
    "Başka sorun bildir",
    "Daveti ve bilgileri kontrol edin.",
    "Bağlantı hatası.",
    "Tekrar dene",
  ],
};
const invite = new URLSearchParams(location.hash.slice(1)).get("invite");
if (invite) history.replaceState(null, "", location.pathname);
export function Intake() {
  const [lang, setLang] = useState<keyof typeof copy>("EN"),
    t = copy[lang];
  const [building, set] = useState<Schema["Building"]>(),
    [text, write] = useState(""),
    [unitCode, choose] = useState(""),
    [busy, wait] = useState(false),
    [receipt, done] = useState(""),
    [error, fail] = useState(0);
  const receiptRef = useRef<HTMLDivElement>(null);
  useEffect(() => {
    if (receipt) receiptRef.current?.focus();
  }, [receipt]);
  const key = useRef(crypto.randomUUID()),
    note = useRef<HTMLParagraphElement>(null);
  function failed(e: unknown) {
    fail(e instanceof Failure && e.status < 500 ? 11 : 12);
    requestAnimationFrame(() => note.current?.focus());
  }
  async function load() {
    fail(0);
    try {
      set(await api("intake/context", { invite }));
    } catch (e) {
      failed(e);
    }
  }
  useEffect(() => {
    void load();
  }, []);
  function edit() {
    key.current = crypto.randomUUID();
    fail(0);
  }
  const count = Array.from(text).length;
  return (
    <main className="center" lang={lang.toLowerCase()}>
      <section className="intake">
        <div className="row">
          <Brand />
          <select
            aria-label="Language"
            value={lang}
            onChange={(e) => setLang(e.target.value as keyof typeof copy)}
          >
            {Object.keys(copy).map((l) => (
              <option key={l}>{l}</option>
            ))}
          </select>
        </div>
        {building && (
          <>
            <h2>{building.name}</h2>
            <small>{t[0]}</small>
          </>
        )}
        {error > 0 && (
          <p role="alert" tabIndex={-1} ref={note}>
            {t[error]}
          </p>
        )}
        {!building ? (
          error > 0 && <button onClick={load}>{t[13]}</button>
        ) : receipt ? (
          <div ref={receiptRef} tabIndex={-1} role="status">
            <CheckCircle2 />
            <h2>{t[8]}</h2>
            <code>#{receipt.slice(0, 10)}</code>
            <p>{t[9]}</p>
            <button
              onClick={() => {
                edit();
                done("");
                write("");
                choose("");
              }}
            >
              {t[10]}
            </button>
          </div>
        ) : (
          <form
            onSubmit={async (e) => {
              e.preventDefault();
              wait(true);
              fail(0);
              try {
                done(
                  (
                    await api<Schema["Receipt"]>(
                      "reports",
                      { invite, text, unitCode },
                      { "Idempotency-Key": key.current },
                    )
                  ).receipt,
                );
              } catch (e) {
                failed(e);
              } finally {
                wait(false);
              }
            }}
          >
            <p className="notice">
              {t[1]}{" "}
              {building.hosted &&
                {
                  EN: "Your issue description may be sent to Voyage AI for matching. Omit personal details.",
                  DE: "Für den Abgleich kann der Meldungstext an Voyage AI gehen. Keine persönlichen Angaben.",
                  TR: "Eşleştirme için açıklamanız Voyage AI’a gönderilebilir. Kişisel bilgi girmeyin.",
                }[lang]}
            </p>
            <label>
              {t[2]}
              <select
                required
                disabled={busy}
                value={unitCode}
                onChange={(e) => {
                  edit();
                  choose(e.target.value);
                }}
              >
                <option value="">{t[3]}</option>
                {building.unitCodes.map((u) => (
                  <option key={u}>{u}</option>
                ))}
              </select>
            </label>
            <label>
              {t[4]}
              <textarea
                required
                disabled={busy}
                value={text}
                onChange={(e) => {
                  edit();
                  write(Array.from(e.target.value).slice(0, 1000).join(""));
                }}
              />
            </label>
            <div className="row">
              <small>{t[5]}</small>
              <small>{count}/1000</small>
            </div>
            <button
              disabled={busy || !unitCode || Array.from(text.trim()).length < 5}
            >
              {t[busy ? 7 : error ? 13 : 6]}
              <ArrowRight />
            </button>
          </form>
        )}
      </section>
    </main>
  );
}
