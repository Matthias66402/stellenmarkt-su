# Auftragsverarbeiter und Drittlandübermittlung (Art. 28, 44 ff. DSGVO)

Stand: 03.12.2026 · Phase 4, Schritt 2 des Sicherheitsplans · **Entwurf, rechtlich ungeprüft**

Die Liste umfasst alle Dienstleister, die im Auftrag des Betreibers
personenbezogene Daten verarbeiten. Dazu stehen die Daten, die sie erhalten,
der Verarbeitungsort und der Stand des Vertrags.

**Wichtig:**
- Angaben zu Anbietern (Ort, Speicherdauer, Zertifizierung) sind
  **Anbieterangaben, die beim Vertragsschluss zu prüfen sind**.
- Sie ändern sich, deshalb steht das Prüfdatum in der Tabelle.
- Die Konfiguration der Anwendung muss zu dieser Liste passen. Die
  Datenschutzerklärung liest sie über `/api/legal` → `ai`.

## Übersicht

| Dienstleister | Leistung | Daten | Ort | Grundlage Drittland | Vertrag (AVV) | geprüft |
|---|---|---|---|---|---|---|
| **OpenAI** (OpenAI Ireland Ltd. für Kunden im EWR; Mutter OpenAI, L.L.C., USA) | Matching-Profile, Embeddings, Begründungen, Lebenslauf- und Anschreiben-Funktionen, Zusammenfassung von Stellenanzeigen, Assistent | Lebenslauftexte pseudonymisiert, Stellentexte, Fragen an den Assistenten unverändert, Profiltexte | mit EU-Datenresidenz (`OPENAI_BASE_URL=https://eu.api.openai.com/v1`) Verarbeitung in der EU, sonst USA | Datenschutzrahmen EU–USA, falls zertifiziert, sonst Standardvertragsklauseln im DPA. Möglicher Zugriff von US-Behörden auf ein US-Unternehmen bleibt (Datenschutzerklärung Abschnitt 5). | **offen**: DPA abschließen (openai.com/policies/data-processing-addendum) | – |
| **Groq, Inc.** (USA), optional | Assistent bei Auswahl eines Groq-Modells | Fragen und Antworten. Für `admin`/`customer` nur mit `GROQ_FOR_PERSONAL_DATA=1`. | USA | Datenschutzrahmen EU–USA, falls zertifiziert, sonst Standardvertragsklauseln | **offen**: Customer DPA prüfen, Zero Data Retention einschalten, **oder Groq abschalten** (`GROQ_API_KEY` leer) | – |
| **Langfuse GmbH** (Berlin) | Protokolle der KI-Aufrufe (Qualität, Kosten, Fehler) | Ein- und Ausgaben, Personendaten maskiert, Nutzer-ID am Trace | EU-Region (`cloud.langfuse.com`) | keine Übermittlung, soweit die Unterauftragsverarbeiter in der EU verarbeiten (Liste prüfen) | **offen**: DPA (langfuse.com/security/dpa), Aufbewahrungsfrist im Projekt setzen | – |
| **Hosting** (`LEGAL_HOSTING`) | Server, Speicher, Netz | alle Daten | **offen** | **offen** | **offen** | – |
| **E-Mail-Versand** (SMTP, `services/mailer.py`) | Warnung vor der Löschung inaktiver Konten | E-Mail, Name, Text der Warnung | **offen** | **offen** | **offen** (nur nötig, wenn `INACTIVE_ACCOUNT_MONTHS` > 0) | – |
| **Ablage der Sicherungen** | zweiter Ort für Datensicherungen (`toms.md`) | verschlüsselte Sicherungen. Der Anbieter hat keinen Schlüssel. | **offen** | **offen** | **offen** | – |

## Keine Auftragsverarbeiter

| Stelle | Begründung |
|---|---|
| **Stellenanbieter** | Sie entscheiden selbst über die Verwendung der Bewerberdaten und sind eigene Verantwortliche. Ob sie mit der Plattform bei Kandidatenlisten und Personensuche **gemeinsam verantwortlich** sind (Art. 26 DSGVO), ist offen (`dsfa.md`, Abschnitt 7). Nutzungsbedingungen regeln Zweckbindung und Weitergabe. |
| **GitHub** (Code, CI, Dependabot) | Es werden keine Personendaten der Nutzer:innen verarbeitet. Das Repository enthält keine Lebensläufe und keine Datenbank. Testdaten sind synthetisch oder nur IDs (`eval/matching_labels.json`). Die CI läuft ohne Datenbankinhalt und ohne API-Keys. |
| **Schriften, Skripte** | Kommen aus dem eigenen Build, kein CDN (`endgeraetezugriff-tdddg.md`) |

## Zu prüfen je Anbieter vor Vertragsschluss

Ergebnis je Anbieter in der Tabelle oben mit Datum eintragen.

1. **Vertrag:**
   - DPA bzw. AVV mit den Pflichtinhalten nach Art. 28 Abs. 3
   - Weisungsbindung, Vertraulichkeit, TOMs, Unterauftragsverarbeiter, Unterstützung bei Betroffenenrechten, Löschung nach Vertragsende, Nachweise
2. **Unterauftragsverarbeiter:**
   - Liste und Benachrichtigung bei Änderungen
   - Orte der Verarbeitung
3. **Drittland:**
   - Zertifizierung unter dem Datenschutzrahmen EU–USA auf dataprivacyframework.gov
   - sonst Standardvertragsklauseln (Modul 2 oder 3) und eine Transfer-Folgenabschätzung
4. **Speicherdauer beim Anbieter:**
   - Für die KI-Anbieter ist das Ziel, dass keine Ein- und Ausgaben gespeichert werden (Zero Data Retention bzw. EU-Projekt ohne Speicherung).
   - Ausdrücklich festhalten, dass keine Nutzung für Training stattfindet.
5. **Region:**
   - OpenAI: Projekt mit Datenresidenz Europa anlegen (nachträglich nicht änderbar).
   - Prüfen, ob `gpt-4.1-mini`, `text-embedding-3-small` und die Assistent-Modelle dort verfügbar sind.
6. **Löschung:**
   - Langfuse: API-Key mit `traces:delete`, damit Kontolöschungen dort ankommen
7. **KI-Verordnung:**
   - Modelldokumentation der Anbieter von KI-Modellen mit allgemeinem Verwendungszweck (Art. 53) für `technische-dokumentation.md` ablegen

## Verbindung zur Konfiguration

| Einstellung | Wirkung | muss passen zu |
|---|---|---|
| `OPENAI_BASE_URL` | Region aller OpenAI-Aufrufe | Zeile OpenAI, Datenschutzerklärung Abschnitt 4/5 |
| `GROQ_API_KEY` leer | kein Groq | Zeile Groq entfällt |
| `GROQ_FOR_PERSONAL_DATA` | Groq auch für Personensuche | DPA Groq muss vorliegen |
| `LANGFUSE_*` | Protokolle an Langfuse | Zeile Langfuse |
| `LEGAL_HOSTING` | Text der Datenschutzerklärung | Zeile Hosting |
