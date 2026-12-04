# Konformitätsbewertung, Konformitätserklärung, CE-Kennzeichnung, Registrierung (Art. 43, 47–49 KI-Verordnung)

Stand: 04.12.2026 · Phase 4 des Sicherheitsplans · **Entwurf, rechtlich ungeprüft**

Diese Checkliste beschreibt die Schritte, bevor das Matching als
Hochrisiko-KI-System in Verkehr gebracht oder in Betrieb genommen wird. Die
Einstufung steht in `ki-risikoeinstufung.md` (Anhang III Nr. 4). **Nichts
davon ist bisher erfolgt.** Die Plattform läuft im Testbetrieb ohne echte
Bewerberdaten.

## 1. Reihenfolge

| # | Schritt | Grundlage | Stand |
|---|---|---|---|
| 1 | Alle Anforderungen aus Kapitel III Abschnitt 2 und Art. 17 erfüllt, Blocker aus Abschnitt 3 erledigt | Art. 8–15, 17 | offen |
| 2 | Konformitätsbewertung durch interne Kontrolle, Ergebnis dokumentiert | Art. 43 Abs. 2, Anhang VI | offen |
| 3 | EU-Konformitätserklärung ausstellen und unterschreiben | Art. 47, Anhang V | offen |
| 4 | CE-Kennzeichnung anbringen (digital) | Art. 48 | offen, erst nach Schritt 3 |
| 5 | Anbieter und System in der EU-Datenbank registrieren | Art. 49 Abs. 1, Art. 71, Anhang VIII Abschnitt A | offen |
| 6 | Inverkehrbringen bzw. Inbetriebnahme; Beobachtung und Vorfallmeldung beginnen | Art. 72, 73 | offen |

Die Schritte 3 bis 5 kommen vor dem ersten Einsatz mit echten Bewerberdaten.
Die CE-Kennzeichnung darf erst angebracht werden, wenn Bewertung und
Erklärung vorliegen.

## 2. Konformitätsbewertung durch interne Kontrolle (Anhang VI)

Für Anhang III Nr. 4 gilt das Verfahren der internen Kontrolle. Eine
notifizierte Stelle ist nicht beteiligt (Art. 43 Abs. 2). Der Anbieter prüft
selbst und hält das Ergebnis fest.

| Anhang VI | Prüfung | Nachweis | Ergebnis |
|---|---|---|---|
| Nr. 2 | Das Qualitätsmanagementsystem entspricht Art. 17. | `qualitaetsmanagement.md` | offen |
| Nr. 3 | Die technische Dokumentation belegt die Anforderungen aus Kapitel III Abschnitt 2. | `technische-dokumentation.md`, je Anforderung die Tabelle unten | offen |
| Nr. 4 | Entwurf, Entwicklung und Beobachtung nach dem Inverkehrbringen stimmen mit der technischen Dokumentation überein. | Abgleich von Code-Stand (Release-Tag), Versionen, Schwelle und Modellstand mit `technische-dokumentation.md`; `post-market-monitoring.md` | offen |

### Anforderungen aus Kapitel III Abschnitt 2

| Art. | Anforderung | Nachweis | Stand 04.12.2026 |
|---|---|---|---|
| 9 | Risikomanagement | `risikomanagement.md`, Prüfprotokoll | Entwurf; M2, M3 offen |
| 10 | Daten und Daten-Governance | `daten-governance.md` | Entwurf; D2 bis D4 offen |
| 11 | Technische Dokumentation | `technische-dokumentation.md` | Entwurf |
| 12 | Protokollierung | `ai_decision_log`, `access_log` | umgesetzt |
| 13 | Transparenz, Gebrauchsanweisung | `/ki-anleitung`, `gebrauchsanweisung-betreiber.md` | umgesetzt; Lebensdauer und Robustheit ergänzen |
| 14 | Menschliche Aufsicht | `menschliche-aufsicht.md` | umgesetzt |
| 15 | Genauigkeit, Robustheit, Cybersicherheit | Matching- und Fairness-Auswertung, Red-Team, `toms.md` | teilweise; Hosting und TOMs offen |
| 17 | Qualitätsmanagement | `qualitaetsmanagement.md` | Entwurf; Q2 bis Q5 offen |

### Protokoll der Bewertung

