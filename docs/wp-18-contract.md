# WP-18 · SumUp-Zahlungslink in der Zahlungserinnerung

**Geplant.** Ergänzt den Versand aus [WP-16](wp-16-contract.md) und setzt die
bestätigten Zahlungsregeln aus [WP-02](wp-02-contract.md),
[WP-03](wp-03-contract.md) und [WP-04](wp-04-contract.md) voraus. Die Zahlung
begleicht zugeordnete offene Posten gemäß DP-006, DP-007 und DP-013.

## Link und Zuordnung

SumUp dokumentiert für **Hosted Checkout** eine Sitzungsdauer von 30 Minuten.
Der vorgeschlagene Mail-Link führt daher zu einer länger gültigen Drink-POS-
Zahlseite. Erst die Aktion **Jetzt mit SumUp bezahlen** erzeugt den kurzlebigen
Checkout. Die Mail-Vorschau, der Versand und ein automatisches Öffnen der URL
erzeugen noch keinen Checkout. Für Zahlung von außerhalb des Vereinsnetzes
braucht diese Zahlseite einen für die Empfänger erreichbaren HTTPS-Endpunkt.
Gültigkeitsdauer und Zugangsschutz der widerrufbaren Einladung bleiben vor der
Umsetzung zu entscheiden.

- Die Einladung ist widerrufbar und speichert genau die betroffenen Posten,
  deren Abrechnungsstand, den festen Zahlbetrag und die Währung. Bei einer
  weiteren Erinnerung mit demselben Forderungsstand dieselbe gültige Einladung
  verwenden. Auf der Zahlseite die noch passende Forderung erneut prüfen.
- Pro Checkout-Versuch eine eindeutige eigene `checkout_reference` vor dem
  SumUp-Aufruf speichern. Die zurückgegebene Checkout-`id` der Einladung und
  dem Versuch zuordnen. In einem unklaren Erstellungsversuch den vorhandenen
  Checkout anhand seiner Referenz suchen, bevor ein weiterer versucht wird.
  Gleichzeitige Aufrufe dürfen für dieselben Posten nur einen zahlbaren
  Checkout erzeugen.
- Den konkreten Checkout über `GET /v0.1/checkouts/{checkout_id}` abgleichen.
  Erst bestätigtes `PAID` mit passendem erfolgreichem Transaktionsnachweis,
  Betrag, Währung, Händler und Referenz verbuchen. Die verknüpften Posten
  genau einmal als bezahlt erfassen und ihren Verlauf behalten. Später
  hinzugekommene Buchungen bleiben separat abrechenbar.

## Status mit wenigen Abfragen

- Wenn SumUp den Callback erreichen kann, sind Webhooks der primäre Weg.
  `CHECKOUT_STATUS_CHANGED` löst pro Zustandsereignis eine gezielte
  authentifizierte Abfrage der bekannten Checkout-ID aus. Doppelte Meldungen
  für denselben laufenden Abgleich bündeln. Die Meldung allein löst keine
  Buchung aus.
- Bei fehlendem Callback oder ausgebliebenem Ereignis prüft ein gemeinsamer
  Job ausschließlich gestartete, ungeklärte Checkouts. Vorgeschlagener Takt
  sind etwa 15 Minuten für fällige Vorgänge und ein Abgleich zum erwarteten
  Ablauf. Vor der Umsetzung Zeitfenster und Höchstzahl je Checkout festlegen.
  Nach Ende des Budgets bleiben ungeklärte Zahlungen gesperrt und erscheinen
  in der Prüfung. Bei Limits `Retry-After` und ein gemeinsames Abfragebudget
  berücksichtigen.

## Bar- oder Kartenzahlung vor Ort

