/*
 * RL-07a Mockup – UI (Vanilla JS)
 * ------------------------------------------------------------------
 * Keine Produktions-Logik, kein Framework-Port, kein Netzwerkzugriff,
 * kein Browser-Speicher. Alle Zustands\u00e4nderungen laufen \u00fcber die
 * pure Kern-Logik in core.js und leben nur im Arbeitsspeicher.
 */
(function () {
  'use strict';
  var C = window.RL07aCore;
  if (!C) {
    document.body.innerHTML = '<p>Fehler: core.js nicht gefunden.</p>';
    return;
  }

  var S = C.createInitialState();
  var UI = {
    role: 'member',
    member: 'm01',
    scenario: 'online-ready',
    view: 'bestellung',
    search: '',
    sel: {},
    cond: null,
    condSeq: 1, /* Start bei 1: die Voreinstellung belegt bereits „n1“ */
    condResult: null,
    mailPreview: null,
    remResult: null,
    showCSV: false,
    showPDF: false,
    advanced: false /* Advanced-Modus: „Erweiterte Auswahl“ verbirgt die Nav, bis ausdrücklich aktiviert */
  };
  var toastTimer = 0;

  var NAV = {
    member: [
      ['bestellung', 'Getränke bestellen'],
      ['konto', 'Mein Konto & Stand'],
      ['eigen', 'Eigenzahlung / Aufladen'],
      ['veranstaltungen', 'Veranstaltungen']
    ],
    cashier: [
      ['kassen', 'Kassenstände'],
      ['abwicklung', 'Abwicklung'],
      ['holds', 'Zurückgehalten']
    ],
    admin: [
      ['einrichtung', 'Einrichtung'],
      ['mitglieder', 'Mitglieder & Post'],
      ['produkte', 'Produkte & Preise'],
      ['veranstaltungen', 'Veranstaltungen'],
      ['rechnung', 'Veranstaltungsrechnung'],
      ['berichte', 'Berichte'],
      ['erinnerungen', 'Erinnerungen'],
      ['auswahlen', 'Erweiterte Auswahl'],
      ['sumup', 'Kartenanbieter'],
      ['sicherung', 'Sicherung'],
      ['update', 'Update']
    ]
  };

  /* ---------- Helfer ---------- */
  function esc(v) {
    return String(v == null ? '' : v).replace(/[&<>"']/g, function (ch) {
      return { '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;', "'": '&#39;' }[ch];
    });
  }
  function eur(c) { return C.fmtEUR(c); }
  function scenario() { return C.scenarioById(UI.scenario); }
  function member() { return C.memberById(S, UI.member); }
  function selList() { return UI.sel[UI.member] || []; }
  function toggleSel(iid) {
    var list = UI.sel[UI.member] || (UI.sel[UI.member] = []);
    var i = list.indexOf(iid);
    if (i === -1) { list.push(iid); } else { list.splice(i, 1); }
  }
  function toast(msg, kind) {
    var region = document.getElementById('status');
    region.innerHTML = '<div class="toast ' + (kind || '') + '">' + esc(msg) + '</div>';
    if (toastTimer) { clearTimeout(toastTimer); }
    toastTimer = setTimeout(function () { region.innerHTML = ''; }, 6500);
  }
  function note(html, cls) { return '<div class="note ' + (cls || '') + '">' + html + '</div>'; }
  function chip(text, cls) { return '<span class="chip ' + (cls || '') + '">' + esc(text) + '</span>'; }
  function scenarioChip() {
    var sc = scenario();
    return sc.online ? chip('Online (simuliert)', 'ok') : chip('Offline (simuliert)', 'warn');
  }
  function payGates() {
    var sc = scenario();
    var onlinePay = sc.online && !sc.intervention;
    return {
      bar: onlinePay,
      card: onlinePay && ['ready', 'pending', 'unknown'].indexOf(sc.provider) !== -1,
      barReason: sc.online ? (sc.intervention ? 'Finanzsperre aktiv – auch Bargeld bleibt zurück.' : '') : 'Nur online: Zahlungen sind offline nicht erlaubt.',
      cardReason: !sc.online ? 'Nur online: Zahlungen sind offline nicht erlaubt.'
        : sc.intervention ? 'Finanzsperre aktiv – auch Bargeld bleibt zurück.'
        : sc.provider === 'incomplete' ? 'Kartenanbieter-Konfiguration unvollständig – nur Bargeld.'
        : sc.provider === 'cashOnly' ? 'Kartenanbieter nicht verifiziert oder inaktiv – nur Bargeld.'
        : sc.provider === 'error' ? 'Kartenanbieter-Fehler – keine Kartenzahlung.'
        : ''
    };
  }
  function itemRowHtml(it, checked) {
    return '<label class="item-row">' +
      '<input type="checkbox" data-change="item-sel" data-iid="' + it.iid + '"' + (checked ? ' checked' : '') + ' aria-label="Zeile wählen: ' + esc(it.drinkName) + '">' +
      '<span class="it-name">' + esc(it.drinkName) + '</span>' +
      '<span class="it-qty">' + it.qty + ' × ' + eur(it.unitCents) + '</span>' +
      '<span class="num">' + eur(it.qty * it.unitCents) + '</span></label>';
  }

  /* ---------- Rendern ---------- */
  function renderNav() {
    var nav = document.getElementById('nav');
    /* Advanced-Modus: der Nav-Eintrag „Erweiterte Auswahl“ ist ausgeblendet,
       bis er ausdrücklich aktiviert wurde (Schalter in „Erinnerungen“).
       Nur das Navigationselement wird dadurch ausgeblendet. */
    var items = (NAV[UI.role] || NAV.member).filter(function (it) {
      return it[0] !== 'auswahlen' || UI.advanced;
    });
    nav.innerHTML = items.map(function (it) {
      var cur = it[0] === UI.view ? ' aria-current="page"' : '';
      return '<button type="button" data-action="nav" data-view="' + it[0] + '"' + cur + '>' + esc(it[1]) + '</button>';
    }).join('');
  }
  function renderScenarioNote() {
    var sc = scenario();
    var el = document.getElementById('scenarioNote');
    var text = sc.id === 'offline'
      ? 'Offline: nur Getränk-Buchungen sind Änderungen; Zahlungen, Runden, Korrekturen und Verwaltung bleiben online-only.'
      : sc.intervention
        ? 'Finanzsperre: alle Zahlungen (auch Bargeld) sind gesperrt, bis die Intervention dokumentiert ist.'
        : sc.provider === 'ready'
          ? 'Karten bereit (simuliert) – es ist KEIN echter Anbieter verbunden.'
          : sc.provider === 'pending'
            ? 'Kartenzahlungen bleiben PENDING und werden zurückgehalten – nicht als bezahlt anlegen.'
            : sc.provider === 'unknown'
              ? 'Kartenzahlungen enden UNKNOWN (Zeitüberschreitung) – zurückgehalten, keine erneute Ausführung, nie automatisch bezahlt.'
              : sc.provider === 'cashOnly'
                ? 'Nur Bargeld: Kartenanbieter nicht verifiziert oder inaktiv.'
                : sc.provider === 'incomplete'
                  ? 'Kartenanbieter-Konfiguration unvollständig: keine Kartenzahlung/Self-Pay, keine Gebühren-/Rundungssteuerung – nur Bargeld.'
                  : 'Kartenanbieter-Fehler: keine Kartenzahlung, bitte Intervention.';
    el.textContent = 'Szenario: ' + sc.label + ' – ' + text;
  }
  function render() {
    renderScenarioNote();
    renderNav();
    document.getElementById('main').innerHTML = viewHtml();
  }

  function viewHtml() {
    var r = UI.role;
    if (r === 'member') {
      if (UI.view === 'bestellung') { return vBestellung(); }
      if (UI.view === 'konto') { return vKonto(); }
      if (UI.view === 'eigen') { return vEigen(); }
      return vVeranstaltungen('member');
    }
    if (r === 'cashier') {
      if (UI.view === 'kassen') { return vKassen(); }
      if (UI.view === 'abwicklung') { return vAbwicklung(); }
      return vHolds();
    }
    if (UI.view === 'einrichtung') { return vEinrichtung(); }
    if (UI.view === 'mitglieder') { return vMitglieder(); }
    if (UI.view === 'produkte') { return vProdukte(); }
    if (UI.view === 'veranstaltungen') { return vVeranstaltungen('admin'); }
    if (UI.view === 'rechnung') { return vRechnung(); }
    if (UI.view === 'berichte') { return vBerichte(); }
    if (UI.view === 'erinnerungen') { return vErinnerungen(); }
    if (UI.view === 'auswahlen') { return vAuswahlen(); }
    if (UI.view === 'sumup') { return vSumup(); }
    if (UI.view === 'sicherung') { return vSicherung(); }
    return vUpdate();
  }

  /* ---------- Mitglied: Bestellung ---------- */
  function memberPickerHtml(labelText) {
    return '<div class="field"><span>' + esc(labelText) + '</span>' +
      '<select data-change="member-pick" id="memberPick">' +
      S.members.map(function (m) {
        return '<option value="' + m.id + '"' + (m.id === UI.member ? ' selected' : '') + '>' + esc(m.name) + ' (synthetisch)</option>';
      }).join('') +
      '</select></div>';
  }

  function vBestellung() {
    var sc = scenario();
    var m = member();
    var q = UI.search.trim().toLowerCase();
    var drinks = S.drinks.filter(function (d) { return q === '' || d.name.toLowerCase().indexOf(q) !== -1; });
    var grid = drinks.length === 0
      ? '<p class="muted">Keine Getränke gefunden für „' + esc(UI.search) + '“.</p>'
      : drinks.map(function (d) {
        return '<div class="drink-tile">' +
          '<span class="name">' + esc(d.name) + '<span class="price"> · ' + esc(d.category) + ' · ' + eur(d.priceCents) + '</span></span>' +
          '<button type="button" class="btn small" data-action="book" data-drink="' + d.id + '" aria-label="' + esc(d.name) + ' buchen">Buchen</button>' +
          '</div>';
      }).join('');
    var offlineNote = sc.online ? '' : note('Offline-Szenario: Getränk-Buchungen sind die <strong>einzige offline erlaubte Änderung</strong> und werden hier (simuliert) vorgemerkt. Zahlungen bleiben online-only.', 'note-red');
    return '<div class="grid-2">' +
      '<section class="card" aria-label="Getränke auswählen">' +
      '<h2>Getränke bestellen ' + scenarioChip() + '</h2>' +
      memberPickerHtml('Simulierte Person (bestehendes Mitglied – keine echte Anmeldung)') +
      '<div class="searchbox field"><label for="drinkSearch" style="font-size:13px;font-weight:750;color:var(--muted)">Suche (ca. 43 Positionen)</label>' +
      '<input id="drinkSearch" type="search" placeholder="z. B. Pils, Cola, Wasser…" data-change="search" value="' + esc(UI.search) + '"></div>' +
      '<div class="drink-grid" id="drinkGrid" data-testid="drinkGrid">' + grid + '</div>' +
      '<p class="muted small" id="drinkCount" data-testid="drinkCount">Gefiltert: ' + drinks.length + ' von ' + S.drinks.length + ' Getränken.</p>' +
      offlineNote +
      '</section>' +
      '<aside class="card" aria-label="Aktueller Stand dieser Strichliste">' +
      '<h2>Aktueller Stand (Strichliste)</h2>' +
      '<div class="balance-cards" style="grid-template-columns:1fr">' +
      '<div class="balance-card"><span class="label">' + esc(m.name) + ' – Strichlisten-Stand</span>' +
      '<div class="amount" id="tallyAmount" data-testid="tallyAmount" data-cents="' + C.tallyCents(m) + '">' + eur(C.tallyCents(m)) + '</div>' +
      '<div class="hint">Getrennt von „Offene Schulden“ und „Guthaben“ – ein Stand dieser (simulierten) Strichliste, keine Zahlung.</div></div></div>' +
      note('Der Strichlisten-Stand ist NICHT die offene Schuld und NICHT eine Zahlung. Offene Schulden, Guthaben und aktueller Stand werden getrennt geführt.', 'note-green') +
      '</aside></div>';
  }

  function vKonto() {
    var m = member();
    return '<div class="grid-2">' +
      '<section class="card" aria-label="Mein Konto">' +
      '<h2>Mein Konto <span class="muted small">(simulierte Person: ' + esc(m.name) + ')</span></h2>' +
      memberPickerHtml('Simulierte Person') +
      '<div class="balance-cards">' +
      '<div class="balance-card"><span class="label">Offene Schulden</span><div class="amount" data-testid="debtAmount" data-cents="' + m.openDebtCents + '">' + eur(m.openDebtCents) + '</div><div class="hint">Gesamtstand (synthetisch) – getrennt vom Strichlisten-Stand.</div></div>' +
      '<div class="balance-card"><span class="label">Guthaben</span><div class="amount" data-testid="creditAmount" data-cents="' + m.creditCents + '">' + eur(m.creditCents) + '</div><div class="hint">Getrennt von Schulden – kein negatives Konto.</div></div>' +
      '<div class="balance-card"><span class="label">Stand Strichliste</span><div class="amount" data-testid="tallyAmount2" data-cents="' + C.tallyCents(m) + '">' + eur(C.tallyCents(m)) + '</div><div class="hint">Aktuelle (simulierte) Strichliste – keine Zahlung.</div></div>' +
      '</div>' +
      note('Drei getrennte Ansichten: <strong>Offene Schulden</strong> (offener Gesamtstand), <strong>Guthaben</strong> (separater Guthaben-Saldo) und <strong>aktueller Strichlisten-Stand</strong>. Nicht vermischen, nicht mit Zahlung gleichsetzen.') +
      '</section>' +
      '<section class="card" aria-label="Offene Zeilen">' +
      '<h2>Offene Zeilen (Strichliste)</h2>' +
      (m.openItems.length === 0
        ? '<p class="muted">Keine offenen Zeilen.</p>'
        : m.openItems.map(function (it) {
          return '<div class="item-row"><span class="it-name">' + esc(it.drinkName) + '</span><span class="it-qty">' + it.qty + ' × ' + eur(it.unitCents) + '</span><span class="num">' + eur(it.qty * it.unitCents) + '</span></div>';
        }).join('')) +
      '</section></div>';
  }

  function vEigen() {
    var m = member();
    var gates = payGates();
    var selected = C.selectedItems(S, UI.member, selList());
    var sum = C.itemsCents(selected);
    return '<div class="grid-2">' +
      '<section class="card" aria-label="Eigenzahlung">' +
      '<h2>Eigenzahlung ' + scenarioChip() + '</h2>' +
      memberPickerHtml('Simulierte Person') +
      (m.openItems.length === 0 ? '<p class="muted">Keine offenen Zeilen zur Zahlung.</p>' : m.openItems.map(function (it) {
        return itemRowHtml(it, selList().indexOf(it.iid) !== -1, UI.member);
      }).join('')) +
      '<div class="note">Ausgewählt: <strong>' + selected.length + ' Zeile(n), ' + eur(sum) + '</strong> <span class="muted small">– Summe wird wie im echten System serverseitig berechnet (hier simuliert).</span></div>' +
      '<div class="btn-row">' +
      '<button type="button" class="btn" data-action="selfpay-bar"' + (gates.bar ? '' : ' disabled') + (gates.barReason ? ' title="' + esc(gates.barReason) + '"' : '') + '>Eigenzahlung – Bar</button>' +
      '<button type="button" class="btn primary" data-action="selfpay-card"' + (gates.card ? '' : ' disabled') + (gates.cardReason ? ' title="' + esc(gates.cardReason) + '"' : '') + '>Eigenzahlung – Karte</button>' +
      '</div>' +
      (gates.cardReason ? note(esc(gates.cardReason)) : '') +
      (gates.barReason && !gates.bar ? note(esc(gates.barReason), 'note-red') : '') +
      '</section>' +
      '<section class="card" aria-label="Guthaben aufladen">' +
      '<h2>Guthaben aufladen</h2>' +
      '<p class="muted small">Aufladen ist ein Zahlungsvorgang → <strong>nur online</strong>. Offline bleiben nur Getränk-Buchungen möglich.</p>' +
      '<div class="field"><span>Betrag (EUR, Dezimalkomma)</span><input id="topupAmount" inputmode="decimal" placeholder="z. B. 10,00" data-change="topup-amount" aria-label="Aufladebetrag (EUR)"></div>' +
      '<div class="btn-row">' +
      '<button type="button" class="btn" data-action="topup-bar"' + (gates.bar ? '' : ' disabled') + '>Aufladen – Bar</button>' +
      '<button type="button" class="btn primary" data-action="topup-card"' + (gates.card ? '' : ' disabled') + '>Aufladen – Karte</button>' +
      '</div>' +
      '<p class="muted small">Guthaben nach Aufladen (simuliert): <strong id="creditNow" data-cents="' + m.creditCents + '">' + eur(m.creditCents) + '</strong></p>' +
      note('Bei PENDING/UNKNOWN wird NICHTS aufgeladen: unklare Zahlungsergebnisse rechtfertigen nie einen Guthaben- oder Bezahleingang. Ein unklarer Aufladevorgang bleibt zurückgehalten und sperrt weitere Aufladeversuche (auch Bar), bis er geklärt ist.') +
      '</section>' +
      paymentLinkCardHtml(m) +
      '</div>';
  }

  /* ---------- Mitglied: synthetischer Zahlungslink (Ziel DP-045) ---------- */
  function paymentLinkCardHtml(m) {
    var links = S.paymentLinks.filter(function (l) { return l.memberId === m.id; });
    var rows = links.length === 0 ? '<p class="muted">Noch keine Zahlungslinks für diese simulierte Person.</p>' : links.map(function (l) {
      return '<div class="item-row">' +
        '<span class="it-name">' + esc(l.id) + ' · ' + esc(m.name) + '</span>' +
        '<span class="num">' + eur(l.amountCents) + '</span>' +
        '<span>' + chip(l.status, l.status === 'offen' ? 'warn' : 'bad') + '</span>' +
        (l.status === 'offen' ? '<button type="button" class="btn small" data-action="pl-expire" data-link="' + esc(l.id) + '" aria-label="Zahlungslink ' + esc(l.id) + ' ablaufen lassen">Status: abgelaufen setzen</button>' : '') +
        '</div>';
    }).join('');
    return '<section class="card" aria-label="Zahlungslink (synthetisch)">' +
      '<h2>Zahlungslink (synthetisch) ' + chip('Ziel DP-045 (geplant)', 'open') + '</h2>' +
      '<p class="muted small">Kein Netzwerkzugriff, kein echter Link, <strong>keine Abrechnung bei Erzeugung</strong> – nur ein Statusobjekt im Arbeitsspeicher. Die offenen Zeilen und die Schuld bleiben davon unangetastet.</p>' +
      '<div class="btn-row"><button type="button" class="btn" data-action="pl-create"' + (m.openItems.length === 0 ? ' disabled title="Keine offenen Zeilen – kein Zahlungslink nötig."' : '') + '>Link für offene Zeilen erstellen (simuliert)</button></div>' +
      rows +
      note('Statuswechsel (offen → abgelaufen) ändern nichts am Guthaben und an den Schulden; es findet keine Zahlung und kein Versand statt.') +
      '</section>';
  }

  /* ---------- Veranstaltungen (namenhaft, separate Zeilen) ---------- */
  function vVeranstaltungen(who) {
    var drinkOptions = S.drinks.map(function (d) {
      return '<option value="' + d.id + '">' + esc(d.name) + ' (' + eur(d.priceCents) + ')</option>';
    }).join('');
    var memberOptions = S.members.map(function (m) {
      return '<option value="' + m.id + '"' + (m.id === UI.member ? ' selected' : '') + '>' + esc(m.name) + '</option>';
    }).join('');
    var sections = S.events.map(function (ev) {
      var rows = ev.lines.map(function (l) {
        var mm = C.memberById(S, l.memberId);
        var dd = C.drinkByName(S, l.drinkId);
        return '<tr><td>' + esc(mm ? mm.name : l.memberId) + '</td><td>' + esc(dd ? dd.name : l.drinkId) + '</td><td class="num">' + l.qty + '</td><td class="num">' + eur(l.unitCents) + '</td><td class="num">' + eur(l.qty * l.unitCents) + '</td></tr>';
      }).join('');
      var open = ev.status === 'offen';
      var form = open
        ? '<div class="field-row f3" style="margin-top:10px">' +
          '<div class="field"><span>Mitglied</span><select data-change="ev-member" aria-label="Mitglied wählen (Veranstaltung)">' + memberOptions + '</select></div>' +
          '<div class="field"><span>Getränk</span><select data-change="ev-drink" id="evDrink-' + ev.id + '" aria-label="Getränk wählen (Veranstaltung)">' + drinkOptions + '</select></div>' +
          '<div class="field"><span>Menge</span><input id="evQty-' + ev.id + '" inputmode="numeric" value="1" data-change="ev-qty" aria-label="Menge (Veranstaltung)"></div>' +
          '</div>' +
          '<div class="btn-row"><button type="button" class="btn" data-action="event-book" data-event="' + ev.id + '"' + (scenario().online ? '' : ' disabled title="Offline: Veranstaltungsbuchungen sind online-only – offline bleibt nur die normale Getränkebuchung."') + '>Buchung hinzufügen (simuliert)</button></div>'
        : note('Veranstaltung ist geschlossen – keine Buchungen mehr möglich.', 'note-red');
      return '<section class="card" aria-label="' + esc(ev.name) + '">' +
        '<h2>' + esc(ev.name) + ' ' + (open ? chip('offen', 'ok') : chip('geschlossen', 'warn')) + '</h2>' +
        '<div class="table-wrap" style="max-height:260px;overflow-y:auto"><table><thead><tr><th>Mitglied</th><th>Getränk</th><th class="num">Menge</th><th class="num">Einzelpreis</th><th class="num">Summe</th></tr></thead><tbody>' +
        (rows || '<tr><td colspan="5" class="muted">Keine Buchungen.</td></tr>') +
        '</tbody></table></div>' +
        form +
        '</section>';
    }).join('');
    return '<div>' + sections +
      note('Namenhafte Veranstaltungen führen <strong>separate Sätze/Zeilen</strong> (event-Sessions/Zeilen) – sie sind NICHT Teil der normalen Strichliste und NICHT mit Zahlung verwechselt.') +
      '</div>';
  }

  /* ---------- Kasse: Kassenstände (lange Liste) ---------- */
  function vKassen() {
    var rows = S.members.map(function (m) {
      return '<tr><td>' + esc(m.name) + '</td><td class="num">' + eur(m.openDebtCents) + '</td><td class="num">' + eur(m.creditCents) + '</td><td class="num">' + eur(C.tallyCents(m)) + '</td><td class="num">' + m.openItems.length + '</td></tr>';
    }).join('');
    var debtSum = 0, creditSum = 0, tallySum = 0;
    S.members.forEach(function (m) { debtSum += m.openDebtCents; creditSum += m.creditCents; tallySum += C.tallyCents(m); });
    return '<section class="card" aria-label="Kassenstände">' +
      '<h2>Kassenstände (alle Mitglieder, synthetisch) ' + scenarioChip() + '</h2>' +
      '<p class="muted small">Lange Liste – in engen Ansichten horizontal innerhalb der Tabelle scrollbar, die Seite selbst bleibt eng.</p>' +
      '<div class="table-wrap" style="max-height:420px;overflow-y:auto" data-testid="balancesWrap"><table><thead><tr><th>Mitglied</th><th class="num">Offene Schulden</th><th class="num">Guthaben</th><th class="num">Stand Strichliste</th><th class="num">Offene Zeilen</th></tr></thead><tbody>' +
      rows +
      '<tr class="total-row"><td>Gesamt</td><td class="num" data-testid="debtTotal" data-cents="' + debtSum + '">' + eur(debtSum) + '</td><td class="num" data-testid="creditTotal" data-cents="' + creditSum + '">' + eur(creditSum) + '</td><td class="num">' + eur(tallySum) + '</td><td class="num">–</td></tr>' +
      '</tbody></table></div>' +
      note('Offene Schulden und Guthaben sind <strong>getrennte</strong> Ansichten; der Strichlisten-Stand ist ein dritter, eigener Stand.') +
      '</section>';
  }

  /* ---------- Kasse: Abwicklung ausgewählter Zeilen ---------- */
  function vAbwicklung() {
    var m = member();
    var gates = payGates();
    var selected = C.selectedItems(S, UI.member, selList());
    var sum = C.itemsCents(selected);
    return '<section class="card" aria-label="Abwicklung">' +
      '<h2>Abwicklung ausgewählter Zeilen ' + scenarioChip() + '</h2>' +
      memberPickerHtml('Mitglied (simuliert)') +
      (m.openItems.length === 0 ? '<p class="muted">Dieses Mitglied hat keine offenen Zeilen – bitte anderes Mitglied wählen.</p>' : m.openItems.map(function (it) {
        return itemRowHtml(it, selList().indexOf(it.iid) !== -1, UI.member);
      }).join('')) +
      '<div class="note">Ausgewählt: <strong>' + selected.length + ' Zeile(n), ' + eur(sum) + '</strong> <span class="muted small">– serverseitig berechnete Summe (simuliert).</span></div>' +
      '<div class="btn-row">' +
      '<button type="button" class="btn" data-action="cashier-bar"' + (gates.bar ? '' : ' disabled') + (gates.barReason ? ' title="' + esc(gates.barReason) + '"' : '') + '>Zahlungsabwicklung – Bar</button>' +
      '<button type="button" class="btn primary" data-action="cashier-card"' + (gates.card ? '' : ' disabled') + (gates.cardReason ? ' title="' + esc(gates.cardReason) + '"' : '') + '>Zahlungsabwicklung – Karte</button>' +
      '</div>' +
      (gates.cardReason ? note('Karte: ' + esc(gates.cardReason)) : '') +
      (gates.barReason && !gates.bar ? note('Bar: ' + esc(gates.barReason), 'note-red') : '') +
      note('Finanzsperren blockieren <strong>auch Bargeld</strong>. PENDING/UNKNOWN bleiben zurückgehalten – kein erneutes Ausführen, kein „als bezahlt markieren“.') +
      '</section>';
  }

  /* ---------- Kasse: Zurückgehalten ---------- */
  function vHolds() {
    var rows = S.holds.map(function (h) {
      var mm = C.memberById(S, h.memberId);
      var zweck = h.purpose === 'topup' ? chip('Aufladen', 'warn') : 'Abwicklung';
      var zeilen = (h.itemIds && h.itemIds.length > 0) ? h.itemIds.length + ' Zeile(n)' : '– (keine Zeile)';
      return '<tr><td>' + esc(h.id) + '</td><td>' + esc(mm ? mm.name : h.memberId) + '</td><td class="num">' + eur(h.amountCents) + '</td><td>' + (h.method === 'bar' ? 'Bar' : 'Karte') + '</td><td>' + zweck + '</td>' +
        '<td>' + chip(h.status, h.status === 'UNKNOWN' ? 'bad' : 'warn') + '</td><td class="muted small">' + esc(h.reason) + '</td>' +
        '<td class="muted small">' + esc(zeilen) + '</td>' +
        '<td><button type="button" class="btn small" disabled title="Kein erneutes Ausführen unklarer Vorgänge (kein Replay).">Erneut ausführen</button></td>' +
        '<td><button type="button" class="btn small" disabled title="Unklare Zahlungsergebnisse rechtfertigen nie „bezahlt“ – auch nicht nach Zeitüberschreitung.">Als bezahlt markieren</button></td></tr>';
    }).join('');
    return '<section class="card" aria-label="Zurückgehaltene Vorgänge">' +
      '<h2>Zurückgehaltene Vorgänge ' + chip('PENDING / UNKNOWN', 'warn') + '</h2>' +
      (S.holds.length === 0 ? '<p class="muted">Keine zurückgehaltenen Vorgänge. Um welche zu erzeugen: Szenario „Karte PENDING“ oder „Karte UNKNOWN“ wählen und eine Kartenzahlung abwickeln – oder ein Guthaben-Aufladen versuchen (bleibt ebenfalls ohne Guthaben zurückgehalten).</p>' :
        '<div class="table-wrap"><table><thead><tr><th>ID</th><th>Mitglied</th><th class="num">Betrag</th><th>Weg</th><th>Zweck</th><th>Status</th><th>Grund</th><th>Zeilen</th><th>Erneut</th><th>Bezahlt?</th></tr></thead><tbody>' + rows + '</tbody></table></div>') +
      note('Eine Zeitüberschreitung macht einen Vorgang <strong>nicht bezahlt</strong>: UNKNOWN bleibt offen und zurückgehalten, bis eine dokumentierte Intervention erfolgt. PENDING-/UNKNOWN-Aufladungen gutschreiben <strong>kein Guthaben</strong> und sperren weitere Aufladeversuche (auch Bar). In dieser Simulation ist keine Freigabe ausführbar – die beiden Aktionen bleiben daher deaktiviert.', 'note-red') +
      '</section>';
  }

  /* ---------- Verwaltung: Einrichtung (geleiteter Ablauf, simuliert) ---------- */
  function setupStepsHtml(st) {
    var steps = ['1 Diagnose (simuliert)', '2 Vergabe', '3 Abgeschlossen'];
    return '<div class="stage-track" data-testid="setupSteps">' + steps.map(function (s, i) {
      return '<span class="stage ' + (i + 1 < st.step ? 'done' : i + 1 === st.step ? 'now' : '') + '">' + s + '</span>';
    }).join('') + '</div>';
  }
  function vEinrichtung() {
    var st = S.setup;
    if (!st.initialized) {
      var claimPart = st.claimIssued
        ? '<div class="field"><span>Installations-Claim (simuliert, einmalig ausgegeben)</span><input id="setupClaim" value="' + esc(st.claimToken) + '" data-change="setup-claim-input" aria-label="Installations-Claim (simuliert)"></div>'
        : '<div class="btn-row"><button type="button" class="btn accent" data-action="setup-claim">Installations-Claim ausstellen (simuliert)</button></div>';
      var diagHtml = st.step === 1
        ? '<h3>Diagnose (simuliert)</h3>' +
        '<ul style="margin:6px 0;padding-left:20px" data-testid="setupDiag">' +
        '<li>Installation: <strong>neu</strong> – es wurde noch keine Verwaltung vergeben.</li>' +
        '<li>Installations-Claim: ' + (st.claimIssued ? '<strong>ausgegeben</strong> (simuliert, einmalig)' : '<strong>nicht ausgegeben</strong> – Vergabe (Schritt 2) ist ohne gültigen Claim gesperrt.') + '</li>' +
        '<li>First-Visitor-Grant: <strong>nicht vorhanden</strong> – der erste Besucher erhält die Verwaltung NICHT.</li>' +
        '<li>Sicherer Bootstrap: <strong>Vorschlag – nicht implementiert</strong> (PO-Gate offen); dieser Ablauf demonstriert nur das Konzept.</li>' +
        '</ul>' +
        '<div class="btn-row"><button type="button" class="btn accent" data-action="setup-next">Weiter: Vergabe →</button></div>'
        : '<h3>Vergabe (Claim-basiert, simuliert)</h3>' +
        claimPart +
        '<div class="field"><span>Name der/des Administrator:in</span><input id="setupName" placeholder="z. B. Vorstand" data-change="setup-name" aria-label="Name der/des Administrator:in"></div>' +
        '<div class="field-row f2"><div class="field"><span>PIN (4 Ziffern, simuliert)</span><input id="setupPin" inputmode="numeric" maxlength="4" data-change="setup-pin" aria-label="PIN (simuliert)"></div>' +
        '<div class="field"><span>PIN wiederholen</span><input id="setupPin2" inputmode="numeric" maxlength="4" data-change="setup-pin2" aria-label="PIN wiederholen (simuliert)"></div></div>' +
        '<div class="btn-row"><button type="button" class="btn accent" data-action="setup-complete">Einrichtung abschließen (simuliert, Claim-basiert)</button>' +
        '<button type="button" class="btn" data-action="setup-prev">← Zurück: Diagnose</button></div>';
      return '<section class="card" aria-label="Geleitete Einrichtung">' +
        '<h2>Geleitete Einrichtung (simuliert) ' + chip('neue Installation', 'warn') + '</h2>' +
        setupStepsHtml(st) +
        note('Sicheres Bootstrap (Ziel, <strong>Vorschlag – nicht implementiert</strong>): Die Verwaltung wird über einen <strong>Installations-Claim</strong> vergeben, der bei der Installation einmalig erzeugt und ausbändig übergeben wäre. <strong>Der erste Besucher erhält die Verwaltung NICHT</strong> – es gibt keinen First-Visitor-Grant. Dieser Ablauf ist eine Simulation und erteilt <strong>keine Freigabe</strong> für einen sicheren Bootstrap.', 'note-red') +
        diagHtml +
        '<p class="muted small">Simuliert – keine echte Anmeldung, keine echte PIN, kein echter sicherer Claim.</p>' +
        '<div class="btn-row"><button type="button" class="btn" data-action="setup-reset">Demo: zurücksetzen</button></div>' +
        '</section>';
    }
    return '<section class="card" aria-label="Einrichtung abgeschlossen">' +
      '<h2>Einrichtung ' + chip('abgeschlossen', 'ok') + '</h2>' +
      '<p>Verwaltung besitzt: <strong>' + esc(st.adminName) + '</strong> (simuliert, über Installations-Claim vergeben – keine echte Anmeldung).</p>' +
      note('Kein First-Visitor-Grant: Wer zuerst das Browserfenster öffnet, bekommt die Verwaltung <strong>nicht</strong>. Die Vergabe folgt dem (simulierten) Installations-Claim; der sichere Bootstrap-Vorschlag ist <strong>nicht implementiert</strong> (PO-Gate offen).') +
      '<div class="btn-row"><button type="button" class="btn" data-action="setup-reset">Demo: Simulation auf neuen Zustand zurücksetzen</button></div>' +
      '</section>';
  }

  /* ---------- Verwaltung: Mitglieder & Post (nur admin) ---------- */
  function vMitglieder() {
    var rows = S.members.map(function (m) {
      return '<tr><td>' + esc(m.name) + '</td><td><input class="email-edit" value="' + esc(m.email) + '" data-change="member-email" data-member="' + m.id + '" aria-label="Private E-Mail (synthetisch) von ' + esc(m.name) + '"></td><td class="num">' + eur(m.openDebtCents) + '</td><td class="num">' + eur(m.creditCents) + '</td></tr>';
    }).join('');
    var toOptions = S.members.map(function (m) {
      return '<option value="' + m.id + '">' + esc(m.name) + ' <&lt;' + esc(m.email) + '&gt;</option>';
    }).join('');
    var mail = UI.mailPreview || null;
    return '<div class="grid-2">' +
      '<section class="card" aria-label="Mitglieder mit privater E-Mail-Adresse">' +
      '<h2>Mitglieder – private E-Mail-Adresse ' + chip('nur Verwaltungsperspektive', 'ok') + '</h2>' +
      note('Private E-Mail-Adressen sind <strong>nur in dieser simulierten Verwaltungsperspektive</strong> sichtbar. Mitglied- und Kassen-Perspektive zeigen sie nicht. Es findet kein Versand statt. E-Mail-Änderungen werden mit begrenzter Prüfung übernommen und bleiben <strong>im Arbeitsspeicher</strong> – alle Adressen sind synthetisch, es werden keine echten Kontakte angefasst.') +
      '<div class="table-wrap" style="max-height:380px;overflow-y:auto" data-testid="memberMailTable"><table><thead><tr><th>Mitglied</th><th>Private E-Mail (synthetisch)</th><th class="num">Schulden</th><th class="num">Guthaben</th></tr></thead><tbody>' + rows + '</tbody></table></div>' +
      '</section>' +
      '<section class="card" aria-label="Nachricht vorbereiten">' +
      '<h2>Nachricht vorbereiten (simuliert)</h2>' +
      '<div class="field"><span>An</span><select id="mailTo" data-change="mail-to" aria-label="Empfänger (E-Mail)">' + toOptions + '</select></div>' +
      '<div class="field"><span>Betreff</span><input id="mailSubject" data-change="mail-subject" placeholder="mind. 3 Zeichen" aria-label="Betreff"></div>' +
      '<div class="field"><span>Nachricht</span><textarea id="mailBody" data-change="mail-body" placeholder="mind. 10 Zeichen" aria-label="Nachrichtentext"></textarea></div>' +
      '<div class="btn-row"><button type="button" class="btn primary" data-action="mail-validate">Prüfen & Vorschau</button></div>' +
      (mail
        ? '<div class="pdf-sheet" style="margin-top:12px" data-testid="mailPreview"><div class="pdf-head"><strong>Vorschau (simuliert)</strong><br>An: ' + esc(mail.to) + '</div><p><strong>Betreff:</strong> ' + esc(mail.subject) + '</p><p>' + esc(mail.body).replace(/\n/g, '<br>') + '</p><p class="muted small">Kein Versand – es existiert in dieser Simulation kein E-Mail-Dienst. Validierung und Darstellung der Zieladresse nur.</p></div>'
        : '') +
      '</section></div>';
  }

  /* ---------- Verwaltung: Produkte & Preise ---------- */
  function vProdukte() {
    var rows = S.drinks.map(function (d) {
      return '<tr><td>' + esc(d.name) + '</td><td>' + esc(d.category) + '</td><td class="num">' + eur(d.costCents) + '</td><td class="num" data-testid="price-' + d.id + '">' + eur(d.priceCents) + '</td><td class="num">' + eur(d.priceCents - d.costCents) + '</td></tr>';
    }).join('');
    var options = S.drinks.map(function (d) {
      return '<option value="' + d.id + '">' + esc(d.name) + ' (aktuell ' + eur(d.priceCents) + ')</option>';
    }).join('');
    return '<section class="card" aria-label="Produkte und Preise">' +
      '<h2>Produkte & Preise ' + chip('synthetisch', 'warn') + '</h2>' +
      '<p class="muted small">EK (Einkauf) und Gewinn (VK − EK) werden aus den (simulierten) Preisen abgeleitet.</p>' +
      '<div class="table-wrap" style="max-height:380px;overflow-y:auto"><table><thead><tr><th>Produkt</th><th>Kategorie</th><th class="num">EK</th><th class="num">VK</th><th class="num">Gewinn</th></tr></thead><tbody>' + rows + '</tbody></table></div>' +
      '<div class="field-row f2" style="margin-top:12px">' +
      '<div class="field"><span>Produkt wählen</span><select id="prodPick" data-change="prod-pick" aria-label="Produkt wählen">' + options + '</select></div>' +
      '<div class="field"><span>Neuer VK (EUR, Dezimalkomma)</span><input id="prodPrice" inputmode="decimal" placeholder="z. B. 2,50" data-change="prod-price" aria-label="Neuer Verkaufspreis (EUR)"></div>' +
      '</div>' +
      '<div class="btn-row"><button type="button" class="btn" data-action="prod-save">Preis ändern (nur Simulation)</button></div>' +
      note('Nur Simulation: kein Server, kein Preis-Dienst. Änderungen wirken ausschließlich im Arbeitsspeicher dieses Mockups.') +
      '</section>';
  }

  /* ---------- Verwaltung: Veranstaltungsrechnung (Ziel DP-046) ---------- */
  function vRechnung() {
    var p = C.invPreview(S);
    var rows = p.lines.map(function (l) {
      var prov = '<span>Original: ' + l.origQty + ' × ' + eur(l.origUnitCents) + (l.discPct > 0 ? ', Rabatt ' + l.discPct + ' % (vorhanden)' : '') + '</span>';
      l.provenance.forEach(function (pr) { prov += '<span>' + esc(pr.at) + ' · ' + esc(pr.by) + ' · ' + esc(pr.change) + '</span>'; });
      return '<tr><td>' + esc(l.desc) + (l.manual ? ' ' + chip('manuell', 'warn') : '') + '</td>' +
        '<td class="num">' + l.origQty + '</td>' +
        '<td class="num">' + l.qty +
        ' <span style="white-space:nowrap"><button type="button" class="btn small" data-action="inv-minus" data-line="' + l.id + '" aria-label="Menge verringen: ' + esc(l.desc) + '">−</button>' +
        '<button type="button" class="btn small" data-action="inv-plus" data-line="' + l.id + '" aria-label="Menge erhöhen: ' + esc(l.desc) + '">+</button></span></td>' +
        '<td class="num">' + eur(l.unitCents) + '</td>' +
        '<td class="num">' + l.discPct + ' %</td>' +
        '<td class="num">' + eur(l.netCents) + '</td>' +
        '<td>' + (l.manual ? '<button type="button" class="btn small danger" data-action="inv-remove" data-line="' + l.id + '">Entfernen</button>' : '') + '</td></tr>' +
        '<tr><td colspan="7" class="provenance" style="border-bottom:1px solid var(--border);background:#fafafa">' + prov + '</td></tr>';
    }).join('');
    var csv = UI.showCSV ? C.invCSV(S) : null;
    var pdf = UI.showPDF;
    return '<div class="grid-2">' +
      '<section class="card" aria-label="Rechnungszeilen">' +
      '<h2>' + esc(p.event) + ' ' + chip('Ziel DP-046 (geplant)', 'open') + '</h2>' +
      '<p class="muted small">Menge mit −/+ anpassen: das <strong>Original bleibt erhalten</strong> und jede Anpassung wird als Nachweis (Provenienz) sichtbar. Manuelle Zeilen können ergänzt und wieder entfernt werden; Originalzeilen nicht.</p>' +
      '<div class="table-wrap"><table><thead><tr><th>Bezeichnung</th><th class="num">Original</th><th class="num">Aktuell (−/+)</th><th class="num">Einzelpreis</th><th class="num">Rabatt</th><th class="num">Netto</th><th></th></tr></thead><tbody>' + rows + '</tbody></table></div>' +
      '<h3 style="margin-top:14px">Manuelle Zeile ergänzen (additiv)</h3>' +
      '<div class="field-row f3">' +
      '<div class="field"><span>Bezeichnung</span><input id="invDesc" data-change="inv-desc" placeholder="z. B. Torte" aria-label="Bezeichnung (manuelle Zeile)"></div>' +
      '<div class="field"><span>Menge</span><input id="invQty" inputmode="numeric" value="1" data-change="inv-qty" aria-label="Menge (manuelle Zeile)"></div>' +
      '<div class="field"><span>Einzelpreis (EUR)</span><input id="invUnit" inputmode="decimal" placeholder="z. B. 3,50" data-change="inv-unit" aria-label="Einzelpreis (manuelle Zeile, EUR)"></div>' +
      '</div>' +
      '<div class="field-row f2"><div class="field"><span>Rabatt (%)</span><input id="invDisc" inputmode="numeric" value="0" data-change="inv-disc" aria-label="Rabatt (manuelle Zeile, Prozent)"></div>' +
      '<div class="field" style="align-items:end"><button type="button" class="btn" data-action="inv-add-manual">Zeile ergänzen</button></div></div>' +
      '</section>' +
      '<section class="card" aria-label="Rechnungsvorschau (synthetisch)">' +
      '<h2>Vorschau ' + chip('synthetisch – NICHT echte Server-Summen', 'warn') + '</h2>' +
      '<div class="table-wrap"><table><thead><tr><th>Zeile</th><th class="num">Menge</th><th class="num">Netto</th></tr></thead><tbody>' +
      p.lines.map(function (l) { return '<tr><td>' + esc(l.desc) + '</td><td class="num">' + l.qty + '</td><td class="num">' + eur(l.netCents) + '</td></tr>'; }).join('') +
      '<tr class="total-row"><td>Brutto</td><td class="num"></td><td class="num" data-testid="invGross" data-cents="' + p.grossCents + '">' + eur(p.grossCents) + '</td></tr>' +
      '<tr class="total-row"><td>Rabatt</td><td class="num"></td><td class="num" data-testid="invDiscTotal" data-cents="' + p.discCents + '">' + eur(p.discCents) + '</td></tr>' +
      '<tr class="total-row"><td>Netto gesamt</td><td class="num"></td><td class="num" data-testid="invNet" data-cents="' + p.netCents + '">' + eur(p.netCents) + '</td></tr>' +
      '</tbody></table></div>' +
      note('Alle Summen sind <strong>synthetische Vorschau-Summen</strong> im Arbeitsspeicher – keine echten Server-Summen. Zeilenweise gerundet; die Rundungsregel ist offen (siehe Offene Punkte). Keine Steuerposition (offen).') +
      '<div class="btn-row">' +
      '<button type="button" class="btn" data-action="inv-show-csv">CSV-Vorschau ' + (UI.showCSV ? 'verbergen' : 'anzeigen') + '</button>' +
      '<button type="button" class="btn" data-action="inv-show-pdf">PDF-Vorschau ' + (pdf ? 'verbergen' : 'anzeigen') + '</button>' +
      '</div>' +
      (csv
        ? '<pre class="csv" data-testid="csvPreview">' + esc(csv.text) + '</pre>' +
          note('CSV-Vorschau (simuliert): Trennzeichen „;“, Dezimalkomma, ' + esc(csv.encoding) + '. Es wird keine echte Datei erzeugt.')
        : '') +
      (pdf
        ? '<div class="pdf-sheet" data-testid="pdfPreview"><div class="pdf-head"><strong>' + esc(p.event) + '</strong><br>' + C.SIM_NOW + ' · Rechnungsnummer (simuliert) RL07A-0001<br><span class="muted">Vorschaudokument – kein echtes PDF</span></div>' +
          p.lines.map(function (l) { return '<div style="display:flex;justify-content:space-between;gap:8px"><span>' + esc(l.desc) + ' (' + l.qty + ' × ' + eur(l.unitCents) + (l.discPct ? ', −' + l.discPct + ' %' : '') + ')</span><strong>' + eur(l.netCents) + '</strong></div>'; }).join('') +
          '<div style="border-top:1px solid var(--border);margin-top:8px;padding-top:8px;display:flex;justify-content:space-between"><strong>Netto gesamt</strong><strong>' + eur(p.netCents) + '</strong></div>' +
          '<p class="muted small" style="margin-top:8px">PDF-Export nur simuliert – es wird keine echte Datei erzeugt. Keine Steuerposition, Rundung und Rechnungslegung offen (nicht beschlossen).</p></div>'
        : '') +
      '</section></div>';
  }

  /* ---------- Verwaltung: Berichte (getrennt) ---------- */
  function vBerichte() {
    var r = C.buildReports(S);
    return '<div class="grid-2">' +
      '<section class="card" aria-label="Bericht Offene Schulden">' +
      '<h2>Offene Schulden ' + chip('synthetisch', 'warn') + '</h2>' +
      '<div class="table-wrap" style="max-height:300px;overflow-y:auto"><table><thead><tr><th>Mitglied</th><th class="num">Offene Schulden</th></tr></thead><tbody>' +
      r.debts.rows.map(function (d) { return '<tr><td>' + esc(d.name) + '</td><td class="num">' + eur(d.cents) + '</td></tr>'; }).join('') +
      '<tr class="total-row"><td>Gesamt</td><td class="num" data-testid="repDebtTotal" data-cents="' + r.debts.totalCents + '">' + eur(r.debts.totalCents) + '</td></tr>' +
      '</tbody></table></div></section>' +
      '<section class="card" aria-label="Bericht Guthaben">' +
      '<h2>Guthaben ' + chip('synthetisch', 'warn') + '</h2>' +
      '<div class="table-wrap" style="max-height:300px;overflow-y:auto"><table><thead><tr><th>Mitglied</th><th class="num">Guthaben</th></tr></thead><tbody>' +
      r.credit.rows.map(function (c) { return '<tr><td>' + esc(c.name) + '</td><td class="num">' + eur(c.cents) + '</td></tr>'; }).join('') +
      '<tr class="total-row"><td>Gesamt</td><td class="num" data-testid="repCreditTotal" data-cents="' + r.credit.totalCents + '">' + eur(r.credit.totalCents) + '</td></tr>' +
      '</tbody></table></div></section>' +
      '<section class="card" aria-label="Bericht Einnahmen">' +
      '<h2>Einnahmen (simulierte Zahlungshistorie) ' + chip('synthetisch', 'warn') + '</h2>' +
      '<div class="table-wrap"><table><thead><tr><th>Weg</th><th class="num">Anzahl</th><th class="num">Summe</th></tr></thead><tbody>' +
      '<tr><td>Bar</td><td class="num">' + r.revenue.barCount + '</td><td class="num">' + eur(r.revenue.barCents) + '</td></tr>' +
      '<tr><td>Karte (simulierter Anbieter)</td><td class="num">' + r.revenue.karteCount + '</td><td class="num">' + eur(r.revenue.karteCents) + '</td></tr>' +
      '<tr class="total-row"><td>Gesamt</td><td class="num"></td><td class="num" data-testid="repRevenueTotal" data-cents="' + r.revenue.totalCents + '">' + eur(r.revenue.totalCents) + '</td></tr>' +
      '</tbody></table></div>' +
      '<p class="muted small">PENDING/UNKNOWN-Vorgänge erscheinen hier <strong>nicht</strong> – sie sind zurückgehalten, keine Einnahme.</p></section>' +
      '<section class="card" aria-label="Bericht Rückerstattungen">' +
      '<h2>Rückerstattungen ' + chip('synthetisch', 'warn') + '</h2>' +
      '<div class="table-wrap"><table><thead><tr><th>ID</th><th>Mitglied</th><th class="num">Betrag</th><th>Grund</th></tr></thead><tbody>' +
      r.refunds.rows.map(function (f) {
        var mm = C.memberById(S, f.member);
        return '<tr><td>' + esc(f.id) + '</td><td>' + esc(mm ? mm.name : f.member) + '</td><td class="num">' + eur(f.cents) + '</td><td class="muted small">' + esc(f.reason) + '</td></tr>';
      }).join('') +
      '<tr class="total-row"><td colspan="2">Gesamt</td><td class="num" data-testid="repRefundTotal" data-cents="' + r.refunds.totalCents + '">' + eur(r.refunds.totalCents) + '</td><td></td></tr>' +
      '</tbody></table></div>' +
      note('Rückerstattungen und Einnahmen bleiben <strong>getrennte</strong> Berichte; keine Netto-Verrechnung (Ledger-Modell offen).') + '</section></div>';
  }

  /* ---------- Verwaltung: Erinnerungen (Ziel DP-044) ---------- */
  function vErinnerungen() {
    var cfg = S.reminder;
    var res = UI.remResult || null;
    var summary = res
      ? 'Gesendet: <strong>' + res.summary.sent + '</strong> · Kühlzeit: <strong>' + res.summary.skipped_cooldown + '</strong> · unter Schwelle: <strong>' + res.summary.skipped_below + '</strong> · Fehler: <strong>' + res.summary.failed_smtp + '</strong>'
      : 'Noch kein Lauf ausgeführt.';
    var rows = res ? res.results.map(function (r) {
      var cls = r.action === 'sent' ? 'ok' : r.action === 'failed_smtp' ? 'bad' : 'warn';
      var label = r.action === 'sent' ? 'gesendet (simuliert)' : r.action === 'failed_smtp' ? 'Fehler (SMTP offline)' : r.action === 'skipped_dedupe' ? 'Dedupliziert' : r.action === 'skipped_cooldown' ? 'Kühlzeit' : 'unter Schwelle';
      return '<tr><td>' + esc(r.member.name) + '</td><td>' + chip(label, cls) + '</td><td class="muted small">' + esc(r.reason) + '</td><td class="muted small">' + (r.text ? esc(r.text) : '') + '</td></tr>';
    }).join('') : '';
    return '<div class="grid-2">' +
      '<section class="card" aria-label="Erinnerungseinstellungen">' +
      '<h2>Erinnerungen ' + chip('Ziel DP-044 (geplant)', 'open') + '</h2>' +
      '<div class="field-row f2">' +
      '<div class="field"><span>Schwelle (EUR)</span><input id="remThreshold" inputmode="decimal" value="' + (cfg.thresholdCents / 100).toFixed(2).replace('.', ',') + '" data-change="rem-threshold" aria-label="Erinnerungsschwelle (EUR)"></div>' +
      '<div class="field"><span>Kühlzeit (Tage)</span><input id="remCooldown" inputmode="numeric" value="' + cfg.cooldownDays + '" data-change="rem-cooldown" aria-label="Kühlzeit in Tagen"></div>' +
      '</div>' +
      '<div class="field"><span>Geplanter Lauf (Uhrzeit, simuliert, HH:MM)</span><input id="remSchedule" value="' + esc(cfg.schedule) + '" data-change="rem-schedule" aria-label="Geplanter Lauf (Uhrzeit)"></div>' +
      '<div class="field"><span>Vorlage (wie im echten System, simuliert)</span><input readonly value="' + esc(cfg.template) + '" aria-label="Vorlage (nur Anzeige)"></div>' +
      '<label class="item-row"><input type="checkbox" data-change="rem-smtp"' + (cfg.smtpOffline ? ' checked' : '') + ' aria-label="SMTP offline simulieren"><span class="it-name">Fehler-Szenario: SMTP (simuliert) offline – ein Versandversuch scheitert, <strong>kein automatisches Wiederholen</strong></span></label>' +
      '<label class="item-row"><input type="checkbox" data-change="rem-advanced"' + (UI.advanced ? ' checked' : '') + ' aria-label="Erweiterte Auswahl (Advanced-Modus) aktivieren"><span class="it-name"><strong>Erweiterte Auswahl (Advanced-Modus)</strong> – verbirgt <em>nur das Navigationselement</em>, bis ausdrücklich aktiviert; die Auswahl selbst wird nicht ausgeführt (Regex bleibt Vorschlag)</span></label>' +
      '<div class="btn-row"><button type="button" class="btn primary" data-action="rem-run">Vorschau-Lauf ausführen</button></div>' +
      reminderSelectionHtml() +
      '<p class="muted small">Letzter Lauf: ' + (cfg.lastRun || '–') + ' · Geplanter Lauf (simuliert): ' + C.SIM_NOW + ', ' + esc(cfg.schedule) + ' Uhr</p>' +
      note('Es wird <strong>nichts versendet</strong>: Simulation ohne E-Mail-Dienst. Dedupe verhindert doppelte Erinnerungen im selben Lauf; die Kühlzeit verhindert Wiederholungsläufe.') +
      '</section>' +
      '<section class="card" aria-label="Erinnerungsergebnis">' +
      '<h2>Ergebnis</h2><p class="muted small" data-testid="remSummary">' + summary + '</p>' +
      (res ? '<div class="table-wrap" style="max-height:380px;overflow-y:auto"><table><thead><tr><th>Mitglied</th><th>Aktion</th><th>Grund</th><th>Text (simuliert)</th></tr></thead><tbody>' + rows + '</tbody></table></div>'
        : '<p class="muted">Bitte einen Lauf ausführen, um Empfängerliste, Deduplizierung und Fehlerverhalten zu sehen.</p>') +
      '</section></div>';
  }

  /* Verbindung der (strukturierten) Auswahl mit der Erinnerungsvorschau:
     die Auswahl wird NUR über ihre Baumdaten ausgewertet – Regex bleibt
     Vorschlag und ist für einen Auswahl-Lauf unbrauchbar (nicht ausführbar). */
  function reminderSelectionHtml() {
    if (!UI.advanced) { return ''; }
    if (UI.condResult && UI.condResult.ok && UI.condResult.matches) {
      return '<div class="note" data-testid="remSelection">' +
        'Aktuelle Auswahl (strukturiert, begrenzt): <strong>' + UI.condResult.matches.length + ' von ' + S.members.length + ' Mitgliedern</strong>. ' +
        '<button type="button" class="btn small" data-action="rem-run-selected">Vorschau-Lauf nur für diese Auswahl</button></div>';
    }
    if (UI.condResult && UI.condResult.notExecutable) {
      return note(esc(UI.condResult.note) + ' Ein auf die Auswahl begrenzter Lauf ist daher <strong>nicht möglich</strong> – reguläre Ausdrücke werden hier nicht ausgeführt.', 'note-red');
    }
    return note('Advanced-Modus aktiv: für einen Lauf auf eine Auswahl begrenzt zuerst in „Erweiterte Auswahl“ eine strukturierte Auswahl ausführen (keine Regex).', 'note');
  }

  /* ---------- Verwaltung: Erweiterte Auswahl (strukturiert, begrenzt) ---------- */
  function nodeById(node, id) {
    if (node.id === id) { return node; }
    if (node.kind === 'group') {
      for (var i = 0; i < node.children.length; i++) { var r = nodeById(node.children[i], id); if (r) { return r; } }
    }
    return null;
  }
  function parentOf(node, id, parent) {
    if (node.kind === 'group') {
      for (var i = 0; i < node.children.length; i++) {
        if (node.children[i].id === id) { return node; }
        var r = parentOf(node.children[i], id, node);
        if (r) { return r; }
      }
    }
    return parent || null;
  }
  function leafCount(node) {
    if (node.kind === 'leaf') { return 1; }
    var n = 0; for (var i = 0; i < node.children.length; i++) { n += leafCount(node.children[i]); }
    return n;
  }
  function hasRegex(node) {
    if (node.kind === 'leaf') { return node.field === 'name_regex'; }
    for (var i = 0; i < node.children.length; i++) { if (hasRegex(node.children[i])) { return true; } }
    return false;
  }

  function condLeafHtml(node, d) {
    var f = C.condField(node.field);
    var fieldOpts = C.COND_FIELDS.map(function (cf) {
      return '<option value="' + cf.id + '"' + (cf.id === node.field ? ' selected' : '') + '>' + esc(cf.label) + '</option>';
    }).join('');
    var mid;
    if (f && f.kind === 'regex') {
      mid = '<div class="field"><span>Regulärer Ausdruck (nur Vorschlag)</span>' +
        '<input data-change="cond-value" data-node="' + node.id + '" maxlength="' + C.REGEX_BOUND + '" value="' + esc(node.value) + '" aria-describedby="regexNote-' + node.id + '" aria-label="Regulärer Ausdruck (nur Vorschlag)"></div>' +
        '<p class="muted small" id="regexNote-' + node.id + '">Nur Vorschlag – wird in dieser Simulation <strong>nicht ausgeführt</strong>. Maximale Länge ' + C.REGEX_BOUND + ' Zeichen, eingeschränkter Zeichensatz. Kein Code, keine Abfragesprache.</p>';
    } else {
      var opOpts = C.COND_OPS.map(function (co) {
        return '<option value="' + co.id + '"' + (co.id === node.op ? ' selected' : '') + '>' + esc(co.label) + '</option>';
      }).join('');
      var valText = typeof node.value === 'number' ? (f.kind === 'cents' ? (node.value / 100).toFixed(2).replace('.', ',') : String(node.value)) : '';
      mid = '<div class="field"><span>Vergleich</span><select data-change="cond-op" data-node="' + node.id + '" aria-label="Vergleich (Bedingung)">' + opOpts + '</select></div>' +
        '<div class="field"><span>Wert' + (f.kind === 'cents' ? ' (EUR, Dezimalkomma)' : '') + '</span><input data-change="cond-value" data-node="' + node.id + '" inputmode="decimal" value="' + esc(valText) + '" aria-label="Wert (Bedingung)"></div>';
    }
    return '<div class="cond-node leaf">' +
      '<div class="cond-head"><span class="chip">Bedingung · Tiefe ' + d + '</span>' +
      '<button type="button" class="btn small" data-action="cond-remove" data-node="' + node.id + '" aria-label="Bedingung entfernen">Entfernen</button></div>' +
      '<div class="cond-fields f3">' +
      '<div class="field"><span>Feld</span><select data-change="cond-field" data-node="' + node.id + '" aria-label="Feld (Bedingung)">' + fieldOpts + '</select></div>' + mid +
      '</div></div>';
  }

  function condGroupHtml(node, d, isRoot) {
    var canAddLeaf = (d + 1) <= C.COND_MAX_DEPTH && leafCount(UI.cond) < C.COND_MAX_LEAVES;
    var canAddGroup = (d + 1) <= C.COND_MAX_DEPTH && node.children.length < 6;
    var children = node.children.map(function (c) { return c.kind === 'group' ? condGroupHtml(c, d + 1, false) : condLeafHtml(c, d + 1); }).join('');
    return '<div class="cond-node group">' +
      '<div class="cond-head"><span class="chip">Gruppe ' + (isRoot ? '(Wurzel) ' : '') + '· Tiefe ' + d + '</span>' +
      '<span style="display:flex;gap:6px;flex-wrap:wrap">' +
      '<select data-change="cond-grop-op" data-node="' + node.id + '" aria-label="Logik dieser Gruppe">' +
      '<option value="and"' + (node.op === 'and' ? ' selected' : '') + '>UND</option>' +
      '<option value="or"' + (node.op === 'or' ? ' selected' : '') + '>ODER</option></select>' +
      (isRoot ? '' : '<button type="button" class="btn small" data-action="cond-remove" data-node="' + node.id + '" aria-label="Gruppe entfernen">Entfernen</button>') +
      '</span></div>' +
      (children || '<p class="muted small">Noch keine Unterpunkte.</p>') +
      '<div class="btn-row">' +
      '<button type="button" class="btn small" data-action="cond-add-leaf" data-node="' + node.id + '"' + (canAddLeaf ? '' : ' disabled title="Grenze erreicht (Tiefe ' + C.COND_MAX_DEPTH + ' / ' + C.COND_MAX_LEAVES + ' Bedingungen)."') + '>Bedingung hinzufügen</button>' +
      '<button type="button" class="btn small" data-action="cond-add-group" data-node="' + node.id + '"' + (canAddGroup ? '' : ' disabled title="Grenze erreicht (Tiefe ' + C.COND_MAX_DEPTH + ' / max. 6 Unterpunkte)."') + '>Gruppe hinzufügen (verschachtelt)</button>' +
      '</div></div>';
  }

  function vAuswahlen() {
    var v = C.validateConditionTree(UI.cond);
    var errors = v.ok ? '' : '<ul style="margin:6px 0 0;padding-left:20px" class="muted small">' + v.errors.map(function (e) { return '<li>' + esc(e) + '</li>'; }).join('') + '</ul>';
    var explain = v.ok ? '<div class="explain-box" data-testid="condExplain">Auswahl: ' + esc(C.explainConditionTree(UI.cond)) + '</div>' : '<div class="explain-box" data-testid="condExplain" style="opacity:.6">Auswahl noch unvollständig – siehe Hinweise.</div>';
    var resultHtml = '';
    if (UI.condResult) {
      if (UI.condResult.notExecutable) {
        resultHtml = note(esc(UI.condResult.note), 'note-red');
      } else if (!UI.condResult.ok) {
        resultHtml = note('Ausführung nicht möglich: ' + esc((UI.condResult.errors || []).join(' ')), 'note-red');
      } else {
        var names = UI.condResult.matches.map(function (id) { var mm = C.memberById(S, id); return esc(mm ? mm.name : id); });
        resultHtml = '<div class="card" data-testid="condResult" style="border-left:4px solid var(--green)"><h3>Treffer: ' + names.length + ' von ' + S.members.length + ' Mitgliedern</h3>' +
          '<div style="display:flex;flex-wrap:wrap;gap:6px">' + (names.map(function (n) { return chip(n); }).join('') || '<span class="muted">Keine Treffer.</span>') + '</div>' +
          '<p class="muted small">' + esc(UI.condResult.note || '') + '</p></div>';
      }
    }
    return '<div class="grid-2">' +
      '<section class="card" aria-label="Beditionsbaukasten">' +
      '<h2>Erweiterte Auswahl ' + chip('nur strukturiert & begrenzt', 'open') + '</h2>' +
      '<p class="muted small">Verschachtelte <strong>UND/ODER</strong>-Gruppen und einfache Feldbedingungen. Grenzen: Tiefe ' + C.COND_MAX_DEPTH + ', höchstens ' + C.COND_MAX_LEAVES + ' Bedingungen. <strong>Kein Code, keine Abfragesprache, keine Auswertung durch Einlesen von Text.</strong> Reguläre Ausdrücke sind Vorschlag und werden nicht ausgeführt.</p>' +
      condGroupHtml(UI.cond, 1, true) +
      errors +
      '</section>' +
      '<section class="card" aria-label="Erklärung und Ergebnis">' +
      '<h2>Lesbare Erklärung & Ergebnis</h2>' +
      explain +
      '<div class="btn-row"><button type="button" class="btn primary" data-action="cond-run" ' + (!v.ok ? 'disabled' : '') + '>Ausführen (simulierte Auswertung)</button></div>' +
      resultHtml +
      note('Die Auswahl wird ausschließlich über die strukturierten Baumdaten ausgewertet – nie als Text eingelesen. Der Regex-Vorschlag dient der späteren Freigabeentscheidung und bleibt ohne Wirkung.') +
      '</section></div>';
  }

  /* ---------- Verwaltung: Kartenanbieter (SumUp, simuliert) ---------- */
  function vSumup() {
    var st = C.sumupStatus(S, scenario());
    var gates = payGates();
    return '<div class="grid-2">' +
      '<section class="card" aria-label="Kartenanbieter-Status">' +
      '<h2>Kartenanbieter (SumUp) ' + scenarioChip() + '</h2>' +
      '<div class="balance-cards">' +
      '<div class="balance-card"><span class="label">Konfiguration</span><div style="margin-top:6px">' + (st.configured ? chip('vollständig (simuliert)', 'ok') : chip('unvollständig', 'warn')) + '</div></div>' +
      '<div class="balance-card"><span class="label">Bereitschaft</span><div style="margin-top:6px">' + (st.ready ? chip('bereit (simuliert)', 'ok') : chip('nicht bereit', 'warn')) + '</div></div>' +
      '<div class="balance-card"><span class="label">Verifiziert</span><div style="margin-top:6px">' + chip('nein – kein echter Anbieter', 'bad') + '</div><div class="hint">Verifizierung findet in der Simulation nicht statt und wird nicht vorgegeben.</div></div>' +
      '</div>' +
      '<div class="note" style="font-family:ui-monospace,Consolas,monospace;font-size:16px" data-testid="sumupMask">' + st.maskedKey + '</div>' +
      note('Echte Zugangsdaten oder Schlüssel werden <strong>nicht</strong> in diesem Formular eingegeben – die Maske ist Deko der Simulation. Im echten System: serverseitig geschützte Geheimnisse, keine Klartext-Einstellung, keine Antwort mit gespeicherten Geheimnissen.', 'note-red') +
      '<div class="btn-row">' +
      '<button type="button" class="btn" data-action="sumup-configure">' + (st.configured ? 'Simulierte Konfiguration zurücksetzen' : 'Konfiguration (simuliert) als vollständig markieren') + '</button>' +
      '</div>' +
      '</section>' +
      '<section class="card" aria-label="Diagnose und Steuerung">' +
      '<h2>Diagnose</h2>' +
      '<p data-testid="sumupNote">' + esc(st.note) + '</p>' +
      note('Konfiguration ≠ Bereitschaft ≠ Zahlungsfähigkeit. Nicht verifiziert bedeutet: keine Kartenzahlung, keine Self-Pay, keine Gebühren-/Rundungssteuerung – und keine Kartenerstellung aufrufbar.') +
      '<div class="field-row f2">' +
      '<div class="field"><span>Gebühren-Regelung (%)</span><input id="sumupFee" inputmode="decimal" placeholder="z. B. 1,5" ' + (st.ready ? '' : 'disabled') + ' aria-describedby="sumupFeeNote" aria-label="Gebühren-Regelung (Prozent)"></div>' +
      '<div class="field"><span>Rundungsregel (Cent)</span><input id="sumupRound" inputmode="numeric" placeholder="z. B. 0" ' + (st.ready ? '' : 'disabled') + ' aria-describedby="sumupFeeNote" aria-label="Rundungsregel (Cent)"></div>' +
      '</div>' +
      '<p class="muted small" id="sumupFeeNote">' + (st.ready ? 'In der Simulation freigegeben – wirksam ist nichts.' : 'Gesperrt, solange der Anbieter nicht bereit ist: inkomplett/inaktiv/nicht verf\u00fcgbar bedeutet keine normalen Steuerungen.') + '</p>' +
      '<p class="muted small">Kartenzahlung aktuell: ' + (gates.card ? chip('verfügbar (simuliert)', 'ok') : chip('nicht verfügbar', 'warn')) + ' · Bargeld: ' + (gates.bar ? chip('verfügbar', 'ok') : chip('gesperrt', 'warn')) + '</p>' +
      '</section></div>';
  }

  /* ---------- Verwaltung: Sicherung / Wiederherstellung ---------- */
  function vSicherung() {
    var b = S.backup;
    var order = ['idle', 'backed_up', 'prepared', 'reconciled', 'activated'];
    var labels = ['Start', 'Sicherung', 'Vorbereitung', 'Vergleich', 'Aktiviert'];
    var idx = order.indexOf(b.stage);
    var track = order.map(function (s, i) {
      return '<span class="stage ' + (i < idx ? 'done' : i === idx ? 'now' : '') + '">' + labels[i] + '</span>';
    }).join('');
    var canTake = b.stage === 'idle';
    var canPost = (b.stage === 'backed_up' || b.stage === 'prepared' || b.stage === 'reconciled') && !b.activated;
    var canPrepare = b.stage === 'backed_up';
    var canReconcile = b.stage === 'prepared';
    var canActivate = b.reconciled && !b.activated;
    return '<section class="card" aria-label="Sicherung und Wiederherstellung">' +
      '<h2>Sicherung & Wiederherstellung ' + chip('Konzept, simuliert', 'open') + '</h2>' +
      '<div class="stage-track" data-testid="backupStages">' + track + '</div>' +
      '<div class="field-row f2">' +
      '<div class="field"><span>Sicherungs-Wurzel (separat, simuliert)</span><input readonly value="' + esc(b.rootA) + '" aria-label="Sicherungs-Wurzel"></div>' +
      '<div class="field"><span>Laufende Anwendung (simuliert)</span><input readonly value="' + esc(b.rootB) + '" aria-label="Laufende Anwendung"></div>' +
      '</div>' +
      '<p class="muted small">Sicherungspunkt: ' + (b.point || '–') + '</p>' +
      '<div class="btn-row">' +
      '<button type="button" class="btn" data-action="backup-take"' + (canTake ? '' : ' disabled') + '>Sicherung anlegen (simuliert)</button>' +
      '<button type="button" class="btn" data-action="backup-post"' + (canPost ? '' : ' disabled') + '>Demo: nachlaufende Aktivität hinzufügen</button>' +
      '<button type="button" class="btn" data-action="backup-prepare"' + (canPrepare ? '' : ' disabled') + '>Wiederherstellung vorbereiten</button>' +
      '<button type="button" class="btn" data-action="backup-reconcile"' + (canReconcile ? '' : ' disabled') + '>Vergleich (Reconcile) ausführen</button>' +
      '<button type="button" class="btn accent" data-action="backup-activate"' + (canActivate ? '' : ' disabled title="Gesperrt, bis der Vergleich (Reconcile) abgeschlossen ist."') + '>Wiederherstellung aktivieren (simuliert)</button>' +
      '</div>' +
      '<h3>Nachlaufende Aktivitäten seit Sicherungspunkt (bleiben in Wurzel B)</h3>' +
      (b.postBackup.length === 0 ? '<p class="muted">Noch keine nachlaufenden Aktivitäten.</p>' :
        '<ul style="margin:6px 0;padding-left:20px" class="muted small">' + b.postBackup.map(function (p) { return '<li>' + esc(p.at) + ' – ' + esc(p.label) + '</li>'; }).join('') + '</ul>') +
      (b.activated ? note(esc(b.activatedNote), 'note-green') :
        note('Konzept: Wiederherstellung läuft auf einen <strong>isolierten neuen Zustand</strong> aus Wurzel A. Der alte Zustand und alle <strong>nachlaufenden finanziellen Aktivitäten</strong> (Wurzel B) bleiben erhalten und sind <strong>unabhängig wiederherstellbar</strong> – erst nach Vergleich/Reconcile ist eine Aktivierung denkbar. Die Aktivierung selbst erteilt keine Host-Ersatz-Genehmigung.')) +
      '</section>';
  }

  /* ---------- Verwaltung: Update-Bereitschaft ---------- */
  function vUpdate() {
    var r = C.updateReadiness(S);
    return '<section class="card" aria-label="Update-Bereitschaft">' +
      '<h2>Update-Bereitschaft ' + (r.ready ? chip('bereit (simuliert)', 'ok') : chip('nicht bereit (simuliert)', 'warn')) + '</h2>' +
      '<ul style="margin:8px 0;padding-left:20px" data-testid="updateItems">' +
      r.items.map(function (i) { return '<li>' + esc(i.label) + ' ' + (i.ok ? chip('ja', 'ok') : chip('nein / ausstehend', 'bad')) + '</li>'; }).join('') +
      '</ul>' +
      note(esc(r.note), 'note-red') +
      '<p>Container-/Host-Ersatz-Genehmigung: <strong>KEINE</strong> (mayReplaceHost = ' + r.mayReplaceHost + '). Bereitschaft ist eine Checkliste, keine Erlaubnis.</p>' +
      '</section>';
  }

  /* ---------- Aktionen ---------- */
  function runSettle(method, label) {
    var iids = selList().slice();
    if (iids.length === 0) { toast('Zuerst mindestens eine Zeile auswählen.', 'err'); return; }
    var r = C.settleItems(S, UI.member, iids, method, scenario());
    if (!r.ok) { toast(r.error, 'err'); render(); return; }
    if (r.status === 'paid') {
      toast(label + ': ' + eur(r.amountCents) + ' – ' + r.reason, 'ok');
      UI.sel[UI.member] = [];
    } else {
      toast(label + ': ' + r.status.toUpperCase() + ' – ' + r.reason + ' ' + (r.note || ''), 'err');
    }
    render();
  }
  function runTopup(method) {
    var el = document.getElementById('topupAmount');
    var cents = C.parseDecimalComma(el ? el.value : '');
    if (cents === null || cents <= 0) { toast('Betrag unlesbar – Beispiel: „10,00“.', 'err'); return; }
    var r = C.topUp(S, UI.member, cents, method, scenario());
    if (r.ok) { toast('Guthaben erhöht (simuliert): ' + eur(r.credit) + ' – ' + r.reason, 'ok'); if (el) { el.value = ''; } }
    else if (r.held) { toast('Vorgang ' + r.holdId + ' zurückgehalten: ' + r.note, 'err'); }
    else { toast(r.error, 'err'); }
    render();
  }
  function runMailValidate() {
    var toEl = document.getElementById('mailTo');
    var subEl = document.getElementById('mailSubject');
    var bodyEl = document.getElementById('mailBody');
    var m = C.memberById(S, toEl ? toEl.value : '');
    var subject = subEl ? subEl.value.trim() : '';
    var body = bodyEl ? bodyEl.value : '';
    var errs = [];
    if (!m) { errs.push('Empfänger wählen.'); }
    if (subject.length < 3) { errs.push('Betreff: mind. 3 Zeichen.'); }
    if (body.length < 10) { errs.push('Nachricht: mind. 10 Zeichen.'); }
    if (errs.length > 0) { toast('Validierung fehlgeschlagen: ' + errs.join(' '), 'err'); UI.mailPreview = null; render(); return; }
    UI.mailPreview = { to: m.name + ' <' + m.email + '>', subject: subject, body: body };
    toast('Validierung bestanden – Vorschau erzeugt (kein Versand).', 'ok');
    render();
  }
  function runProdSave() {
    var pick = document.getElementById('prodPick');
    var price = document.getElementById('prodPrice');
    var d = C.drinkByName(S, pick ? pick.value : '');
    var cents = C.parseDecimalComma(price ? price.value : '');
    if (!d) { toast('Produkt wählen.', 'err'); return; }
    if (cents === null || cents <= 0 || cents > 1000000) { toast('Preis unlesbar oder unplausibel – Beispiel: „2,50“.', 'err'); return; }
    d.priceCents = cents;
    toast('VK für „' + d.name + '“ geändert auf ' + eur(cents) + ' (nur Simulation).', 'ok');
    render();
  }
  function runInvAddManual() {
    var desc = document.getElementById('invDesc').value;
    var qty = parseInt(document.getElementById('invQty').value, 10);
    var unit = C.parseDecimalComma(document.getElementById('invUnit').value);
    var disc = parseInt(document.getElementById('invDisc').value, 10);
    var r = C.invAddManual(S, desc, qty, unit, isNaN(disc) ? 0 : disc);
    if (!r.ok) { toast(r.error, 'err'); return; }
    toast('Manuelle Zeile ergänzt (Originalzeilen bleiben unangetastet).', 'ok');
    render();
  }
  function runRem() {
    UI.remResult = C.runReminders(S);
    toast('Vorschau-Lauf abgeschlossen (simuliert, kein Versand).', 'ok');
    render();
  }
  function runCond() {
    UI.condResult = C.runConditionSelection(S, UI.cond);
    render();
  }
  function condMutate(fn) { fn(); render(); }

  /* Aktionen, die den Anwendungszustand S ändern (Zahlungen, Buchungen,
     Preise, Rechnung, Erinnerungen, Verwaltung …). Offline ist NUR die
     gewöhnliche Getränkebuchung erlaubt – alle übrigen Änderungen werden
     hier ausdrücklich abgelehnt. Navigation, Darstellungen und Vorschauen
     (lesen/previewen) bleiben offline möglich. */
  var MUTATIONS = ['selfpay-bar', 'selfpay-card', 'cashier-bar', 'cashier-card', 'topup-bar', 'topup-card', 'event-book', 'prod-save', 'inv-plus', 'inv-minus', 'inv-remove', 'inv-add-manual', 'rem-run', 'rem-run-selected', 'sumup-configure', 'backup-take', 'backup-post', 'backup-prepare', 'backup-reconcile', 'backup-activate', 'setup-reset', 'setup-claim', 'setup-complete', 'setup-next', 'setup-prev', 'pl-create', 'pl-expire'];
  function offlineReject(what) {
    if (!scenario().online) {
      toast('Offline: „' + what + '“ ist eine Änderung und bleibt online-only. Offline bleibt nur die gewöhnliche Getränkebuchung eines Mitglieds möglich.', 'err');
      render();
      return true;
    }
    return false;
  }
  function onAction(action, el) {
    var attr = el.getAttribute('data-node') || el.getAttribute('data-line') || el.getAttribute('data-drink') || el.getAttribute('data-event') || el.getAttribute('data-link') || el.getAttribute('data-view') || '';
    if (MUTATIONS.indexOf(action) !== -1 && offlineReject(action)) { return; }
    if (action === 'nav') { UI.view = attr; UI.condResult = null; UI.mailPreview = null; render(); return; }
    if (action === 'book') {
      var d = C.drinkByName(S, attr);
      var r = C.bookDrink(S, UI.member, attr);
      if (r.ok) { toast('Gebucht (simuliert, offline-fähige Buchung): ' + (d ? d.name : attr) + '.', 'ok'); }
      else { toast(r.error, 'err'); }
      render();
      return;
    }
    if (action === 'selfpay-bar') { runSettle('bar', 'Eigenzahlung'); return; }
    if (action === 'selfpay-card') { runSettle('karte', 'Eigenzahlung'); return; }
    if (action === 'cashier-bar') { runSettle('bar', 'Abwicklung'); return; }
    if (action === 'cashier-card') { runSettle('karte', 'Abwicklung'); return; }
    if (action === 'topup-bar') { runTopup('bar'); return; }
    if (action === 'topup-card') { runTopup('karte'); return; }
    if (action === 'event-book') {
      var card = el.closest('section');
      var mSel = card ? card.querySelector('[data-change="ev-member"]') : null;
      var dSel = card ? card.querySelector('[data-change="ev-drink"]') : null;
      var qIn = document.getElementById('evQty-' + attr);
      var qty = parseInt(qIn ? qIn.value : '1', 10);
      var r2 = C.eventAddBooking(S, attr, mSel ? mSel.value : UI.member, dSel ? dSel.value : S.drinks[0].id, isNaN(qty) ? 1 : qty, scenario());
      toast(r2.ok ? 'Buchung zur Veranstaltung hinzugefügt (simuliert, separate Zeile).' : r2.error, r2.ok ? 'ok' : 'err');
      render();
      return;
    }
    if (action === 'mail-validate') { runMailValidate(); return; }
    if (action === 'prod-save') { runProdSave(); return; }
    if (action === 'inv-plus') { var r3 = C.invAdjustQty(S, attr, 1); if (r3.ok && r3.changed) { toast('Menge erhöht – Original und Anpassungsnachweis bleiben sichtbar.', 'ok'); } render(); return; }
    if (action === 'inv-minus') { var r4 = C.invAdjustQty(S, attr, -1); if (r4.ok && r4.changed) { toast('Menge verringert – Original bleibt erhalten.', 'ok'); } render(); return; }
    if (action === 'inv-remove') { var r5 = C.invRemoveManual(S, attr); toast(r5.ok ? 'Manuelle Zeile entfernt.' : r5.error, r5.ok ? 'ok' : 'err'); render(); return; }
    if (action === 'inv-add-manual') { runInvAddManual(); return; }
    if (action === 'inv-show-csv') { UI.showCSV = !UI.showCSV; UI.showPDF = false; render(); return; }
    if (action === 'inv-show-pdf') { UI.showPDF = !UI.showPDF; UI.showCSV = false; render(); return; }
    if (action === 'rem-run') { runRem(); return; }
    if (action === 'rem-run-selected') {
      if (!UI.condResult || !UI.condResult.ok || !UI.condResult.matches) {
        toast('Zuerst in „Erweiterte Auswahl“ eine gültige strukturierte Auswahl ausführen (keine Regex).', 'err');
        return;
      }
      UI.remResult = C.runReminders(S, UI.condResult.matches.slice());
      toast('Vorschau-Lauf auf die aktuelle Auswahl begrenzt (simuliert, kein Versand).', 'ok');
      render();
      return;
    }
    if (action === 'pl-create') {
      var plc = C.paymentLinkCreate(S, UI.member);
      toast(plc.ok ? 'Zahlungslink (synthetisch) erstellt: ' + plc.link.id + ' für ' + eur(plc.link.amountCents) + ' – kein Netzwerkzugriff, keine Abrechnung bei Erzeugung.' : plc.error, plc.ok ? 'ok' : 'err');
      render();
      return;
    }
    if (action === 'pl-expire') {
      var ple = C.paymentLinkExpire(S, attr);
      toast(ple.ok ? 'Zahlungslink ' + attr + ' auf „abgelaufen“ gesetzt (simuliert) – dadurch erfolgt KEINE Abrechnung.' : ple.error, ple.ok ? 'ok' : 'err');
      render();
      return;
    }
    if (action === 'cond-run') { runCond(); return; }
    if (action === 'cond-add-leaf') {
      var g1 = nodeById(UI.cond, attr);
      UI.condSeq += 1;
      g1.children.push({ kind: 'leaf', id: 'n' + UI.condSeq, field: 'open_debt', op: '>', value: 2000 });
      render();
      return;
    }
    if (action === 'cond-add-group') {
      var g2 = nodeById(UI.cond, attr);
      UI.condSeq += 1;
      g2.children.push({ kind: 'group', op: 'or', id: 'n' + UI.condSeq, children: [] });
      render();
      return;
    }
    if (action === 'cond-remove') {
      var p = parentOf(UI.cond, attr, null);
      p.children = p.children.filter(function (c) { return c.id !== attr; });
      render();
      return;
    }
    if (action === 'sumup-configure') { S.sumup.simulatedConfigured = !S.sumup.simulatedConfigured; toast('Kartenanbieter-Status (simuliert) aktualisiert – kein echter Anbieter.', 'ok'); render(); return; }
    if (action === 'backup-take') { var b1 = C.backupTake(S); toast(b1.ok ? 'Sicherungspunkt angelegt (simuliert): ' + b1.point : b1.error, b1.ok ? 'ok' : 'err'); render(); return; }
    if (action === 'backup-post') {
      var labels = ['Getränkebuchung (simuliert)', 'Barzahlung (simuliert)', 'Kartenzahlung (simuliert)', 'Korrektur (simuliert)'];
      var b2 = C.backupAddPostActivity(S, labels[S.backup.postBackup.length % labels.length]);
      toast(b2.ok ? 'Nachlaufende Aktivität ergänzt (Wurzel B, simuliert): ' + b2.count + ' gesamt.' : b2.error, b2.ok ? 'ok' : 'err');
      render();
      return;
    }
    if (action === 'backup-prepare') { var b3 = C.backupPrepare(S); toast(b3.ok ? 'Wiederherstellung auf isolierten neuen Zustand vorbereitet (simuliert).' : b3.error, b3.ok ? 'ok' : 'err'); render(); return; }
    if (action === 'backup-reconcile') { var b4 = C.backupReconcile(S); toast(b4.ok ? 'Vergleich abgeschlossen (simuliert): ' + b4.preserved + ' nachlaufende(n) Aktivität(en) bleiben in Wurzel B.' : b4.error, b4.ok ? 'ok' : 'err'); render(); return; }
    if (action === 'backup-activate') { var b5 = C.backupActivate(S); toast(b5.ok ? 'Wiederherstellung aktiviert (simuliert) – alte und nachlaufende Aktivitäten verbleiben in Wurzel B.' : b5.error, b5.ok ? 'ok' : 'err'); render(); return; }
    if (action === 'setup-next') {
      var sn = C.setupGoToStep(S, S.setup.step + 1);
      toast(sn.ok ? 'Geleiteter Schritt: Vergabe (simuliert).' : sn.error, sn.ok ? 'ok' : 'err');
      render();
      return;
    }
    if (action === 'setup-prev') {
      var sp = C.setupGoToStep(S, S.setup.step - 1);
      toast(sp.ok ? 'Geleiteter Schritt: Diagnose (simuliert).' : sp.error, sp.ok ? 'ok' : 'err');
      render();
      return;
    }
    if (action === 'setup-reset') { C.setupReset(S); toast('Demo: Simulation auf neuen Zustand zurückgesetzt (simuliert).', 'ok'); render(); return; }
    if (action === 'setup-claim') {
      var cl = C.setupIssueClaim(S);
      toast(cl.ok ? 'Installations-Claim (simuliert) ausgegeben: ' + cl.token + ' – im echten Konzept ausbändig übergeben, nicht an den ersten Besucher.' : cl.error, cl.ok ? 'ok' : 'err');
      render();
      return;
    }
    if (action === 'setup-complete') {
      var nm = document.getElementById('setupName');
      var clEl = document.getElementById('setupClaim');
      var p1 = document.getElementById('setupPin');
      var p2 = document.getElementById('setupPin2');
      var r6 = C.setupComplete(S, nm ? nm.value : '', clEl ? clEl.value : '', p1 ? p1.value : '', p2 ? p2.value : '');
      toast(r6.ok ? 'Einrichtung abgeschlossen (simuliert) – Vergabe über Installations-Claim, nicht per First-Visitor.' : r6.error, r6.ok ? 'ok' : 'err');
      render();
      return;
    }
    toast('Unbekannte Aktion: ' + action, 'err');
  }

  /* ---------- Änderungen ---------- */
  function renderDrinkGrid() {
    var grid = document.getElementById('drinkGrid');
    var count = document.getElementById('drinkCount');
    if (!grid) { render(); return; }
    var q = UI.search.trim().toLowerCase();
    var drinks = S.drinks.filter(function (d) { return q === '' || d.name.toLowerCase().indexOf(q) !== -1; });
    grid.innerHTML = drinks.length === 0
      ? '<p class="muted">Keine Getränke gefunden für „' + esc(UI.search) + '“.</p>'
      : drinks.map(function (d) {
        return '<div class="drink-tile">' +
          '<span class="name">' + esc(d.name) + '<span class="price"> · ' + esc(d.category) + ' · ' + eur(d.priceCents) + '</span></span>' +
          '<button type="button" class="btn small" data-action="book" data-drink="' + d.id + '" aria-label="' + esc(d.name) + ' buchen">Buchen</button>' +
          '</div>';
      }).join('');
    if (count) { count.textContent = 'Gefiltert: ' + drinks.length + ' von ' + S.drinks.length + ' Getränken.'; }
  }

  function onChange(name, el) {
    if (name === 'role') {
      UI.role = el.value;
      UI.view = NAV[UI.role][0][0];
      UI.condResult = null;
      UI.mailPreview = null;
      render();
      return;
    }
    if (name === 'scenario') {
      UI.scenario = el.value;
      toast('Szenario (simuliert): ' + scenario().label, 'ok');
      render();
      return;
    }
    if (name === 'member-pick') {
      UI.member = el.value;
      if (!UI.sel[UI.member]) { UI.sel[UI.member] = []; }
      UI.condResult = null;
      render();
      return;
    }
    if (name === 'search') { return; /* läuft über input-Listener */ }
    if (name === 'item-sel') { toggleSel(el.getAttribute('data-iid')); render(); return; }
    if (name === 'rem-threshold') {
      if (offlineReject('Erinnerungsschwelle ändern')) { return; }
      var c1 = C.parseDecimalComma(el.value);
      if (c1 !== null && c1 >= 0) { S.reminder.thresholdCents = c1; toast('Erinnerungsschwelle: ' + eur(c1) + ' (simuliert).', 'ok'); }
      else { toast('Schwelle unlesbar – z. B. „25,00“.', 'err'); }
      render();
      return;
    }
    if (name === 'rem-cooldown') {
      if (offlineReject('Kühlzeit ändern')) { return; }
      var d1 = parseInt(el.value, 10);
      if (!isNaN(d1) && d1 >= 0 && d1 <= 365) { S.reminder.cooldownDays = d1; toast('Kühlzeit: ' + d1 + ' Tag(e) (simuliert).', 'ok'); }
      else { toast('Kühlzeit unlesbar – 0 bis 365 Tage.', 'err'); }
      render();
      return;
    }
    if (name === 'rem-schedule') {
      if (offlineReject('Geplanten Lauf ändern')) { return; }
      if (C.reminderScheduleValid(el.value)) { S.reminder.schedule = el.value; toast('Geplanter Lauf (simuliert): ' + el.value + ' Uhr.', 'ok'); }
      else { toast('Ungültige Uhrzeit – Format HH:MM, z. B. „18:00“.', 'err'); }
      render();
      return;
    }
    if (name === 'rem-smtp') {
      if (offlineReject('Fehler-Szenario ändern')) { return; }
      S.reminder.smtpOffline = el.checked; toast(S.reminder.smtpOffline ? 'SMTP (simuliert) offline – Fehler-Szenario aktiv.' : 'SMTP (simuliert) wieder erreichbar.', S.reminder.smtpOffline ? 'err' : 'ok'); render(); return;
    }
    if (name === 'rem-advanced') {
      /* Nur ein View-Schalter: blendet das Navigationselement ein/aus,
         ändert aber keine Daten und keine Rechte. */
      UI.advanced = el.checked;
      toast(UI.advanced ? 'Advanced-Modus aktiviert – „Erweiterte Auswahl“ ist in der Navigation sichtbar.' : 'Advanced-Modus deaktiviert – „Erweiterte Auswahl“ wird wieder ausgeblendet.', 'ok');
      render();
      return;
    }
    if (name === 'member-email') {
      if (offlineReject('E-Mail-Adresse ändern')) { return; }
      var mm = C.memberById(S, el.getAttribute('data-member'));
      var ve = C.validateEmail(el.value);
      if (!mm) { render(); return; }
      if (!ve.ok) { toast('E-Mail ungültig: ' + ve.error + ' – Eingabe verworfen.', 'err'); render(); return; }
      if (mm.email !== ve.value) {
        mm.email = ve.value;
        toast('E-Mail (synthetisch) übernommen und im Arbeitsspeicher gespeichert – kein echter Kontakt, kein Versand.', 'ok');
      }
      render();
      return;
    }
    if (name === 'cond-grop-op') {
      var n1 = nodeById(UI.cond, el.getAttribute('data-node'));
      if (n1) { n1.op = el.value; }
      UI.condResult = null;
      render();
      return;
    }
    if (name === 'cond-field') {
      var n2 = nodeById(UI.cond, el.getAttribute('data-node'));
      if (n2) { n2.field = el.value; n2.op = '>'; n2.value = n2.field === 'name_regex' ? '' : n2.field === 'credit' ? 500 : n2.field === 'open_drinks' ? 1 : n2.field === 'last_active_days' ? 7 : 2000; }
      UI.condResult = null;
      render();
      return;
    }
    if (name === 'cond-op') {
      var n3 = nodeById(UI.cond, el.getAttribute('data-node'));
      if (n3) { n3.op = el.value; }
      UI.condResult = null;
      render();
      return;
    }
    if (name === 'cond-value') {
      var n4 = nodeById(UI.cond, el.getAttribute('data-node'));
      if (n4) {
        if (n4.field === 'name_regex') { n4.value = el.value; }
        else if (n4.field === 'open_debt' || n4.field === 'credit') { n4.value = C.parseDecimalComma(el.value) === null ? -1 : C.parseDecimalComma(el.value); }
        else { var iv = parseInt(el.value, 10); n4.value = isNaN(iv) ? -1 : iv; }
      }
      UI.condResult = null;
      render();
      return;
    }
  }

  /* ---------- Start ---------- */
  function init() {
    var scSel = document.getElementById('scenarioSelect');
    scSel.innerHTML = C.SCENARIOS.map(function (s) {
      return '<option value="' + s.id + '">' + esc(s.label) + '</option>';
    }).join('');
    scSel.addEventListener('change', function () { onChange('scenario', scSel); });
    document.getElementById('roleSelect').addEventListener('change', function (e) { onChange('role', e.target); });
    document.addEventListener('click', function (e) {
      var target = e.target;
      if (!target || !target.closest) { return; }
      var el = target.closest('[data-action]');
      if (!el || el.disabled === true) { return; }
      onAction(el.getAttribute('data-action'), el);
    });
    document.addEventListener('change', function (e) {
      var t = e.target;
      if (!t || !t.closest) { return; }
      var el = t.closest('[data-change]');
      if (el) { onChange(el.getAttribute('data-change'), el); }
    });
    document.addEventListener('input', function (e) {
      var t = e.target;
      if (!t || !t.closest) { return; }
      if (t.closest('[data-change="search"]')) { UI.search = t.value; renderDrinkGrid(); }
    });
    document.getElementById('bannerIssuesLink').addEventListener('click', function () {
      document.getElementById('openIssuesDetails').open = true;
      document.getElementById('openIssues').scrollIntoView({ behavior: 'auto', block: 'start' });
    });
    UI.cond = { kind: 'group', op: 'and', id: 'g0', children: [{ kind: 'leaf', id: 'n1', field: 'open_debt', op: '>', value: 2000 }] };
    render();
  }

  /* Test-/Debug-Hilfe (nur Arbeitsspeicher, kein Speicher). */
  window.RL07a = {
    state: S,
    ui: UI,
    core: C,
    render: render,
    reset: function () {
      S = C.createInitialState();
      UI.role = 'member';
      UI.member = 'm01';
      UI.scenario = 'online-ready';
      UI.view = 'bestellung';
      UI.search = '';
      UI.sel = {};
      UI.condResult = null;
      UI.mailPreview = null;
      UI.remResult = null;
      UI.showCSV = false;
      UI.showPDF = false;
      UI.advanced = false;
      UI.condSeq = 1;
      UI.cond = { kind: 'group', op: 'and', id: 'g0', children: [{ kind: 'leaf', id: 'n1', field: 'open_debt', op: '>', value: 2000 }] };
      document.getElementById('roleSelect').value = 'member';
      document.getElementById('scenarioSelect').value = 'online-ready';
      render();
    }
  };

  if (document.readyState === 'loading') { document.addEventListener('DOMContentLoaded', init); } else { init(); }
})();
