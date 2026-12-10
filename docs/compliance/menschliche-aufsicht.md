# Menschliche Aufsicht (Art. 14 KI-Verordnung)

Stand: 03.12.2026 · Phase 4, Schritt 6 des Sicherheitsplans · **Entwurf, rechtlich ungeprüft**

Art. 14 verlangt, dass Menschen das Hochrisiko-System Matching wirksam
beaufsichtigen können. Die Maßnahmen sind:
- **in das System eingebaut** (Abs. 3 a), also Sache des Anbieters, oder
- **vom Anbieter festgelegt und vom Betreiber umzusetzen** (Abs. 3 b).

Betreiber sind die Stellenanbieter. Ihre Pflichten nach Art. 26 Abs. 2 stehen in
der Gebrauchsanweisung (`gebrauchsanweisung-betreiber.md`).

## 1. Wer beaufsichtigt

| Rolle | Wer | Aufgabe |
|---|---|---|
| Betreiber | Person beim Stellenanbieter mit Fachkenntnis der Stelle und Befugnis, vom Vorschlag abzuweichen | prüft jeden Vorschlag selbst, entscheidet über Kontakt, Einladung, Absage |
| Anbieter, Administration | Rolle `admin` | bearbeitet Anträge auf menschliche Prüfung mit festem Ergebnis (Einschätzung bestätigt / trifft nicht zu / Fehler im System) und Begründung, wertet Protokolle aus, hält das Matching bei Fehlern an |
| Anbieter, Entwicklung | wer Profil, Schwelle oder Modelle ändert | Pflichtprüfungen vor jedem Release (`risikomanagement.md` Abschnitt 1) |
| Betroffene | Stellensuchende | sehen „Wer hat dich gesehen?“ mit Begründung und können eine menschliche Prüfung anfordern |

## 2. Anforderungen aus Art. 14 Abs. 4

| Fähigkeit der aufsichtführenden Person | Maßnahme | Art | Code, Ort |
|---|---|---|---|
| a) Fähigkeiten und Grenzen verstehen, Betrieb überwachen, Fehler und Auffälligkeiten erkennen | Gebrauchsanweisung mit Bestätigung je Version; Wertebereiche und bekannte Fehlerquellen; „Warum passt das?“ zeigt Passt/Fehlt. Beim Anbieter: KI-Protokoll, Langfuse, Modellstand-Prüfung | eingebaut + Betreiber | `/ki-anleitung`, `services/operator_instructions.py`, `/ai-logs`, `services/model_versions.py` |
| b) Automatisierungsgläubigkeit kennen | Hinweis an jeder Kandidatenliste („kein Urteil über die Eignung“); Anleitung: nicht nur nach dem Wert sortieren; höchstens 5 Vorschläge, keine Gesamtrangliste | eingebaut | `MatchDisclaimer.jsx`, `api/jobs.py` |
| c) Ausgabe richtig deuten | Wert als Textähnlichkeit erklärt; Begründung aus beiden Profilen; Wertebereiche der Testdaten | eingebaut | `/ki-anleitung` Abschnitt 3, `services/match_explanation_service.py` |
| d) Ausgabe nicht nutzen, übergehen oder rückgängig machen | Das System entscheidet nichts. Keine automatische Absage, keine Weitergabe von Listen, keine Sortierung von Bewerbungen. Der Stellenanbieter kann jederzeit ohne Matching arbeiten. | eingebaut + Betreiber | – |
| e) Eingreifen, System anhalten | **`MATCHING_PAUSED=1`** hält alle Ausgaben des Matchings für alle außer Admins an: Vorschläge, Trefferzahlen, Einzelwerte, Begründungen, „Passt zu dir“, Personensuche im Assistenten. Danach ist das System in einem sicheren Zustand: Stellen und Lebensläufe bleiben nutzbar, Profile und Protokolle bleiben erhalten. | eingebaut (Anbieter) | `services/operator_instructions.matching_paused`, `.env.example` |

Abs. 5 (Bestätigung durch zwei Personen) gilt nur für biometrische
Identifizierung und ist hier nicht anwendbar.

## 3. Matching anhalten

