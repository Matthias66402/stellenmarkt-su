# Schwerwiegende Vorfälle und Datenschutzverletzungen (Art. 20, 73 KI-Verordnung; Art. 33, 34 DSGVO)

Stand: 03.12.2026 · Phase 4, Schritt 7 des Sicherheitsplans · **Entwurf, rechtlich ungeprüft**

Das Dokument beschreibt das Vorgehen in zwei Fällen:
1. Das Matching verursacht einen schwerwiegenden Vorfall (KI-Verordnung).
2. Personenbezogene Daten sind betroffen (DSGVO).

Beides kann zusammenfallen, zum Beispiel wenn durch einen Fehler Lebensläufe
für Unbefugte sichtbar werden. Dann gelten beide Fristen.

Die Pflichten der KI-Verordnung für das Hochrisiko-System gelten ab dem
02.12.2027 (`ki-risikoeinstufung.md`). Die Pflichten der DSGVO gelten schon
jetzt.

## 1. Was ein schwerwiegender Vorfall ist

**Art. 3 Nr. 49:** Ein Vorfall oder eine Fehlfunktion, die direkt oder indirekt
zu einer dieser Folgen führt:
- a) Tod oder schwere Gesundheitsschädigung einer Person
- b) schwere und unumkehrbare Störung kritischer Infrastruktur
- c) **Verstoß gegen Pflichten aus Unionsrecht, das die Grundrechte schützt**
- d) schwerer Schaden an Eigentum oder Umwelt

Für das Matching ist vor allem c) denkbar. Beispiele:

| Beispiel | Vorfall? |
|---|---|
| Das Matching benachteiligt Personen nachweisbar wegen eines geschützten Merkmals, etwa über Berufsbezeichnung, Sprache oder Herkunft, und das wirkt sich auf Vorschläge an Stellenanbieter aus (Art. 21 GRCh, AGG) | ja, wenn ein ursächlicher Zusammenhang besteht |
| Kandidatenlisten zeigen Personen ohne Einwilligung in die Sichtbarkeit oder Stellenanbietern fremder Stellen (Art. 8 GRCh, DSGVO) | ja, zugleich Datenschutzverletzung |
| Eingeschleuste Anweisungen in Lebensläufen verändern Vorschläge für viele Stellen | prüfen: ja, wenn Personen dadurch benachteiligt wurden |
| Einzelner unpassender Vorschlag, den der Stellenanbieter erkennt | nein: bekannte Grenze, Prüfantrag bzw. Beobachtung |
| Ausfall des Matchings | nein, solange keine falschen Ausgaben entstehen |

**Weitverbreiteter Verstoß** (Art. 3 Nr. 61): Er betrifft Interessen von
Personen in mindestens zwei Mitgliedstaaten außer dem des Anbieters. Dafür gelten
kürzere Fristen. Solange die Plattform nur in Deutschland angeboten wird, ist
das unwahrscheinlich.

## 2. Ablauf

| Schritt | Was | Wer |
|---|---|---|
| 1. Erkennen | Quellen: Prüfanträge, Meldungen von Stellenanbietern (Art. 26 Abs. 5), `monitoring_report.py`, Pflichtprüfungen, Langfuse und Logs | Administration |
| 2. Eindämmen | `MATCHING_PAUSED=1`, `docker compose up -d app` (`menschliche-aufsicht.md` Abschnitt 3). Bei Datenabfluss zusätzlich: betroffene Konten sperren, Schlüssel und Passwörter wechseln (`toms.md`). | Administration |
| 3. Sichern | Protokolle, Datenbankstand und Modellstand festhalten. **Vor der Meldung das System nicht so verändern, dass die Ursache nicht mehr zu ermitteln ist** (Art. 73 Abs. 6). Also Profile nicht neu berechnen und Protokolle nicht löschen. Bei Bedarf den Löschlauf aussetzen (`RETENTION_JOB=0`). | Entwicklung |
| 4. Bewerten | Liegt ein schwerwiegender Vorfall nach Abschnitt 1 vor? Gibt es einen ursächlichen Zusammenhang oder ist einer hinreichend wahrscheinlich? Sind personenbezogene Daten betroffen (Abschnitt 4)? Ergebnis mit Datum und Uhrzeit festhalten: **Ab Kenntnis laufen die Fristen.** | Anbieter, Datenschutzbeauftragte:r |
| 5. Melden | nach Abschnitt 3 und 4 | Anbieter |
| 6. Informieren | Betreiber (Stellenanbieter) über den Vorfall und die Korrekturmaßnahme (Art. 20 Abs. 1). Bei hohem Risiko auch die betroffenen Personen (DSGVO Art. 34). | Anbieter |
| 7. Beheben | Ursache beseitigen, Pflichtprüfungen wiederholen, bei Bedarf `PROFILE_VERSION` erhöhen und neu berechnen. Danach `MATCHING_PAUSED=0`. | Entwicklung |
| 8. Nachbereiten | Eintrag im Vorfallregister (Abschnitt 5), Risikoregister und Maßnahmen in `risikomanagement.md`, bei Bedarf neuer Red-Team- oder Fairness-Fall | Anbieter |

**Korrekturmaßnahmen nach Art. 20:**
- Entspricht das System nicht mehr den Anforderungen, muss der Anbieter es
  sofort in Ordnung bringen, vom Markt nehmen oder deaktivieren.
- Er informiert die Betreiber.
- Geht vom System ein Risiko für Grundrechte aus (Art. 79 Abs. 1), informiert er
  auch die Marktüberwachungsbehörde.

