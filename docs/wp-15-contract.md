# WP-15 · Erweiterter Adminmodus und Regel-Editor

**Geplant.** Benötigt den Personenkontakt aus [WP-12](wp-12-contract.md) und
bezieht offene Forderungen nach DP-003 und DP-006. Der bestehende einfache und
erweiterte Darstellungsmodus in `admin.html` gilt heute nur für die Darstellung.

- **Umfang.** Im Admin einen sichtbaren Wechsel zwischen **Standard** und
  **Erweitert** anbieten. **Einstellungen → Zahlungserinnerungen** und die
  automatische Regelkonfiguration stehen im erweiterten Modus zur Verfügung.
  Der Modus steuert die Darstellung. Speichern und Vorschau erfordern weiterhin
  die entsprechende serverseitige Berechtigung.
- **Regeln.** Einen wiederkehrenden Termin mit Kalendertag, Uhrzeit und
  Zeitzone festlegen. Bedingungen gruppieren und mit UND/ODER verknüpfen.
  Mindestbetrag der offenen Forderung und Dauer seit letzter bestätigter
  Zahlung sind typisierte Vergleichsfelder. Der Fall „noch nie bezahlt“ ist
  ausdrücklich auswählbar und kann das Alter der ältesten offenen Buchung
  verwenden. Optionale Regex-Bedingungen prüfen definierte lokale Felder wie
  `YYYY-MM-DD` und `HH:mm`. Ungültige Muster werden vor dem Speichern erklärt.
- **Akzeptanz.** Dieselbe gespeicherte Regel erzeugt die lesbare Beschreibung
  und das Ergebnis der Vorschau. Die Vorschau zeigt nächste Termine und pro
  vorgesehener Person den Grund für die Auswahl. Ungültige oder unvollständige
  Regeln lassen sich nicht für den geplanten Versand aktivieren. Vorschau und
  Beschreibungsanzeige lösen keine Nachricht aus.
- **Prüfung.** Verschachtelte UND/ODER-Gruppen, Gleichheit am Mindestbetrag,
  fehlende Zahlung, Zeitformat, ungültige Regex sowie Monats- und
  Zeitzonengrenzen mit fester Testzeit prüfen. Prüfen, dass der Regel-Editor im
  Standardmodus ausgeblendet ist und die Adminberechtigungen in beiden Modi
  durchgesetzt werden.

Beispiel für die automatisch erzeugte Beschreibung.

> Jeden 1. des Monats um 12:30 Uhr erinnern, wenn mindestens 10,00 € offen sind
> und die letzte bestätigte Zahlung mindestens 30 Tage zurückliegt.

Beispiel für eine zusätzliche Regex-Bedingung auf dem lokalen Kalenderdatum
`^\d{4}-\d{2}-01$`. Standardwerte für Zeitzone und Berechnung von Kalendertagen
werden als Einstellungen mit konkreten Vorschauterminen gezeigt.

**Vorschlag für das Zahlungsalter.** Seit der letzten bestätigten Tilgung eines
offenen Betrags rechnen. Eine Aufladung, die bestehende Forderungen unberührt
lässt, setzt dieses Datum nicht zurück. Diese Auslegung zusammen mit der
Verrechnungsregel aus WP-13 bestätigen.

[Heutiger Darstellungsmodus](../app/admin.html) · [Versandpaket](wp-16-contract.md)
