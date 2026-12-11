#!/usr/bin/env python3
"""
RL-07a statischer Sicherheits-/Struktur-Scan (optional, nur Standardbibliothek).

Prueft die vier Laufzeitdateien (index.html, styles.css, core.js, app.js):
  1. Keine verbotenen APIs (Netzwerk, Browser-Speicher, Code-Auswertung,
     Worker, externe Referenzen).
  2. Alle lokalen Asset-Referenzen in index.html existieren.
  3. Erforderliche Struktur-Marker (de, viewport, Banner, Rollen-Auswahl,
     offene Punkte, >= 40 Mitglieder, >= 40 Gaenke).
  4. Klammern-Bilanz in core.js/app.js und grobe HTML-Tag-Bilanz in index.html.

Aufruf:  python verify/scan.py
"""

import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
RUNTIME = ["index.html", "styles.css", "core.js", "app.js"]

FORBIDDEN = [
    "fetch(",
    "XMLHttpRequest",
    "WebSocket",
    "localStorage",
    "sessionStorage",
    "indexedDB",
    "document.cookie",
    "eval(",
    "new Function(",
    "importScripts",
    "navigator.serviceWorker",
    "sendBeacon",
    "Worker(",
    "import.meta",
    "@import",
    "url(http",
    'src="http',
    "src='http",
    'href="http',
    "href='http",
    'src="//',
    'href="//',
    "<iframe",
]

TAGS = [
    "div",
    "section",
    "main",
    "header",
    "nav",
    "footer",
    "ul",
    "li",
    "table",
    "tbody",
    "thead",
    "tr",
    "td",
    "th",
    "label",
    "details",
    "summary",
    "a",
    "h1",
    "h2",
    "h3",
    "p",
    "span",
    "strong",
    "button",
    "select",
    "option",
    "code",
]

failures = []


def check(name, ok, detail=""):
    if ok:
        print("  OK   " + name)
    else:
        failures.append(name + ("  ->  " + detail if detail else ""))
        print("  FAIL " + name + ("  ->  " + detail if detail else ""))


def main():
    print("RL-07a Scan: " + str(ROOT))
    for f in RUNTIME:
        check("Datei vorhanden: " + f, (ROOT / f).is_file())
    if failures:
        return 1

    texts = {}
    for f in RUNTIME:
        texts[f] = (ROOT / f).read_text(encoding="utf-8")

    # 1. Verbotene APIs / externe Referenzen
    for f in RUNTIME:
        for token in FORBIDDEN:
            hits = texts[f].count(token)
            check("keine '" + token + "' in " + f, hits == 0, str(hits) + "x")

    # 2. Lokale Asset-Referenzen in index.html
    html = texts["index.html"]
    refs = re.findall(r'(?:src|href)="([^"#][^"]*)"', html)
    for r in refs:
        check("Asset existiert: " + r, (ROOT / r).is_file())

    # 3. Struktur-Marker
    check("lang=de", 'lang="de"' in html)
    check("viewport", 'name="viewport"' in html)
    check("Simulations-Banner", 'data-testid="bannerTag"' in html and "SIMULATION / MOCKUP" in html)
    check(
        "Rollen-Auswahl (3 simulierte Perspektiven)",
        html.count("<option value=") >= 3 and "keine echte Anmeldung" in html,
    )
    check("Offene Punkte sichtbar", 'data-testid="openIssuesList"' in html)
    check("mind. 6 offene Punkte (nicht stillschweigend)", html.count("chip open") >= 6)
    core = texts["core.js"]
    members = len(re.findall(r"mkMember\('m\d\d'", core))
    drinks = len(re.findall(r"\['d\d\d', '", core))
    check("mindestens 40 synthetische Mitglieder", members >= 40, str(members))
    check("mindestens 40 Gaenke", drinks >= 40, str(drinks))
    check("Szenario 'sumup-incomplete' vorhanden", "sumup-incomplete" in core)
    check("Kein First-Visitor-Grant (Claim-Logik)", "setupIssueClaim" in core and "First-Visitor" in core)

    # 4. Bilanzierung
    for f in ["core.js", "app.js"]:
        src = texts[f]
        check(
            "Klammern-Bilanz " + f,
            src.count("{") == src.count("}") and src.count("(") == src.count(")"),
            "{=%d }=%d (=%d )=%d" % (src.count("{"), src.count("}"), src.count("("), src.count(")")),
        )
    for tag in TAGS:
        opens = len(re.findall(r"<%s(\s|>)" % tag, html))
        closes = len(re.findall(r"</%s>" % tag, html))
        check("Tag-Bilanz <%s>" % tag, opens == closes, "%d/%d" % (opens, closes))

    print("-" * 60)
    if failures:
        print("SCAN FEHLGESCHLAGEN: %d Problem(e)" % len(failures))
        for f in failures:
            print("  - " + f)
        return 1
    print("SCAN OK")
    return 0


if __name__ == "__main__":
    sys.exit(main())
