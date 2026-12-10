# WP-14 · Guthaben selbst mit SumUp aufladen

**Geplant.** Benötigt [WP-13](wp-13-contract.md) und die bestätigten Zahlungsregeln
aus [WP-02](wp-02-contract.md), [WP-03](wp-03-contract.md) und [WP-04](wp-04-contract.md).

- **Umfang.** Ein Mitglied wählt **Guthaben aufladen**, sieht die zugeordnete
  Person, Guthabenbetrag, Zahlbetrag und eine etwaige Gebühr vor Bestätigung.
  Vorgeschlagener Start ist die Aufladung vor Ort über den vorhandenen SumUp Solo.
  Aufladung von zu Hause ist eine eigene Entscheidung über Online-Checkout und
  die Zuordnung zum richtigen Mitglied.
- **Akzeptanz.** Nur die exakt bestätigte Zahlung für die festgelegte Aufladung
  erzeugt den Guthabenbeleg. Betrag, Währung, Vorgangs- und Anbieterreferenz sind
  prüfbar miteinander verknüpft. Abbruch, ausstehende Bestätigung und falscher
  Betrag erzeugen kein Guthaben. Wiederholung, verspätete Bestätigung oder
  Gerätewechsel erzeugen höchstens eine Aufladung. Ein aufgeladenes Konto weist
  den neuen Saldo und den Beleg aus.
- **Prüfung.** Bestehenden Kartenablauf und neue Aufladung mit simuliertem
  Provider an der echten Anwendungsschnittstelle prüfen. Fälle für parallele
  Anfragen, Neustart, feste Kontozuordnung, Gebührenabgleich, Abbruch, Betrag und
  Rückabwicklung aufnehmen. Bereitstellung folgt dem festgelegten Umgang mit
  ungewissen Zahlungszuständen.
- **Entscheidung.** Zulässige Aufladebeträge, Gebührenbehandlung, Rückabwicklung
  und Eignung des gewählten Händler- und Checkout-Setups für diese Aufladung
  bestätigen. Online-Checkout und Vor-Ort-Reader sind bei SumUp eigene
  Integrationspfade.

[SumUp im Projekt](self-payment-sumup.md) · [SumUp Vor-Ort-Zahlung](https://developer.sumup.com/terminal-payments/) · [SumUp Online-Zahlung](https://developer.sumup.com/online-payments/)