| Stand bei Beginn der Kassenzahlung | Erwartetes Verhalten |
| --- | --- |
| Einladung ohne Checkout-Versuch | Neue Online-Starts für die betroffenen Posten beim Einstieg in die lokale Zahlung sperren. Nach bestätigter lokaler Zahlung die Einladung schließen. Dazu ist kein SumUp-Aufruf nötig. |
| Deaktivierbarer Online-Checkout | Einladung für weitere Starts sperren und den bestehenden Checkout über `DELETE /v0.1/checkouts/{checkout_id}` deaktivieren. Barzahlung erst annehmen oder die Kartenzahlung am Reader starten, sobald der Server die Deaktivierung für genau diese Checkout-ID bei SumUp bestätigt hat. Bei einer mehrdeutigen Antwort den Status gezielt abrufen und die betroffenen Posten bis zur Klärung sperren. |
| Online-Zahlung bereits bestätigt | Den Online-Eingang einmal den gebundenen Posten zuordnen und an der Kassa als bezahlt anzeigen. Weitere offene Posten können separat bezahlt werden. |
| Erstellung, Zahlung oder Deaktivierung unklar | Den Versuch mit seiner gespeicherten Referenz klären und an der Kassa **Zahlung wird geklärt** anzeigen. Die betroffenen Posten bleiben bis zum nachgewiesenen Ausgang für eine weitere Zahlung gesperrt. |

SumUp kann einen bereits verarbeiteten Checkout nicht deaktivieren. Ein
Konflikt beim Deaktivieren führt deshalb zum Statusabgleich mit SumUp. Für
eine Teilzahlung den alten Link schließen und einen etwaigen neuen Link an
den verbleibenden Betrag binden. Bei einem Abbruch der lokalen Zahlung darf
die Einladung erst nach der Klärung beider Zahlungswege wieder freigegeben
werden. Ein erneut geöffneter Link für beglichene Posten zeigt **Bereits bezahlt**.

Beide Zahlungswege verwenden dieselbe serverseitige Sperre für die betroffenen
Posten. Die Anwendung speichert auch einen Checkout-Aufruf ohne Antwort als
ungeklärt. Vor dem Verbuchen prüft sie die Forderung und die Zuordnung innerhalb
derselben lokalen Transaktion erneut.

## Akzeptanz und Prüfung

- Eine Erinnerung über 12 EUR deckt zwei erfasste Posten ab. Nach einem
  bestätigten Eingang werden diese genau einmal beglichen. Ein später
  gebuchter Artikel bleibt offen. Fehlende oder abweichende Zahlungsdaten
  führen zu einem sichtbaren Klärungsfall. Bei ausgeschöpftem Abfragebudget endet der automatische Abgleich und der Fall bleibt in der Prüfung.
- Einen Mail-Link erst nach mehreren Tagen öffnen. Einen unbezahlten Checkout
  auslaufen lassen und nach geklärtem Status den Einstieg erneut versuchen.
  Status und Zahlbarkeit gegen die echte SumUp-Schnittstelle im genehmigten
  Test-Setup verifizieren, einschließlich der Rückgabe bei Deaktivierung und
  bereits angelaufener Verarbeitung.
- Mit simuliertem Anbieter und fester Uhr prüfen. Bar oder Karte vor Ort gegen
  Linköffnung, zwei gleichzeitige Einstiege, doppelte Webhooks, verlorene
  Erstellungsantwort, `CHECKOUT_PROCESSED`, fehlende Bestätigung, Anbieterlimit
  und Neustart abdecken. Sicherstellen, dass versendete Einladungen ohne
  Checkout keine Hintergrundabfragen auslösen.
- Vor der Umsetzung Erreichbarkeit und Gültigkeit der Drink-POS-Zahlseite sowie
  die verfügbare Online-Zahlungsintegration für das Händlerkonto festlegen.

[Hosted Checkout](https://developer.sumup.com/online-payments/checkouts/hosted-checkout/) · [Erstellen](https://developer.sumup.com/api/checkouts/create/) · [Abrufen](https://developer.sumup.com/api/checkouts/get/) · [Deaktivieren](https://developer.sumup.com/api/checkouts/deactivate/) · [Webhooks](https://developer.sumup.com/online-payments/webhooks/) · [Abgleich und Limits](https://developer.sumup.com/online-payments/guides/response-handling/)
