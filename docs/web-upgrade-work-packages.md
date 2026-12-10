# Drink POS audit work packages

These packages follow the [historical audit](web-upgrade-audit-2026-12-10.md) and
its [retrospective evidence map](web-upgrade-requirements.md). The canonical
[requirements](../REQUIREMENTS.md), [DP catalog](requirements.json) and
[implementation roadmap](../IMPLEMENTATION_PLAN.md#product-experience--functional-completion--next-phase)
define existing contracts and the approved RL-07–11 targets. Each package
references the DP IDs it affects. WP-01–11 cover audit remediation and
acceptance, and WP-12–18 describe planned product extensions. The WP packages
are candidates for later scoped authorization through the [engineering process](PROCESS.md).

| Priority | Package | Outcome | Prerequisite or parallel work |
| --- | --- | --- | --- |
| P0, first | [WP-01 Installed identity](wp-01-contract.md) | Identify the running build, artifact and schema, or record the exact missing item. | Independent of product changes. Supplies WP-11. |
| P0, first | [WP-03 Exact payment proof](wp-03-contract.md) | Reject incomplete or mismatching provider success before settlement. | Independent from the broad state-machine change. Share the expected treatment of uncertain outcomes with WP-02. |
| P0, first | [WP-04 Production provider guard](wp-04-contract.md) | Eliminate synthetic production settlement and expose truthful readiness. | Bounded behavior decision. Independent from WP-03. |
| P0 | [WP-02 Payment finality](wp-02-contract.md) | Keep disputed or uncertain card sessions fenced until reconciled. | Set terminal proof and operator intervention policy. Coordinate the shared tests with WP-03. |
| P1 | [WP-05 Event delivery](wp-05-contract.md) | Preserve close outcome and prevent a blind duplicate invoice send. | Independent of card work. Agree on SMTP ambiguity handling. |
| P1 | [WP-06 Governance and agent scope](wp-06-contract.md) | Land one coherent requirements/roadmap and enforce bounded agent access. | PR #15 integrated the roadmap and already contains PR #12. Host-specific permission evidence is open. |
| P1 | [WP-07 Served rule ownership](wp-07-contract.md) | Close the demonstrated debt-read divergence with parity evidence. | Begin with characterization. Sequence overlapping financial edits with WP-02/03. |
| P1 | [WP-08 Operator navigation and browser review](wp-08-contract.md) | Have Codex walk through a fresh isolated instance before the Unslop UI pass. | Parallel discovery and mock-ups. Payment and event feedback depend on the accepted outcomes of WP-02/05. |
| P2 | [WP-09 Release identity and rebuild](wp-09-contract.md) | Pin the release inputs and provide a verifiable artifact receipt. | Coordinate rollout pinning with WP-01/11. |
| P2 | [WP-10 Reuse for another club](wp-10-contract.md) | Validate a second installation and address only the confirmed assumptions it exposes. | Select a concrete club/event configuration first. |
| Release acceptance | [WP-11 Upgrade and recovery acceptance](wp-11-contract.md) | Demonstrate an identified installation's migration, operator flows and restore path. | WP-01 plus exact target artifact and explicit disposition of applicable F01–04. |

For a future implementation, run the named local checks before the standard gate. Reuse applicable CI evidence
for the exact SHA. A later authorized delivery uses one deterministic waiter per
required CI phase. The audit records the pre-existing defects and the environment used to reproduce them.

## Geplante Produkterweiterungen

Die folgenden Arbeitspakete dokumentieren die zusätzlichen Produktwünsche.
Die zugehörigen Regeln, Vorbedingungen und Akzeptanzfälle stehen in den
einzelnen Paketen.

| Paket | Ziel | Sinnvolle Reihenfolge |
| --- | --- | --- |
| [WP-12 Personenstammdaten](wp-12-contract.md) | Eigene Seite mit Suche, Personendetail und E-Mail für Zahlungsbenachrichtigungen. | Eigenständig beginnen. Mit WP-08 bei Navigation und Darstellung abstimmen. |
| [WP-13 Guthabenkonto](wp-13-contract.md) | Guthabenbewegungen, Verrechnung und Belege je Person. | Geldfluss und Anfangsvariante mit Baraufladung festlegen. Grundlage für WP-14. |
| [WP-14 SumUp-Selbstaufladung](wp-14-contract.md) | Ein Mitglied lädt sein Guthaben mit bestätigter Kartenzahlung auf. | Nach WP-13 und den Zahlungsregeln aus WP-02 bis WP-04. |
| [WP-15 Erweiterter Adminmodus und Regeln](wp-15-contract.md) | Erinnerungen mit Termin, Mindestbetrag, Zahlungsalter, UND/ODER, optionaler Regex und lesbarer Vorschau konfigurieren. | Nach WP-12. Vorschau zuerst mit simulierten Forderungen prüfen. |
| [WP-16 Automatische Erinnerungen](wp-16-contract.md) | Geplanter Mailversand mit Empfängervorschau, Sperrfrist und Zustellstatus. | Nach WP-15 und dem Versandvertrag aus WP-05. Zahlungslink mit WP-18 anbinden. |
| [WP-17 Veranstaltungsrechnung](wp-17-contract.md) | Gebuchte Mengen beim Abschluss über `−` und `+` korrigieren. Manuelle Zeilen ergänzen. Positionsrabatte für beide Zeilenarten anbieten. | Vorschau und Summen zuerst. Versand und Wiederholung mit WP-05 koordinieren. |
| [WP-18 SumUp-Zahlungslink](wp-18-contract.md) | Offene Posten per Erinnerungsmail bezahlen, mit gezieltem Statusabgleich und Deaktivierung bei Bar- oder Kartenzahlung vor Ort. | Nach den Zahlungsregeln aus WP-02 bis WP-04. Mit WP-16 und der Erreichbarkeit der Zahlseite abstimmen. |

### Optionale Ergänzungen

- Ein kompaktes Mitgliedskonto mit Guthaben, offenen Beträgen, letzten
  Bewegungen und einem Hinweis, wenn das Guthaben unter dem gewählten
  Mindeststand liegt.
- Vorlagen für häufige Rechnungspositionen wie Reinigung, Raummiete oder eine
  Weinflasche. Beim Abschluss werden Preis und Menge der Vorlage für die
  jeweilige Rechnung übernommen und bleiben im Entwurf änderbar.
- Eine Übersicht für den Kassier mit unklaren Zahlungen und Erinnerungen, die
  wegen fehlender Adresse, Pause oder Zustellfehler Aufmerksamkeit brauchen.