Je Bewertung ein Eintrag. Die Nachweise liegen unter
`docs/compliance/nachweise/<release>/` (`qualitaetsmanagement.md`
Abschnitt 5).

| Datum | Release-Tag | Geprüft von | Ergebnis | Abweichungen |
|---|---|---|---|---|
| – | – | – | noch keine Bewertung | – |

## 3. Blocker vor der Bewertung

Aus den übrigen Dokumenten. Solange einer offen ist, ist keine positive
Bewertung möglich.

| # | Blocker | Quelle |
|---|---|---|
| B1 | Angaben des Anbieters (`LEGAL_*`): Name, Anschrift, Kontakt; Impressum vollständig | `dsfa.md` offener Punkt 1, Art. 16 b |
| B2 | Vertrag mit dem Modellanbieter (Auftragsverarbeitung, Drittlandübermittlung). Dokumentation des Modellanbieters nach Art. 53 Abs. 1 b liegt vor. | `auftragsverarbeiter.md` |
| B3 | Hosting, TOMs, zweiter Ablageort für Datensicherungen und Archiv | `toms.md`, `qualitaetsmanagement.md` Q3 |
| B4 | Rechtliche Prüfung von DSFA, Einstufung, Datenschutzerklärung und dieser Unterlagen | `docs/compliance/README.md` |
| B5 | Erstes Release mit Tag, Nachweisen und Archivkopie (`release.ps1`) | `qualitaetsmanagement.md` Q2 |
| B6 | Barrierefreiheit geprüft (Art. 16 l) | `qualitaetsmanagement.md` Q5 |
| B7 | Zuständige Marktüberwachungsbehörde bekannt | `vorfallmeldung.md` |
| B8 | Geltender Wortlaut der KI-Verordnung nach dem Digital Omnibus geprüft: Stichtag, Art. 4, Registrierung | `ki-risikoeinstufung.md`, Fristen |

## 4. EU-Konformitätserklärung (Art. 47, Anhang V)

Der Anbieter stellt die Erklärung schriftlich oder elektronisch aus und
unterschreibt sie. Er hält sie 10 Jahre bereit (Art. 47 Abs. 1, Art. 18).
Sie ist in einer Sprache abzufassen, die die zuständigen Behörden leicht
verstehen. Für Deutschland heißt das: Deutsch. Mit der Erklärung übernimmt der
Anbieter die Verantwortung für die Einhaltung (Art. 47 Abs. 4).

**Entwurf** (Werte in spitzen Klammern beim Ausstellen einsetzen):

> **EU-Konformitätserklärung**
>
> 1. KI-System: Stellenmarkt-KI-Matching (Vorschläge passender
>    Bewerber:innen zu Stellen und passender Stellen zu Lebensläufen),
>    Release `<release-JJJJ-MM-TT>`, Git-Commit `<Commit>`,
>    Profil-Version `<PROFILE_VERSION>`.
> 2. Anbieter: `<LEGAL_OPERATOR>`, `<Anschrift>`.
> 3. Die alleinige Verantwortung für die Ausstellung dieser
>    Konformitätserklärung trägt der Anbieter.
> 4. Das oben beschriebene KI-System erfüllt die Anforderungen der
>    Verordnung (EU) 2024/1689 (KI-Verordnung) `<in der Fassung der Verordnung (EU) …, nach Prüfung des Amtsblatts>`.
> 5. Das KI-System verarbeitet personenbezogene Daten. Es erfüllt die
>    Verordnung (EU) 2016/679 (Datenschutz-Grundverordnung).
> 6. Harmonisierte Normen oder gemeinsame Spezifikationen: keine angewandt.
>    Die Anforderungen wurden unmittelbar umgesetzt
>    (`technische-dokumentation.md` Abschnitt 7).
> 7. Notifizierte Stelle: entfällt. Konformitätsbewertung durch interne
>    Kontrolle nach Anhang VI.
> 8. `<Ort>`, `<Datum>`. `<Name>`, `<Funktion>`, für `<LEGAL_OPERATOR>`.
>    `<Unterschrift>`

Ablage: unterschriebene Fassung im Archiv des Releases, Kopie in der
EU-Datenbank (Anhang VIII Abschnitt A Nr. 11). Bei jeder wesentlichen
Änderung (Art. 43 Abs. 4, `technische-dokumentation.md` 2f) wird neu bewertet
und eine neue Erklärung ausgestellt. Bleibt eine Änderung im Rahmen der vorab
festgelegten Änderungen, wird die Erklärung nicht neu ausgestellt.

