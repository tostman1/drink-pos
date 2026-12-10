# WP-13 · Guthabenkonto pro Person

**Geplant.** Erweitert die Abläufe von DP-002, DP-003, DP-006 und DP-013.
Liefert die Grundlage für [SumUp-Selbstaufladung](wp-14-contract.md).

- **Umfang.** Guthaben pro Person mit nachvollziehbaren Aufladungen,
  Verrechnungen, Korrekturen und Belegen führen. Der Kontostand ergibt sich aus
  den Buchungen. Aufladung, offener Posten und tatsächlich konsumierter Artikel
  sind im Kassenabschluss und in Auswertungen eindeutig erkennbar. Als erste
  vollständige Variante eignet sich eine berechtigte Baraufladung in der Kassa.
- **Vorschlag für die Verrechnung.** Bei aktivem Guthabenkonto gehen neue
  berechtigte Getränkebuchungen zuerst vom Guthaben ab. Ein ungedeckter Teil
  bleibt als offene Forderung stehen. Bereits bestehende Forderungen werden bei
  einer Aufladung nur durch einen ausdrücklichen Verrechnungsschritt ausgeglichen.
  Der Betreiber entscheidet über diese Regeln sowie die Behandlung von Runden,
  Korrekturen, Erstattungen und Restguthaben beim Archivieren.
- **Akzeptanz.** 20 EUR Aufladung und ein Getränk um 3 EUR ergeben 17 EUR
  Guthaben. Eine wiederholte Übermittlung bucht den Vorgang einmal. Bei zwei
  parallelen Buchungen greift der Guthabenstand für beide konsistent. Ein
  Buchungsfehler hinterlässt weder halbe Forderungen noch halbe Guthabenbewegungen.
  Ein bereits verbrauchtes Guthaben kann bei einer Rückabwicklung einen
  nachvollziehbaren Klärungsfall erzeugen.
- **Prüfung.** Beträge in Cent serverseitig abstimmen. Migration von Personen
  mit offenen Posten prüfen. Offline vorgemerkte gewöhnliche Buchungen erst
  beim bestätigten Servervorgang mit Guthaben verrechnen und die Warteschlange
  als solche anzeigen. Wiederholung, parallele Verarbeitung, Korrektur,
  Bericht/Export und Wiederherstellung mit isolierter SQLite-Kopie testen.

[Kassen- und Buchungsrouten](../app/legacy_main.py) · [Transaktionsprüfungen](../tests/test_transaction_integrity.py)