## 3. Meldung nach Art. 73 KI-Verordnung

**Empfänger:** die Marktüberwachungsbehörde des Mitgliedstaats, in dem der
Vorfall eingetreten ist. Für Deutschland ist das voraussichtlich die
Bundesnetzagentur. Das ist im Durchführungsgesetz zur KI-Verordnung zu prüfen,
bevor die Pflichten gelten.

| Fall | Frist ab Kenntnis |
|---|---|
| allgemein | unverzüglich, sobald ein ursächlicher Zusammenhang festgestellt oder hinreichend wahrscheinlich ist, **spätestens 15 Tage** |
| weitverbreiteter Verstoß oder Fall b) (kritische Infrastruktur) | **spätestens 2 Tage** |
| Tod einer Person | **spätestens 10 Tage** |

- Eine erste, unvollständige Meldung ist erlaubt. Die Ergänzung folgt
  (Abs. 5).
- Danach untersucht der Anbieter den Vorfall unverzüglich und arbeitet mit der
  Behörde zusammen (Abs. 6).
- Die Kommission soll Leitlinien und eine Vorlage für die Meldung bereitstellen.
  Vor dem Stichtag ist zu prüfen, ob es sie gibt.

**Inhalt der Meldung:**
- System: Name und Version, `PROFILE_VERSION`, Modellstand, Commit
- Zeitpunkt des Vorfalls und der Kenntnis
- Beschreibung
- betroffene Personen und Stellenanbieter, Zahl
- Ursache, soweit bekannt
- ergriffene Maßnahmen: Anhalten, Information der Betreiber
- Kontakt

## 4. Datenschutzverletzung nach Art. 33, 34 DSGVO

**Wann:** Personenbezogene Daten wurden unbefugt offengelegt, verändert, gingen
verloren oder wurden zerstört.

| Pflicht | Empfänger | Frist |
|---|---|---|
| Meldung, außer wenn voraussichtlich kein Risiko besteht (Art. 33) | zuständige Datenschutzaufsicht (Bundesland des Sitzes, offen bis `LEGAL_*` gesetzt ist) | **72 Stunden** ab Kenntnis |
| Benachrichtigung bei voraussichtlich hohem Risiko (Art. 34) | betroffene Personen | unverzüglich |
| Dokumentation jeder Verletzung, auch ohne Meldung (Art. 33 Abs. 5) | Vorfallregister (Abschnitt 5) | – |

- **Auftragsverarbeiter** wie OpenAI, Langfuse und Hosting melden Verletzungen
  bei sich nach ihrem Vertrag (`auftragsverarbeiter.md`). Die Frist beginnt,
  sobald die Plattform davon erfährt.
- **Stellenanbieter** sind für eigene Verarbeitungen selbst verantwortlich. Die
  gemeinsame Verantwortung ist offen (`dsfa.md`). Sind ihre Daten betroffen,
  werden sie informiert.

**Beispiele:**
- Ein Fehler in der Sichtbarkeitsprüfung zeigt Lebensläufe ohne Einwilligung.
- Der Server wird übernommen.
- Ein Backup gerät an Unbefugte. Es ist verschlüsselt, das Risiko hängt am
  Schlüssel.
- Ein KI-Anbieter meldet einen Abfluss.

## 4a. Verdacht auf schwere Straftaten (Art. 18 DSA)

Erfährt der Anbieter, etwa über eine Meldung auf `/reports`
(`impressum.md` Abschnitt 4a), von Hinweisen auf eine Straftat, die Leben
oder Sicherheit von Personen bedroht, informiert er unverzüglich die
Strafverfolgungsbehörden. Ein Beispiel wäre eine Stellenanzeige als Köder
für Menschenhandel. Zuständig ist die Behörde des betroffenen Mitgliedstaats,
sonst die am Sitz des Anbieters. Der Fall kommt ins Vorfallregister.

## 5. Vorfallregister

Jeder Vorfall wird mit diesen Angaben festgehalten, auch wenn er nicht
meldepflichtig ist:
- Nummer, Datum der Kenntnis
- Beschreibung, betroffene Daten und Personen
- Bewertung nach KI-Verordnung und DSGVO mit Begründung
- Meldungen (wann, an wen, Aktenzeichen)
- Maßnahmen, Datum der Wiederaufnahme

Das Register liegt außerhalb des Repositorys, weil es personenbezogene
Angaben enthalten kann. Ein Speicherort ist festzulegen.

| Nr. | Kenntnis | Kurzbeschreibung | KI-VO | DSGVO | Maßnahmen | erledigt |
|---|---|---|---|---|---|---|
| – | – | bisher kein Vorfall | – | – | – | – |

## 6. Offene Punkte

1. **Zuständige Behörden** eintragen: Marktüberwachung und
   Datenschutzaufsicht.
2. **Rollen besetzen:** Ansprechperson für Vorfälle und Vertretung,
   Datenschutzbeauftragte:r (`dsfa.md`, offener Punkt 1).
3. **Speicherort des Vorfallregisters** festlegen.
4. **Meldewege der Stellenanbieter:** In der Anleitung steht nur die Adresse im
   Impressum. Eine eigene Adresse oder ein Formular wäre besser.
5. **Übung:** den Ablauf einmal durchspielen, etwa mit dem Szenario „Lebensläufe
   ohne Einwilligung sichtbar“, und die Zeit bis zum Anhalten messen.