## 5. CE-Kennzeichnung (Art. 48)

Das Matching gibt es nur digital. Deshalb gilt eine digitale
CE-Kennzeichnung. Sie muss über die Oberfläche, über die das System genutzt
wird, leicht zugänglich sein (Art. 48 Abs. 2). Ein maschinenlesbarer Code
ist auch möglich.

Vorgesehen, **erst nach unterschriebener Erklärung**:
- CE-Zeichen mit Hinweis „KI-Matching, Konformitätserklärung“ auf
  `/ki-anleitung`, Abschnitt 1
- Link im Footer neben „KI-Matching“

Eine Kennnummer einer notifizierten Stelle entfällt.

## 6. Registrierung in der EU-Datenbank (Art. 49, 71)

Vor dem Inverkehrbringen bzw. der Inbetriebnahme registriert der Anbieter
sich und das System (Art. 49 Abs. 1). Systeme nach Anhang III Nr. 4 stehen im
öffentlichen Teil der Datenbank. Einzutragen sind die Angaben nach
Anhang VIII Abschnitt A:

| Nr. | Angabe | Wert |
|---|---|---|
| 1 | Name, Anschrift, Kontakt des Anbieters | `LEGAL_*` (B1) |
| 2 | Person, die einträgt, falls nicht der Anbieter | entfällt |
| 3 | Bevollmächtigter | entfällt (Anbieter in der EU) |
| 4 | Handelsname und eindeutige Bezeichnung | Stellenmarkt-KI-Matching, Release-Tag |
| 5 | Zweckbestimmung, Bestandteile und Funktionen | `technische-dokumentation.md` Abschnitt 1, 2 |
| 6 | Kurze Beschreibung der genutzten Daten und der Funktionslogik | Profil aus Lebenslauf bzw. Stelle, Embedding, Ähnlichkeit, Schwelle, höchstens 5 Vorschläge (`technische-dokumentation.md` 2a–2d) |
| 7 | Status: in Verkehr, in Betrieb, nicht mehr in Verkehr, zurückgerufen | beim Eintragen setzen, bei Änderung nachtragen |
| 8, 9 | Bescheinigung einer notifizierten Stelle | entfällt |
| 10 | Mitgliedstaaten | Deutschland |
| 11 | Kopie der EU-Konformitätserklärung | Abschnitt 4 |
| 12 | Elektronische Gebrauchsanweisung | `/ki-anleitung` (Fassung als PDF oder Link) |
| 13 | URL für weitere Informationen | optional, z.B. öffentliche Seite der Plattform |

Die Angaben aktuell halten, besonders den Status und neue Releases mit
wesentlichen Änderungen.

## 7. Pflichten der Betreiber, die hier hineinspielen

- **Behörden und andere öffentliche Stellen als Stellenanbieter:** Sie
  registrieren die Nutzung selbst in der EU-Datenbank (Art. 49 Abs. 3,
  Art. 26 Abs. 8). Sie dürfen ein nicht registriertes System nicht nutzen.
  Außerdem machen sie vorher eine Grundrechte-Folgenabschätzung (Art. 27).
  Das gilt auch für private Stellen, die öffentliche Dienste erbringen. Die
  Plattform liefert dafür die Gebrauchsanweisung und die Angaben aus
  `dsfa.md`.
- Wer das System unter eigenem Namen anbietet oder wesentlich verändert, wird
  selbst Anbieter (Art. 25, `ki-risikoeinstufung.md`).

## 8. Offene Rechtsfragen

1. **Übergangsregel für schon betriebene Systeme** (Art. 111 Abs. 2):
   Systeme, die vor dem Stichtag in Verkehr gebracht wurden, fallen erst
   nach einer erheblichen Änderung unter die Hochrisiko-Pflichten. Darauf
   wird nicht gebaut. Profil, Schwelle und Modelle ändern sich laufend. Den
   Wortlaut nach dem Omnibus prüfen.
2. **Verfügbarkeit der EU-Datenbank** für Anbieter vor dem Stichtag prüfen.
3. **Harmonisierte Normen:** Stand von CEN-CENELEC JTC 21 vor der Bewertung
   prüfen (`qualitaetsmanagement.md` Abschnitt 6).
