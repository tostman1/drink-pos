# WP-17 · Eigene Positionen auf Veranstaltungsrechnungen

**Geplant.** Erweitert DP-011 bis DP-013 und DP-016. Die aktuelle Vorschau
kennt erfasste Veranstaltungspositionen und Rabatte. Der Kassier soll während
des Abschlusses die Mengen gebuchter Getränke korrigieren und zusätzliche
Rechnungspositionen erfassen können.

| Zeile im Abschlussdialog | Bedienung |
| --- | --- |
| Gebuchtes Getränk | Mengenfeld mit `−` und `+` direkt daneben. Jeder Klick verändert die Menge dieser Zeile um eins. Mindestmenge ist null. Der gebuchte Einzelpreis und das bestehende Feld **Rabatt %** sind sichtbar. |
| Manuelle Position | **Position hinzufügen** erstellt eine weitere Zeile mit Bezeichnung, Menge, Einheit, Einzelpreis und **Rabatt %**. Die manuelle Zeile lässt sich vor dem Abschluss bearbeiten oder entfernen. Für einmalige Beträge ist **Pauschale** mit Menge 1 vorgesehen. |

- **Mengen und Rabatte.** Die Mengen gebuchter Getränke werden über ihre
  eigenen Felder angepasst. Möchte der Kassier Gläser auf der Rechnung durch
  Flaschen abbilden, reduziert er die Glasmenge ausdrücklich mit `−` und fügt
  die Flaschen separat hinzu. Jede manuelle Position wird zusätzlich berechnet.
  Die gebuchte Glasmenge bleibt beim Hinzufügen einer Flaschenzeile gleich.
  Beide Zeilenarten verwenden dieselben Regeln für
  Prozent, Rundung und Berechnung. Der Gesamtrabatt wird nach den
  Positionsrabatten berechnet. Der Server validiert die Eingaben und berechnet
  die Entwurfsvorschau aus den aktuellen Positionen. Nach Bestätigung zeigt die
  Vorschau die festgeschriebene Rechnung. CSV, PDF und Mailanhang verwenden
  dieselbe Fassung.
- **Akzeptanz.** Vier Gläser zu je 3,00 € und eine separat hinzugefügte
  Flasche zu 18,00 € ergeben vor Rabatten 30,00 €. Erst ein Klick auf `−` bei
  den Gläsern reduziert deren Menge auf drei. Mit 10 % Rabatt auf die Flasche
  ergibt das 25,20 €. `Reinigung · 1 Pauschale × 35,00 €` kann als weitere
  Zeile einen eigenen Rabatt erhalten. Beim bestätigten Abschluss werden die
  korrigierten Mengen, Positionsrabatte, manuellen Posten und Summen verbindlich
  erfasst. Ursprüngliche Buchungen und Abschlusskorrekturen sind nachvollziehbar.
- **Prüfung.** Hinzufügen und Entfernen einer manuellen Zeile mit bereits
  gebuchten Getränken testen. Jeweils die Mengen und Rabatte aller Zeilen prüfen.
  `+`, `−`, Mindestmenge null, ungültige Beträge und eine parallele Buchung
  während geöffneter Vorschau abdecken. Prüfen, dass ein Abbruch des Dialogs den
  Entwurf verwirft. CSV, PDF und Mailanhang verwenden dieselbe festgeschriebene
  Rechnungsfassung. Beim Wiederholen bleibt sie eindeutig und alte Rechnungen
  bleiben lesbar. Den Versand mit [WP-05](wp-05-contract.md) abstimmen und bei
  Tests simulieren.

[Abschlussdialog](../app/index.html) · [Anfragemodelle](../app/models/requests.py) · [Rechnung und CSV](../app/services/events.py)
