# WP-16 · Zahlungserinnerungen planen und versenden

**Geplant.** Benötigt [WP-12](wp-12-contract.md), [WP-15](wp-15-contract.md) und
den bestätigten Umgang mit unklarem Versand aus [WP-05](wp-05-contract.md).
Der frühere Auditbefund zeigt, warum Vorschau, Termin und Zustellbeleg getrennte
Zustände benötigen.

- **Umfang.** Den gespeicherten Terminen und Regeln einen überprüfbaren
  Versandvorgang zuordnen. In der Vorschau die Nachricht und ihre Empfänger
  zeigen. Eine berechtigte Person kann die Automatik im erweiterten Adminmodus
  aktivieren und pro Person pausieren. Verwenden der vorhandenen E-Mail-Anbindung
  und einsehbarer Versandzustände. Beim Einrichten ist die Automatik inaktiv.
- **Zahlungslink.** Mit [WP-18](wp-18-contract.md) erhält die echte
  Erinnerungsmail einen Drink-POS-Link zum passenden offenen Betrag. Die
  Vorschau zeigt den Button **Jetzt bezahlen** mit Testdaten. Beim Versand
  wird ein Link für den bestätigten Forderungsstand verwendet. Der SumUp-Checkout
  entsteht erst durch die Zahlungsaktion auf der verlinkten Seite.
- **Akzeptanz.** Versand erfolgt an freigegebene Adressen mit tatsächlich
  passender Forderung. Kurz vor dem Versand neu prüfen, ob inzwischen bezahlt
  wurde oder ein unklarer Zahlungsvorgang vorliegt. Mehrere passende Regeln zum
  selben Termin führen bei einer Person zu höchstens einer Erinnerung. Eine
  einstellbare Sperrfrist begrenzt weitere Erinnerungen. Gesendete, fehlgeschlagene
  und unklare Versuche bleiben nachvollziehbar. Ein unklarer SMTP-Ausgang führt
  zur Prüfung und nicht zum automatischen Wiederholen derselben Nachricht.
- **Entscheidung.** Verhalten bei Neustart, verspätetem Termin und wechselnder
  Uhrzeit festlegen. Empfänger und Platzhalter kommen aus dem freigegebenen
  Zustand zum Versandzeitpunkt. Einen bereits verstrichenen Termin gezielt
  überspringen oder einmal nachholen.
- **Prüfung.** Eine Testuhr und gefälschte SMTP-Zustellung verwenden. Überlappende
  Termine, fehlende Adressen, Pause, Änderung der Forderung, Neustart vor/nach der
  Zustellung und unklare SMTP-Antwort abdecken. Nach einem Restore reproduzierbar
  prüfen, dass bereits bearbeitete Termine nicht unbemerkt erneut versendet werden.
  Bei wiederholtem Versand mit gleichem Forderungsstand den gleichen gültigen
  Zahlungslink und eine Vorschau ohne Provider-Aufrufe prüfen.

[E-Mail- und Ereignisdienst](../app/services/events.py) · [Zahlungszustände](wp-02-contract.md)
