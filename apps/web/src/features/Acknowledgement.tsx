import { useState } from "react";

const replies = {
  de: "Vielen Dank für Ihre Meldung. Wir haben die gemeldete Störung erfasst. Ein Termin steht noch nicht fest.",
  en: "Thank you for your report. We’ve recorded the issue. A visit has yet to be scheduled.",
  tr: "Bildiriminiz için teşekkür ederiz. Sorunu kaydettik. Ziyaret tarihi henüz belirlenmedi.",
};

export function Acknowledgement() {
  const [language, choose] = useState<keyof typeof replies>("de");
  return (
    <details className="work">
      <summary>Resident acknowledgement preview</summary>
      <label>
        Reply language
        <select
          value={language}
          onChange={(event) =>
            choose(event.target.value as keyof typeof replies)
          }
        >
          <option value="de">Deutsch</option>
          <option value="en">English</option>
          <option value="tr">Türkçe</option>
        </select>
      </label>
      <p lang={language}>{replies[language]}</p>
    </details>
  );
}
