# WP-12 · Personenstammdaten und Zahlungskontakt

**Geplant.** Grundlage sind DP-002 und DP-009 sowie die Navigation aus
[WP-08](wp-08-contract.md). Bearbeitung kann unabhängig von Guthaben und Versand
beginnen.

Die heutige Admin-Ansicht **Namen** erhält mit **Verwaltung → Stammdaten**
eine eigene Seite. Eine Personenliste mit Suche, Statusfilter und direkt
anwählbarem Detail bündelt die tägliche Verwaltung.

- **Umfang.** Name, Aktiv-/Archivstatus und optionale E-Mail-Adresse für
  Zahlungsbenachrichtigungen verwalten. Im Detail sind offene Forderungen und
  letzte bestätigte Zahlung sichtbar. Guthaben und Versandstatus kommen hinzu,
  sobald die zugehörigen Funktionen bereitstehen. Für Versandarten und Pause
  pro Person ist ein klar beschrifteter Platz vorgesehen.
- **Akzeptanz.** Eine Person lässt sich bei Namensgleichheit eindeutig finden.
  Umbenennen oder Archivieren erhält Personen-ID und frühere Buchungen. Leere
  Adressen sind zulässig, ungültige Eingaben bleiben im Formular und werden
  serverseitig abgelehnt. Kontaktadressen sind in berechtigten Adminansichten
  und den ausdrücklich vorgesehenen Ausgaben verfügbar.
- **Prüfung.** Admin-Abläufe für Anlegen, Suchen, Ändern, Archivieren und
  Wiederfinden in alten Buchungen testen. Mitglieds- und Kassenansichten auf
  den vorgesehenen sichtbaren Datenumfang prüfen. Bestehende Datensätze ohne
  Kontaktadresse starten nach der Migration wie bisher verwendbar.
- **Entscheidung.** Festlegen, ob die Adresse später auch Auflade- und
  Zahlungsbelege erhalten soll. WP-16 regelt die Aktivierung von Erinnerungen.

[Adminansicht](../app/admin.html) · [Personenrouten](../app/legacy_main.py) · [Datenschema](../app/db/schema.py)
