# Gebrauchsanweisung für Betreiber (Art. 13 KI-Verordnung)

Stand: 03.12.2026 · Phase 4, Schritt 6 des Sicherheitsplans · **Entwurf, rechtlich ungeprüft**

Die Gebrauchsanweisung selbst ist die Seite **`/ki-anleitung`** in der App
(`frontend/src/pages/OperatorInstructionsPage.jsx`). Sie ist für die Betreiber,
also die Stellenanbieter, die maßgebliche Fassung.

**Kennzahlen:** Die Seite holt sie live aus `/api/legal` → `matching`
(`services/operator_instructions.matching_facts`):
- Schwelle
- Höchstzahl der Vorschläge
- Profil-Version und Modelle
- ob das Matching angehalten ist

**Bestätigung:** Stellenanbieter bestätigen die Anleitung einmal je
`INSTRUCTIONS_VERSION`. Vorher liefert die App ihnen keine Ausgaben des
Matchings (`matching_allowed`). Seit Version 3 nur mit bestandenem Selbsttest
(Abschnitt 8 der Seite, alle 5 Fragen richtig, vom Server geprüft) und der
Bestätigung, dass die prüfenden Personen die Anleitung kennen, Fachkenntnis
haben und vom Vorschlag abweichen dürfen (`ki-kompetenz.md` S1).

Dieses Dokument prüft die Seite gegen die Pflichtangaben aus Art. 13 Abs. 3. Es
hält außerdem fest, wann die Seite geändert werden muss.

## 1. Versionen

| Version | Datum | Änderung |
|---|---|---|
| 1 | 02.12.2026 | Erste Fassung (Phase 2, Schritt 5): Zweck, Funktionsweise, Prozentwerte, Grenzen, Pflichten, Transparenz |
| 2 | 03.12.2026 | Profil-Version 4: Sprachen zählen nicht, Berufsbezeichnungen ohne Geschlecht. Schwelle 0,75, neue Kennzahlen der Testdaten, Fairness-Prüfung, Anbieter und Kontakt, Protokolle für Betreiber, Abschnitt 7 (Anhalten, Wartung, Änderungen). Alle Stellenanbieter müssen neu bestätigen. |
| 3 | 04.12.2026 | Abschnitt 8 Selbsttest (5 Fragen aus `ki-kompetenz.md`, Fragen und Lösungen in `services/operator_instructions.py` `SELF_TEST`). Bestätigung nur mit bestandenem Selbsttest und zweiter Erklärung zu den prüfenden Personen (KI-Verordnung Art. 4, 26 Abs. 2). Antworten werden nicht gespeichert. Alle Stellenanbieter müssen neu bestätigen. |

## 2. Pflichtangaben nach Art. 13 Abs. 3

| Angabe | Wo auf der Seite | Stand |
|---|---|---|
| a) Name und Kontakt des Anbieters | Abschnitt 1, Link zum Impressum | Das Impressum ist erst vollständig, wenn die `LEGAL_*`-Werte gesetzt sind (`dsfa.md`, offener Punkt 1) |
| b i) Zweckbestimmung | Abschnitt 1: Vorauswahl-Hilfe, keine Bewertung von Personen | erfüllt |
| b ii) Genauigkeit mit Kennzahlen, Robustheit, Cybersicherheit | Abschnitt 3: Wertebereiche und Treffer bei der Schwelle (51/52, 1/334). Abschnitt 4: Fairness-Prüfung | Robustheit gegen eingeschleuste Anweisungen und Cybersicherheit sind nicht genannt. Vorschlag: einen Satz zum Schutz gegen Anweisungen in Lebensläufen ergänzen. |
| b iii) Bekannte Umstände, die zu Risiken führen | Abschnitt 4: knappe Lebensläufe, Quereinstieg, verwandte Berufe, Bild-PDFs, andere Sprachen, zugeschnittene Lebensläufe, Sprachen zählen nicht. Abschnitt 5: Missbrauch durch Filtern nach Merkmalen | erfüllt |
| b iv) Technische Mittel zur Erklärung der Ausgabe | Abschnitt 2, Punkt 4: „Warum passt das?“ | erfüllt |
| b v) Leistung für bestimmte Personengruppen | Abschnitt 4: Fairness-Prüfung mit geschützten Merkmalen und Ersatzmerkmalen, Grenzen der Testdaten | erfüllt. Noch offen: nicht deutschsprachige Lebensläufe, Ausbildungsstellen (`risikomanagement.md` M3) |
| b vi) Anforderungen an Eingabedaten | Abschnitt 4: Text-PDF statt Bild, deutschsprachig, Profil muss fertig sein | Für die Stellenanzeigen selbst fehlt ein Hinweis. Vorschlag: „Beschreibe Aufgaben und Anforderungen fachlich; Angaben zu Alter oder Geschlecht gehören nicht in die Anzeige.“ |
| b vii) Hilfe zur Auslegung der Ausgabe | Abschnitt 3: Textähnlichkeit statt Eignung, Bereiche überlappen, kleine Unterschiede bedeutungslos, nicht gelistet heißt nicht abgelehnt | erfüllt |
| c) Vorab festgelegte Änderungen | Abschnitt 7: Profil, Schwelle oder Modell werden neu geprüft, die Anleitung neu bestätigt. Einzelheiten in `technische-dokumentation.md` 2f | erfüllt |
| d) Maßnahmen der menschlichen Aufsicht | Abschnitt 5 (Pflichten), Abschnitt 7 (Anhalten), Hinweise an jeder Liste | erfüllt, siehe `menschliche-aufsicht.md` |
| e) Rechenleistung, Lebensdauer, Wartung | Abschnitt 7: läuft auf den Servern des Anbieters, Modellstand wird überwacht | Die Lebensdauer ist nicht genannt. Sie hängt an der Verfügbarkeit des OpenAI-Modells; dafür gibt es noch keine Zusage. |
| f) Protokolle | Abschnitt 6: was protokolliert wird, Dauer, Auszug auf Anfrage | erfüllt |

## 3. Wann die Seite geändert werden muss

In diesen Fällen die Seite anpassen, `INSTRUCTIONS_VERSION` erhöhen, `STAND`
in der Seite setzen und Abschnitt 1 dieses Dokuments ergänzen:
- **Änderungen nach `technische-dokumentation.md` 2f**, die Bedeutung, Genauigkeit
  oder Grenzen des Werts ändern: Profil-Version, Schwelle, Modell, Embedding.
- **neue Kennzahlen aus `eval_matching.py`.** Die Wertebereiche in Abschnitt 3
  stehen fest im Text. Die Schwelle kommt live aus `/api/legal`.
- **neue bekannte Fehlerquellen**, etwa aus Anträgen auf menschliche Prüfung
  oder der monatlichen Auswertung (`risikomanagement.md` Abschnitt 1).
- **neue Funktionen**, die Ausgaben des Matchings an Stellenanbieter geben.

Nur sprachliche Änderungen ohne neuen Inhalt brauchen keine neue Bestätigung.

## 4. Offene Punkte

1. Robustheit und Cybersicherheit kurz nennen (Zeile b ii).
2. Hinweis zu Inhalt und Form der Stellenanzeigen (Zeile b vi).
3. Lebensdauer bzw. Abhängigkeit vom Modell des Anbieters (Zeile e).
4. Ergebnis von `risikomanagement.md` M3 (fremdsprachige Lebensläufe,
   Ausbildungsstellen) aufnehmen.
5. Barrierefreiheit der Seite prüfen (Art. 13 Abs. 2 verlangt „zugänglich und
   verständlich“).
6. Juristische Prüfung des Textes.
