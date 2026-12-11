# RL-07a – isoliertes interaktives Mockup (prototypes/rl07a)

Isolierter, interaktiver Vanilla-HTML/CSS/JS-Prototyp für **Product Experience &
Functional Completion** (RL-07a, am 2026-12-11 autorisiert).
Kein Produktions-Code, kein Framework-Port, keine Änderung an
`app/`, `deploy/`, CI, Docker oder Requirements. Alle Zielanforderungen
**DP-041 … DP-046 (PO-V16 … PO-V21)** sind *geplante Ziele* und in diesem
Mockup als konzeptionelle Oberflächen demonstriert – nicht als implementierte
Produktions-Logik.

## Vorschau

1. **Direkt (lokal, ohne Server):** `index.html` im Browser öffnen. Das
   Mockup funktioniert über `file://` (klassische Skripte, keine Module,
   keine asynchronen Abrufe).
2. **Lokaler Server, gebunden an 127.0.0.1:**

   ```bat
   cd prototypes\rl07a
   python -m http.server 8000 --bind 127.0.0.1
   ```

   Dann öffnen: `http://127.0.0.1:8000/`

## Sicherheit der Simulation (synthetische Grenzen)

- **Nur Arbeitsspeicher:** alle Daten sind synthetisch und existieren ausschließlich
  im Browser-Arbeitsspeicher. Neuladen setzt alles zurück.
- **Kein Backend / keine Live-Aufrufe:** es werden keine Anbieter- (SumUp-),
  E-Mail- (SMTP-) oder sonstigen Live-Dienste aufgerufen; es gibt keinen
  Netzwerkzugriff aus dem Mockup.
- **Kein Browser-Speicher:** keine Cookies, kein lokaler/sitzungsgemessener
  Speicher, kein Service Worker, kein Web-Manifest – **kein PWA**.
  PWA-/Geräte-Akzeptanz (DSM/Mobil) ist damit ausdrücklich nicht abgedeckt.
- **Keine echten Personen:** alle Namen und E-Mail-Adressen sind synthetisch
  (`example.org` / `example.net`), 40 Mitglieder, 43 Getränke.
- **Keine echten Geheimnisse:** der Kartenanbieter-Schlüssel wird nur maskiert
  angezeigt (`••••`). Echte Zugangsdaten werden nirgends eingegeben,
  gespeichert oder angezeigt.
- **Keine echten Zahlungen:** PENDING/UNKNOWN-Vorgänge werden zurückgehalten
  (kein erneutes Ausführen, nie „als bezahlt markieren“); Zeitüberschreitung
  macht keinen Vorgang bezahlt; Finanzsperren blockieren auch Bargeld;
  es entsteht bei unklaren Ergebnissen keine Einnahme.
- **Simulierte Perspektiven:** die Rollenwahl (Mitglied / Kasse / Verwaltung)
  ist eine Darstellung bestehender Rollen – **keine echte Authentifizierung**.
- Deutsche GUI, EUR mit Dezimalkomma; die CSV-Vorschau nutzt `;` und
  Dezimalkomma (ein echter Export würde zusätzlich das UTF-8-BOM voranstellen).

## Rollen und Oberflächen (alle klickbar)

- **Global:** persistente Simulations-Banner, Szenario-Wahl mit 8 Zuständen
  (bereit, PENDING, UNKNOWN, nur Bargeld, Anbieter-Fehler, **unvollständige
  Konfiguration**, Finanzsperre, offline) und „Offene Punkte“ (siehe unten).
- **Mitglied (simuliert):** suchbare Getränkewahl (43 Positionen), Buchung als
  einzige offline erlaubte Änderung, drei getrennte Ansichten (offene Schulden /
  Guthaben / aktueller Strichlisten-Stand), Eigenzahlung und Guthaben-Aufladen
  (nur online), synthetische Zahlungslinks mit Status/Ablauf ohne Abrechnung bei
  Erstellung, Buchungen zu benannten Veranstaltungen (separate Zeilen).
- **Kasse (simuliert):** lange Kassenstands-Liste (40 Mitglieder), Abrechnung
  ausgewählter Zeilen Bar/Karte, zurückgehaltene Vorgänge (PENDING/UNKNOWN) mit
  deaktivierten „Erneut ausführen“ und „Als bezahlt markieren“.
