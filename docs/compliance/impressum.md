# Impressum: Prüfung und Pflege (§ 5 DDG, DSA, KI-Verordnung Art. 16 b)

Stand: 04.12.2026 · Phase 4 des Sicherheitsplans · **Entwurf, rechtlich ungeprüft**

## 1. Maßgebliche Fassung

Maßgeblich ist die Seite `/impressum` (`frontend/src/pages/LegalPages.jsx`,
`ImprintPage`). Die Angaben des Anbieters kommen aus `LEGAL_*` in der `.env`
(`GET /api/legal`, `api/legal.py`). Fehlt eine Pflichtangabe, zeigt die Seite
„Unvollständig“ und einen markierten Platzhalter. Wie bei der
Datenschutzerklärung wiederholt dieses Dokument den Text nicht. Es hält fest,
welche Angabe wo steht und was fehlt.

Das Impressum erfüllt zugleich die Angabe von Name und Anschrift des
Anbieters nach Art. 16 b KI-Verordnung. Die Gebrauchsanweisung `/ki-anleitung`
verlinkt darauf.

## 2. Pflichtangaben nach § 5 Abs. 1 DDG

| Nr. | Angabe | Quelle | Stand |
|---|---|---|---|
| 1 | Name und Anschrift der Niederlassung; bei juristischen Personen Rechtsform und vertretungsberechtigte Person | `LEGAL_OPERATOR` (mit Rechtsform), `LEGAL_STREET`, `LEGAL_ZIP_CITY`, `LEGAL_REPRESENTATIVE` | in der Testinstallation gesetzt (Prüfung 04.12.2026 ohne Werte); vor dem Betrieb Richtigkeit und Rechtsform bestätigen (B1, `konformitaet.md`) |
| 2 | Schnelle elektronische Kontaktaufnahme und unmittelbare Kommunikation, einschließlich E-Mail | `LEGAL_EMAIL`, `LEGAL_PHONE` | E-Mail und Telefon sind Pflicht. Nach dem EuGH (C-298/07) braucht es neben der E-Mail einen zweiten schnellen Weg. Seit 04.12.2026 ist `LEGAL_PHONE` Pflichtangabe (I1). |
| 3 | Zuständige Aufsichtsbehörde, wenn die Tätigkeit eine behördliche Zulassung braucht | – | voraussichtlich entfällt; prüfen (I4) |
| 4 | Register und Registernummer | `LEGAL_REGISTER` | nur bei Eintrag |
| 5 | Angaben zu reglementierten Berufen | – | entfällt |
| 6 | Umsatzsteuer-Identifikationsnummer bzw. Wirtschafts-Identifikationsnummer | `LEGAL_VAT_ID` | nur wenn vorhanden |
| 7 | Hinweis auf Abwicklung oder Liquidation | – | entfällt |

Das Impressum muss leicht erkennbar, unmittelbar erreichbar und ständig
verfügbar sein. Umgesetzt ist das über den Footer-Link auf jeder Seite.

## 3. Weitere Angaben

| Angabe | Grundlage | Stand |
|---|---|---|
| **Kontaktstelle für Behörden und für Nutzer:innen** | DSA Art. 11, 12. Die Plattform speichert Stellenanzeigen und Lebensläufe im Auftrag der Nutzer:innen und ist damit ein Hostingdienst. | umgesetzt 04.12.2026 (I2): Abschnitt „Kontaktstelle nach dem Digital Services Act“ mit E-Mail, Telefon, Sprachen Deutsch und Englisch |
| **Meldeweg für rechtswidrige Inhalte** | DSA Art. 16, 17. Ein Beispiel ist eine Stellenanzeige, die gegen das AGG verstößt (§ 11 AGG, etwa „nur bis 35 Jahre“). | fehlt (I3). Vorschlag: „Anzeige melden“ an jeder Stelle, Bearbeitung durch die Administration, Begründung an den Stellenanbieter |
| Verantwortlich für journalistisch-redaktionelle Inhalte | § 18 Abs. 2 MStV | Die Seite nennt „Verantwortlich für den Inhalt“. Pflicht ist das nur bei journalistisch-redaktionellen Inhalten, die die Plattform nicht hat. Die Angabe schadet nicht, kann aber entfallen. |
| Haftung für Stellenangebote | – | Die Seite nennt die Stellenanbieter als verantwortlich. Das ist ein Hinweis; die Haftung ergibt sich aus dem DSA (Art. 6). |
| Verbraucherstreitbeilegung | § 36 VSBG | Pflicht erst ab mehr als 10 Beschäftigten. Entfällt derzeit. |
| Link auf die OS-Plattform der EU | früher Art. 14 ODR-Verordnung | Die Verordnung ist aufgehoben, die Plattform eingestellt (2025). Kein Link nötig. Bei der rechtlichen Prüfung bestätigen. |
| Name und Anschrift des Anbieters des KI-Systems | KI-VO Art. 16 b | über das Impressum erfüllt, sobald B1 erledigt ist |

## 4. Lücken und Maßnahmen

| # | Lücke | Maßnahme | Stand |
|---|---|---|---|
| I1 | Kein zweiter schneller Kontaktweg neben der E-Mail | Entscheidung 04.12.2026: `LEGAL_PHONE` ist Pflichtangabe (`api/legal.py`); fehlt sie, zeigt die Seite einen Platzhalter und die App warnt beim Start | **umgesetzt** |
| I2 | Keine Kontaktstelle nach DSA Art. 11, 12 | Abschnitt auf `/impressum` | **umgesetzt** 04.12.2026 |
| I3 | Kein Meldeweg für rechtswidrige Stellenanzeigen (DSA Art. 16, 17) | Funktion „Anzeige melden“ mit Bearbeitung in der Administration, ähnlich `/reviews` | geplant als eigener Schritt (Entscheidung 04.12.2026) |
| I4 | Unklar, ob der Betrieb als private Arbeitsvermittlung gilt und eine Anzeige oder Erlaubnis braucht. Das ist zum Beispiel der Fall, wenn Bewerber:innen Vergütungen zahlen (§ 296 SGB III). Derzeit ist die Plattform für sie kostenlos. | bei der rechtlichen Prüfung klären (B4) | offen |
| I5 | Die `LEGAL_*`-Werte sind in der Testinstallation gesetzt (Betreiber, Anschrift, E-Mail, Telefon, USt-ID, Hosting; kein Register, keine DSB-Angabe). Ob sie für den Betrieb gelten, ist nicht bestätigt. | vor dem Betrieb bestätigen und in der `.env` des Servers eintragen (B1) | offen |

## 5. Wann die Seite geändert wird

- wenn sich Name, Anschrift, Rechtsform, Register oder Kontakt ändern (nur
  `.env`, kein Code)
- wenn Pflichtangaben hinzukommen, etwa die DSA-Kontaktstelle oder eine
  Aufsichtsbehörde (Code und dieses Dokument)
- nach der rechtlichen Prüfung (B4)