**Wann:**
- Eine Pflichtprüfung scheitert bei einem System, das schon in Betrieb ist.
- Es gibt einen Verdacht auf Benachteiligung, etwa aus einem Antrag auf
  menschliche Prüfung oder einer Meldung eines Stellenanbieters.
- Der Modellstand hat sich geändert und eine Prüfung schlägt fehl.
- Es gibt einen schwerwiegenden Vorfall (Art. 73, `vorfallmeldung.md`).

**Wie:**
1. In `.env` `MATCHING_PAUSED=1` setzen.
2. `docker compose up -d app` ausführen. Geprüft am 03.12.2026: Stellenanbieter
   sehen keine Kandidaten und keine Trefferzahlen, die Begründung antwortet mit
   503. Bewerber sehen keine passenden Stellen. Admins sehen alles weiter.
3. Die Anleitung zeigt einen Hinweis. Die Stellenseite zeigt „Das Matching ist
   vorübergehend angehalten“.
4. Ursache beheben und die Pflichtprüfungen wiederholen. Danach
   `MATCHING_PAUSED=0` setzen und den Vorgang im Prüfprotokoll von
   `risikomanagement.md` eintragen.
5. Betreiber informieren (Art. 20 Abs. 1). Ist der Vorfall schwerwiegend:
   `vorfallmeldung.md`.

## 4. Maßnahmen, die der Betreiber umsetzen muss (Abs. 3 b)

Diese Pflichten nennt die Anleitung in Abschnitt 5. Bestätigt werden sie mit der
Checkbox vor der ersten Nutzung.
- Jeder Vorschlag wird von einer fachkundigen, befugten Person geprüft, und zwar
  anhand von Lebenslauf und Begründung.
- Es wird nicht allein nach Wert oder Reihenfolge entschieden.
- Die Vorschläge werden nur für die jeweilige Stelle genutzt. Gefiltert wird
  nicht nach geschützten Merkmalen.
- Auffällige Vorschläge werden gemeldet. Bei Verdacht auf Benachteiligung wird
  das Matching bis zur Antwort nicht weiter genutzt.
- Die Beschäftigtenvertretung wird vor der Nutzung informiert (Art. 26 Abs. 7).
- Die Kompetenz der eingesetzten Personen sichern (Art. 4, Art. 26 Abs. 2).
  Lernziele, Beispiele und Selbsttest stehen in `ki-kompetenz.md` Abschnitt 3.

## 5. Grenzen und offene Punkte

1. **Kein Schalter für einzelne Stellenanbieter.** Ein Stellenanbieter kann das
   Matching nur durch Nichtnutzung umgehen. Trefferzahlen in der Stellenliste
   sieht er trotzdem. Vorschlag: eine Einstellung „Matching für mein
   Unternehmen ausschalten“, wenn Kunden das verlangen.
2. **Anhalten braucht einen Neustart** des App-Containers (Umgebungsvariable).
   Für den Testbetrieb reicht das. Für den Betrieb wäre ein Schalter auf der
   Admin-Oberfläche mit Protokolleintrag besser (siehe auch `toms.md`:
   Änderungen der Admins werden nicht protokolliert).
3. **Personensuche im Assistenten nur mit geprüften Modellen** (umgesetzt
   03.12.2026): `search_resumes` gibt es nur mit den Modellen in
   `PERSON_SEARCH_MODELS` (`services/assistant_service.py`, derzeit
   `gpt-4.1-mini`, geprüft mit `eval/run_red_team.py`). Mit anderen Modellen
   verweist der Assistent auf das geprüfte Modell. Live geprüft mit
   `gpt-4o-mini` und `gpt-5-mini`: keine Personendaten, Hinweis auf das Modell.
   Die Stellensuche funktioniert weiter. Ein weiteres Modell kommt erst nach
   einem Red-Team-Lauf in die Liste.
4. **Auffälligkeiten erkennen Betreiber nur einzeln.** Statistiken über ihre
   Vorschläge sehen sie nicht. Die Auswertung macht der Anbieter monatlich
   (`risikomanagement.md` M4, `post-market-monitoring.md`, `monitoring_report.py`).
5. **Wirksamkeit der Hinweise** misst `monitoring_report.py` nur indirekt:
   ob Begründung oder Profil geöffnet wurden (`risikomanagement.md` K4, M4).