- **Verwaltung (simuliert):**
  - *Einrichtung:* geleiteter Ablauf mit **sicherem Bootstrap nach
    Installations-Claim (Vorschlag – nicht implementiert)**; ausdrücklich
    **kein First-Visitor-Grant** – der erste Besucher erhält die Verwaltung
    nicht.
  - *Mitglieder & Post:* private E-Mail-Adressen nur in dieser Perspektive;
    editierbare Kontakte mit begrenzter Validierung und Vorschau (kein Versand).
  - *Produkte & Preise:* Katalog mit EK/VK/Gewinn, Preisänderung nur simuliert.
  - *Veranstaltungen:* separate Buchungen, geschlossene Veranstaltungen verweigern.
  - *Veranstaltungsrechnung (Ziel DP-046):* Mengenanpassung mit erhaltenen
    Originalen und Provenienz, additive manuelle Zeilen (Menge/Bezeichnung/
    Einzelpreis/Rabatt), vorhandener Rabatt, Live-Vorschau **als synthetisch
    gekennzeichnet** (keine echten Server-Summen), CSV- und PDF-Vorschau
    (simuliert, keine echten Dateien).
  - *Berichte:* Schulden / Guthaben / Einnahmen / Rückerstattungen getrennt.
  - *Erinnerungen (Ziel DP-044):* Schwelle, Kühlzeit, Zeitplan, Empfänger-Vorschau,
    Fehler-Szenario (SMTP offline, kein automatisches Wiederholen), Dedupe.
  - *Erweiterte Auswahl:* verschachtelte UND/ODER-Gruppen mit harten Grenzen
    (Tiefe 3, 12 Bedingungen), lesbare deutsche Erklärung; reguläre Ausdrücke
    sind nur begrenzter Vorschlag und **werden nie ausgeführt** (kein
    Code-/Abfrage-Eval).
  - *Kartenanbieter (SumUp):* Maske statt echtem Geheimnis, Konfiguration ≠
    Bereitschaft ≠ Zahlungsfähigkeit, Verifizierung findet nie statt;
    Gebühren-/Rundungssteuerung gesperrt, solange nicht (simuliert) bereit.
  - *Sicherung:* separate Wurzeln A/B, Wiederherstellung auf isolierten neuen
    Zustand, nachlaufende Aktivitäten bleiben in B erhalten und unabhängig
    wiederherstellbar, Aktivierung erst nach Vergleich (Reconcile).
  - *Update:* Bereitschafts-Checkliste; ausdrücklich **keine**
    Container-/Host-Ersatz-Genehmigung.

## Verifikation (in diesem Verzeichnis)

| Prüfung | Aufruf (aus `prototypes/rl07a`) | Zweck |
|---|---|---|
| Node-Syntax | `node --check core.js` · `node --check app.js` | Syntax beider Laufzeit-Skripte |
| Kern-Logik (Node) | `node verify/verify.mjs` | 70 fokussierte Invarianten-Tests: UNKNOWN/PENDING (kein Replay, kein Markieren-as-bezahlt, keine Einnahme), Finanzsperre blockiert auch Bargeld, offline nur Buchungen, Guthaben getrennt von Schulden, Rechnungs-Originale/Provenienz/additive Zeilen/CSV, Bedingungs-Grenzen und Regex-Vorschlag (nicht ausführbar), Erinnerungen (Schwelle/Kühlzeit/Dedupe/Fehler ohne Wiederholung), Kartenanbieter (Konfiguration ≠ Bereitschaft, nie verifiziert, Maske), Sicherung (Aktivierung erst nach Vergleich, nachlaufende Aktivität erhalten, separate Wurzeln), Update (keine Host-Ersatz-Genehmigung), sicheres Setup (kein First-Visitor-Grant, einmaliger Claim, nur simuliert). |
| Statischer Scan (Python) | `python verify/scan.py` | Verbotene APIs (Netzwerk, Browser-Speicher, Code-Auswertung, Worker), externe Referenzen, Asset-Existenz, Struktur-Marker, ≥ 40 Mitglieder/Getränke, Klammern-/Tag-Bilanz. |

Zusätzlich: `python verify/browser_smoke.py` prüft mit Playwright/Chromium die
Navigation, Regel-Bearbeitung, Rechnung, Sperren, lange Listen und drei Viewports
(390×844, 1024×768, 1440×900). HTTP/HTTPS wird im Test blockiert; keine externen
Anfragen, Seitenfehler, Cookies oder Browser-Speicher sind erlaubt. Beide
Prüfschichten sind über `tests/test_rl07a_mockup.py` in Standard Checks eingebunden.
Eine unabhängige Sol-Review wurde durchgeführt; deren konkrete Befunde wurden
korrigiert und mit Regressionen geprüft. Reale Geräte/PWA bleiben ungeprüft.

Die Kernprüfung umfasst inzwischen **70 Tests**, einschließlich Top-up-Holds,
CSV-Centbeträgen/Quoting, Offline-Sperren, Zahlungslinks und erneuter
Vergleichspflicht nach nachlaufender Aktivität. Der Scan ist im Repository-Gate
verpflichtend, auch wenn er separat ausgeführt werden kann.

Zahlungslinks demonstrieren hier nur Erstellung und lokalen Ablaufstatus. Es gibt
keine Provider-Bestätigung, automatische Zuordnung, externe Deaktivierung oder
Late-/Partial-Payment-Reconciliation. Diese produktiven Abläufe bleiben RL-14;
ein lokaler Statuswechsel beweist weder Provider-Storno noch Zahlung. Einrichtung,
Sicherung und Update sind ebenfalls Entwürfe, keine betriebsfähigen Verfahren.

## Offene Punkte (bewusst NICHT stillschweigend beschlossen)

1. Rechnungslegung / Beleglogik (DP-043, Ziel) – offen.
2. Steuerbehandlung – offen (keine Steuerposition in Vorschauen).
3. Rundungsregeln – offen (nur zeilenweiser Hinweis, keine Regel).
4. Anbieter-Stornierung bei UNKNOWN – offen (kein automatisches Storno/Rückzahlung;
   UNKNOWN bleibt zurückgehalten).
5. Ledger-/Kontenmodell – offen (Schulden und Guthaben bleiben getrennt).
6. Sicheres Bootstrap / Installations-Claim – Vorschlag, nicht implementiert
   (kein First-Visitor-Grant).

## Service Worker / Produktion

Keine Produktions-UI-Bytes wurden geändert → **kein** Service-Worker-
Cache-Bump erforderlich. Keine Deployment-, Update- oder Restore-Aktionen.
