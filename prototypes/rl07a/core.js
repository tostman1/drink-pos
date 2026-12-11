/*
 * RL-07a isoliertes Prototyp-Modul (Kern-Logik)
 * ------------------------------------------------------------------
 * Reine Logik ohne DOM, ohne Netzwerkzugriff, ohne Browser-Speicher.
 * Alle Daten sind synthetisch und leben nur im Arbeitsspeicher.
 * Wird von index.html / selftest.html (Browser) und verify/verify.mjs (Node)
 * verwendet. Keine echten Personen, keine echten Betr\u00e4ge aus Produktion.
 */
(function (global, factory) {
  'use strict';
  var api = factory();
  if (typeof module !== 'undefined' && module.exports) { module.exports = api; }
  if (global) { global.RL07aCore = api; }
})(typeof globalThis !== 'undefined' ? globalThis : (typeof self !== 'undefined' ? self : this), function () {
  'use strict';

  /* Feststehender Simulations-Tag (deterministisch, kein echter Zeitstempel). */
  var SIM_NOW = '2026-12-11';

  /* ------------------------------------------------------------------ *
   * Geld
   * ------------------------------------------------------------------ */
  function fmtEUR(cents) {
    var c = Math.round(cents || 0);
    var sign = c < 0 ? '-' : '';
    var abs = Math.abs(c);
    var euro = Math.floor(abs / 100);
    var rest = abs % 100;
    var e = String(euro);
    var grouped = '';
    while (e.length > 3) { grouped = '.' + e.slice(-3) + grouped; e = e.slice(0, -3); }
    grouped = e + grouped;
    return sign + grouped + ',' + (rest < 10 ? '0' : '') + rest + '\u00a0\u20ac';
  }

  function fmtNum(n) { return String(Math.round(n || 0)); }

  /* Deutsche Dezimalkomma-Eingabe: "1,20", "12,5", "1.234,56", "5" -> Cent-Wert. */
  function parseDecimalComma(input) {
    if (typeof input !== 'string') { return null; }
    var s = input.trim().replace(/[\s\u00a0]/g, '');
    if (s === '') { return null; }
    if (/^[0-9]{1,3}(\.[0-9]{3})*(,[0-9]{1,2})?$/.test(s)) { s = s.replace(/\./g, '').replace(',', '.'); }
    else if (/^[0-9]+(,[0-9]{1,2})?$/.test(s)) { s = s.replace(',', '.'); }
    else if (/^[0-9]+(\.[0-9]{1,2})?$/.test(s)) { /* Punkt als Dezimalzeichen toleriert */ }
    else { return null; }
    if (!/^[0-9]+(\.[0-9]{1,2})?$/.test(s)) { return null; }
    return Math.round(parseFloat(s) * 100);
  }

  function daysBetween(isoA, isoB) {
    function d(iso) {
      var p = iso.split('-');
      return Math.floor(Date.UTC(+p[0], +p[1] - 1, +p[2]) / 86400000);
    }
    return d(isoB) - d(isoA);
  }

  /* ------------------------------------------------------------------ *
   * Synthese-Katalog: 43 Getr\u00e4nke (\u2265 40, wie gefordert)
   * ------------------------------------------------------------------ */
  var DRINKS = [
    ['d01', 'Pils 0,33 l', 'Bier', 200], ['d02', 'Pils 0,5 l', 'Bier', 250],
    ['d03', 'Alster 0,33 l', 'Bier', 220], ['d04', 'Weissbier 0,5 l', 'Bier', 300],
    ['d05', 'Koelsch 0,33 l', 'Bier', 260], ['d06', 'Radler 0,5 l', 'Bier', 250],
    ['d07', 'Shandy 0,5 l', 'Bier', 250], ['d08', 'Bier 1 l', 'Bier', 450],
    ['d09', 'Cola 0,33 l', 'Soft', 200], ['d10', 'Fanta 0,33 l', 'Soft', 200],
    ['d11', 'Sprite 0,33 l', 'Soft', 200], ['d12', 'Red Bull 0,25 l', 'Soft', 350],
    ['d13', 'Energy 0,25 l', 'Soft', 350], ['d14', 'Club Mate 0,33 l', 'Soft', 300],
    ['d15', 'Matetee 0,5 l', 'Soft', 250], ['d16', 'Kranich 0,5 l', 'Soft', 250],
    ['d17', 'Ginger Ale 0,33 l', 'Soft', 250], ['d18', 'Zitronenwasser 0,5 l', 'Soft', 250],
    ['d19', 'Limesoda 0,33 l', 'Soft', 350],
    ['d20', 'Wasser still 0,5 l', 'Wasser/Saft', 150], ['d21', 'Wasser spritzig 0,5 l', 'Wasser/Saft', 150],
    ['d22', 'Apfelsaft 0,2 l', 'Wasser/Saft', 200], ['d23', 'Orangensaft 0,2 l', 'Wasser/Saft', 250],
    ['d24', 'Saft-Mix 0,2 l', 'Wasser/Saft', 300], ['d25', 'Smoothie', 'Wasser/Saft', 350],
    ['d26', 'Tee 0,2 l', 'Wasser/Saft', 150],
    ['d27', 'Kaffee', 'Heiss', 200], ['d28', 'Cappuccino', 'Heiss', 250], ['d29', 'Milchschoko', 'Heiss', 200],
    ['d30', 'Gin Tonic', 'Longdrink', 450], ['d31', 'Whiskey Soda', 'Longdrink', 500],
    ['d32', 'Vodka Orange', 'Longdrink', 500], ['d33', 'Tequila Sunrise', 'Longdrink', 550],
    ['d34', 'Mojito', 'Longdrink', 600], ['d35', 'Cocktail Haus', 'Longdrink', 600],
    ['d36', 'Non-Alk Spritz', 'Longdrink', 400],
    ['d37', 'Wodka 2 cl', 'Zubereitung', 350], ['d38', 'Whiskey 2 cl', 'Zubereitung', 350],
    ['d39', 'Gin 2 cl', 'Zubereitung', 350], ['d40', 'Tequila 2 cl', 'Zubereitung', 350],
    ['d41', 'Sekt 33 cl', 'Feier', 350], ['d42', 'Prosecco 125 ml', 'Feier', 450],
    ['d43', 'Champagner 125 ml', 'Feier', 600]
  ].map(function (r) { return { id: r[0], name: r[1], category: r[2], priceCents: r[3], costCents: Math.round(r[3] * 0.55) }; });

  /* ------------------------------------------------------------------ *
   * Synthese-Mitglieder (40, keine echten Personen)
   * ------------------------------------------------------------------ */
  function mkMember(id, name, email, debt, credit, activeDays, lastReminder, items) {
    return {
      id: id, name: name, email: email,
      openDebtCents: debt, creditCents: credit,
      lastActiveDays: activeDays, lastReminder: lastReminder,
      openItems: (items || []).map(function (it, i) {
        var d = drinkById(it[0]);
        return { iid: id + '-it' + (i + 1), drinkId: it[0], drinkName: d.name, qty: it[1], unitCents: d.priceCents, at: '2026-12-09 21:14' };
      })
    };
  }
  function drinkById(id) { for (var i = 0; i < DRINKS.length; i++) { if (DRINKS[i].id === id) { return DRINKS[i]; } } return null; }

  var MEMBERS = [
    mkMember('m01', 'Max Muster', 'max.muster@example.org', 4250, 0, 2, null, [['d02', 2], ['d09', 1]]),
    mkMember('m02', 'Mara Meyer', 'mara.meyer@example.net', 1200, 0, 1, null, [['d09', 1]]),
    mkMember('m03', 'Jonas Jansen', 'jonas.jansen@example.org', 2800, 0, 3, null, [['d30', 1]]),
    mkMember('m04', 'Lena Lang', 'lena.lang@example.net', 0, 500, 0, null, []),
    mkMember('m05', 'Elif Demir', 'elif.demir@example.org', 5600, 200, 1, null, [['d20', 1], ['d12', 1]]),
    mkMember('m06', 'Timo Tischer', 'timo.tischer@example.net', 2500, 0, 5, null, [['d27', 1]]),
    mkMember('m07', 'Sanne Scholz', 'sanne.scholz@example.org', 3900, 0, 2, null, [['d42', 1]]),
    mkMember('m08', 'Ben Berg', 'ben.berg@example.net', 6100, 0, 1, '2026-12-09', [['d34', 1], ['d01', 1]]),
    mkMember('m09', 'Paula Peters', 'paula.peters@example.org', 800, 1200, 4, null, []),
    mkMember('m10', 'Kai Kasten', 'kai.kasten@example.net', 3400, 0, 6, null, []),
    mkMember('m11', 'Nina Noll', 'nina.noll@example.org', 0, 300, 0, null, []),
    mkMember('m12', 'Ove Ottersen', 'ove.ottersen@example.net', 1500, 0, 8, null, []),
    mkMember('m13', 'Ida Illing', 'ida.illing@example.org', 950, 0, 3, null, []),
    mkMember('m14', 'Jann Klein', 'jann.klein@example.org', 0, 0, 12, null, []),
    mkMember('m15', 'Lea Lohse', 'lea.lohse@example.org', 2100, 0, 7, null, []),
    mkMember('m16', 'Mila M\u00f6ller', 'mila.moeller@example.org', 4700, 150, 2, null, []),
    mkMember('m17', 'Nik Neumann', 'nik.neumann@example.org', 600, 0, 1, null, []),
    mkMember('m18', 'Olga Orlov', 'olga.orlov@example.net', 1100, 0, 9, null, []),
    mkMember('m19', 'Piet Petersen', 'piet.petersen@example.org', 2600, 0, 4, null, []),
    mkMember('m20', 'Rita Riedel', 'rita.riedel@example.org', 0, 800, 0, null, []),
    mkMember('m21', 'Sven Schr\u00f6der', 'sven.schroeder@example.org', 3300, 0, 6, null, []),
    mkMember('m22', 'Tina Trampe', 'tina.trampe@example.org', 1900, 250, 3, null, []),
    mkMember('m23', 'Uwe Unruh', 'uwe.unruh@example.org', 7200, 0, 0, null, []),
    mkMember('m24', 'Vera Voss', 'vera.voss@example.org', 1300, 0, 2, null, []),
    mkMember('m25', 'Wolfgang Weber', 'w.weber@example.org', 1750, 0, 3, null, []),
    mkMember('m26', 'Xenia Xylander', 'x.xylander@example.net', 0, 900, 0, null, []),
    mkMember('m27', 'Yusuf Yilmaz', 'y.yilmaz@example.org', 2750, 0, 1, null, [['d05', 1]]),
    mkMember('m28', 'Zara Ziegler', 'z.ziegler@example.net', 2200, 0, 2, '2026-12-10', []),
    mkMember('m29', 'Anton Ackermann', 'a.ackermann@example.org', 0, 0, 20, null, []),
    mkMember('m30', 'Bianca Braun', 'b.braun@example.net', 3100, 250, 4, null, []),
    mkMember('m31', 'Clemens Creutz', 'c.creutz@example.org', 450, 0, 1, null, [['d21', 1]]),
    mkMember('m32', 'Dagmar Dorn', 'd.dorn@example.net', 6900, 0, 2, null, [['d31', 1]]),
    mkMember('m33', 'Emir Erden', 'e.erden@example.org', 0, 1500, 0, null, []),
    mkMember('m34', 'Franz Fichte', 'f.fichte@example.net', 1600, 0, 5, null, []),
    mkMember('m35', 'Greta Gans', 'g.gans@example.org', 2950, 0, 3, null, []),
    mkMember('m36', 'Harald Holt', 'h.holt@example.net', 900, 0, 7, null, [['d26', 1]]),
    mkMember('m37', 'Ines Imhoff', 'i.imhoff@example.org', 0, 0, 1, null, []),
    mkMember('m38', 'Jakob Jäger', 'j.jaeger@example.net', 5400, 500, 2, null, [['d14', 1]]),
    mkMember('m39', 'Karla Krumm', 'k.krumm@example.org', 2450, 0, 6, null, []),
    mkMember('m40', 'Laura Löwe', 'l.loewe@example.net', 2550, 100, 1, null, [['d15', 1]])
  ];

  /* ------------------------------------------------------------------ *
   * Szenarien (globaler Schalter f\u00fcr Anbieter-/Verbindungs-Zustand)
   * ------------------------------------------------------------------ */
  var SCENARIOS = [
    { id: 'online-ready', label: 'Online \u2013 Karten bereit (simuliert)', online: true, provider: 'ready', intervention: false },
    { id: 'online-pending', label: 'Online \u2013 Karte PENDING (Ger\u00e4t antwortet nicht)', online: true, provider: 'pending', intervention: false },
    { id: 'online-unknown', label: 'Online \u2013 Karte UNKNOWN (Zeit\u00fcberschreitung)', online: true, provider: 'unknown', intervention: false },
    { id: 'cash-only', label: 'Online \u2013 nur Bargeld (Anbieter nicht verifiziert oder inaktiv)', online: true, provider: 'cashOnly', intervention: false },
    { id: 'sumup-error', label: 'Online \u2013 Kartenanbieter-Fehler', online: true, provider: 'error', intervention: false },
    { id: 'sumup-incomplete', label: 'Online \u2013 Kartenanbieter-Konfiguration unvollst\u00e4ndig (simuliert)', online: true, provider: 'incomplete', intervention: false },
    { id: 'intervention', label: 'Finanzsperre / Intervention (blockiert auch Bargeld)', online: true, provider: 'ready', intervention: true },
    { id: 'offline', label: 'Offline \u2013 nur Getr\u00e4nkebuchungen erlaubt', online: false, provider: 'unavailable', intervention: false }
  ];

  function scenarioById(id) {
    for (var i = 0; i < SCENARIOS.length; i++) { if (SCENARIOS[i].id === id) { return SCENARIOS[i]; } }
    return SCENARIOS[0];
  }

  /* ------------------------------------------------------------------ *
   * Zahlentscheid (Server-Seiten-Logik wird hier nur simuliert)
   * ------------------------------------------------------------------ */
  function decideSettlement(method, scenario) {
    if (!scenario.online) {
      return { status: 'blocked', reason: 'Nur online: Zahlungen, Runden und Korrekturen sind offline nicht erlaubt. Nur Getr\u00e4nke-Buchungen bleiben m\u00f6glich.' };
    }
    if (scenario.intervention) {
      return { status: 'blocked', reason: 'Finanzsperre aktiv: Bar- und Kartenzahlung sind bis zur Intervention gesperrt \u2013 Bargeld bleibt ebenfalls zur\u00fcck.' };
    }
    if (method === 'bar') {
      return { status: 'paid', reason: 'Barzahlung erfasst (simuliert, kein echtes Geld).' };
    }
    if (method === 'karte') {
      if (scenario.provider === 'ready') { return { status: 'paid', reason: 'Kartenzahlung erfolgreich (simuliert \u2013 kein echter Anbieter verbunden).' }; }
      if (scenario.provider === 'pending') { return { status: 'pending', reason: 'PENDING: wartet auf Antwort des Ger\u00e4ts \u2013 nicht als bezahlt anlegen, nicht erneut ausf\u00fchren.' }; }
      if (scenario.provider === 'unknown') { return { status: 'unknown', reason: 'UNKNOWN durch Zeit\u00fcberschreitung: bleibt offen und zur\u00fcckgehalten \u2013 keine erneute Ausf\u00fchrung, nicht als bezahlt markieren.' }; }
      if (scenario.provider === 'cashOnly') { return { status: 'blocked', reason: 'Kartenzahlung nicht verf\u00fcgbar: Anbieter nicht verifiziert oder inaktiv \u2013 nur Bargeld.' }; }
      if (scenario.provider === 'incomplete') { return { status: 'blocked', reason: 'Kartenanbieter-Konfiguration unvollst\u00e4ndig: keine Kartenzahlung, keine Self-Pay, keine Geb\u00fchren-/Rundungssteuerung. Nur Bargeld.' }; }
      return { status: 'blocked', reason: 'Kartenzahlung nicht verf\u00fcgbar: Anbieter-Fehler. Bitte Intervention.' };
    }
    return { status: 'blocked', reason: 'Unbekannte Zahlungsmethode.' };
  }

  /* ------------------------------------------------------------------ *
   * Zustand (nur Arbeitsspeicher, deterministisch initialisiert)
   * ------------------------------------------------------------------ */
  function createInitialState() {
    var state = {
      scenarioId: 'online-ready',
      members: MEMBERS.map(function (m) { return JSON.parse(JSON.stringify(m)); }),
      drinks: JSON.parse(JSON.stringify(DRINKS)),
      events: [
        {
          id: 'winterball', name: 'Winterball 2026', status: 'offen',
          lines: [
            { memberId: 'm01', drinkId: 'd41', qty: 2, unitCents: 350 },
            { memberId: 'm04', drinkId: 'd42', qty: 1, unitCents: 450 },
            { memberId: 'm03', drinkId: 'd43', qty: 1, unitCents: 600 },
            { memberId: 'm05', drinkId: 'd41', qty: 1, unitCents: 350 },
            { memberId: 'm06', drinkId: 'd36', qty: 1, unitCents: 400 }
          ]
        },
        {
          id: 'sommerfest', name: 'Sommerfest 2026', status: 'geschlossen',
          lines: [
            { memberId: 'm09', drinkId: 'd06', qty: 2, unitCents: 250 },
            { memberId: 'm08', drinkId: 'd34', qty: 1, unitCents: 600 }
          ]
        }
      ],
      invoice: {
        event: 'Winterball 2026',
        lines: [
          { id: 'iv1', desc: 'Sekt 33 cl', origQty: 3, qty: 3, unitCents: 350, origUnitCents: 350, discPct: 10, manual: false, provenance: [{ at: '2026-11-28', by: 'Veranstaltungsvereinbarung', change: 'Rabatt 10 % (vorhanden, simuliert)' }] },
          { id: 'iv2', desc: 'Prosecco 125 ml', origQty: 1, qty: 1, unitCents: 450, origUnitCents: 450, discPct: 0, manual: false, provenance: [] },
          { id: 'iv3', desc: 'Champagner 125 ml', origQty: 1, qty: 1, unitCents: 600, origUnitCents: 600, discPct: 0, manual: false, provenance: [] },
          { id: 'iv4', desc: 'Non-Alk Spritz', origQty: 1, qty: 1, unitCents: 400, origUnitCents: 400, discPct: 0, manual: false, provenance: [] }
        ],
        manualSeq: 0
      },
      holds: [],
      payments: [
        { id: 'SIM-B1', member: 'm10', method: 'bar', cents: 2300, at: '2026-11-12 22:40' },
        { id: 'SIM-B2', member: 'm13', method: 'bar', cents: 1700, at: '2026-11-19 23:05' },
        { id: 'SIM-B3', member: 'm17', method: 'bar', cents: 850, at: '2026-11-30 22:15' },
        { id: 'SIM-K1', member: 'm01', method: 'karte', cents: 4200, at: '2026-11-14 23:30' },
        { id: 'SIM-K2', member: 'm21', method: 'karte', cents: 1500, at: '2026-12-01 23:45' }
      ],
      refunds: [
        { id: 'R-1', member: 'm10', cents: 300, at: '2026-11-20', reason: 'Doppelbuchung korrigiert (simuliert)' },
        { id: 'R-2', member: 'm18', cents: 200, at: '2026-11-28', reason: 'Storno nach Intervention (simuliert)' }
      ],
      reminder: {
        thresholdCents: 2500, cooldownDays: 7, smtpOffline: false, lastRun: null, schedule: '18:00',
        template: 'Offen: {betrag}. Oberes Limit {oberes_limit} erreicht. Bitte bei Gelegenheit bezahlen.'
      },
      sumup: { simulatedConfigured: false },
      backup: {
        rootA: '/volume1/sicherung/drinkpos (simuliert)',
        rootB: '/volume1/app/drinkpos (simuliert)',
        stage: 'idle', point: null, postBackup: [], reconciled: false, activated: false, activatedNote: null
      },
      setup: { initialized: false, adminName: null, pinSet: false, step: 1, claimIssued: false, claimToken: null },
      paymentLinks: [],
      seq: 100
    };
    return state;
  }

  function memberById(state, id) {
    for (var i = 0; i < state.members.length; i++) { if (state.members[i].id === id) { return state.members[i]; } }
    return null;
  }
  function drinkByName(state, id) {
    for (var i = 0; i < state.drinks.length; i++) { if (state.drinks[i].id === id) { return state.drinks[i]; } }
    return null;
  }
  function tallyCents(member) {
    var sum = 0;
    for (var i = 0; i < member.openItems.length; i++) { sum += member.openItems[i].qty * member.openItems[i].unitCents; }
    return sum;
  }

  /* ------------------------------------------------------------------ *
   * Buchung / Eigenzahlung / Aufladen / Abwicklung
   * ------------------------------------------------------------------ */
  function bookDrink(state, memberId, drinkId) {
    var m = memberById(state, memberId); var d = drinkByName(state, drinkId);
    if (!m || !d) { return { ok: false, error: 'Unbekanntes Mitglied oder Getr\u00e4nk.' }; }
    m.openItems.push({ iid: m.id + '-it' + (m.openItems.length + 1) + '-' + (state.seq++), drinkId: d.id, drinkName: d.name, qty: 1, unitCents: d.priceCents, at: SIM_NOW + ' (simuliert)' });
    return { ok: true, tally: tallyCents(m) };
  }

  function selectedItems(state, memberId, iids) {
    var m = memberById(state, memberId);
    if (!m) { return []; }
    return m.openItems.filter(function (it) { return iids.indexOf(it.iid) !== -1; });
  }
  function itemsCents(items) {
    var s = 0; for (var i = 0; i < items.length; i++) { s += items[i].qty * items[i].unitCents; } return s;
  }
  function removeItems(state, memberId, iids) {
    var m = memberById(state, memberId);
    m.openItems = m.openItems.filter(function (it) { return iids.indexOf(it.iid) === -1; });
  }
  function addHold(state, memberId, itemIds, amountCents, method, status, reason, purpose) {
    var id = 'HOLD-' + (state.seq++);
    state.holds.unshift({ id: id, memberId: memberId, itemIds: itemIds, amountCents: amountCents, method: method, status: status, reason: reason, at: SIM_NOW + ' (simuliert)', replayAllowed: false, markPaidAllowed: false, purpose: purpose || 'settlement' });
    return id;
  }
  function addPayment(state, member, method, cents) {
    state.payments.unshift({ id: 'SIM-' + (state.seq++), member: member, method: method, cents: cents, at: SIM_NOW + ' (simuliert)' });
  }

  /* Abwicklung durch Kassierer: ausgew\u00e4hlte Zeilen, Bar oder Karte. */
  function settleItems(state, memberId, iids, method, scenario) {
    var m = memberById(state, memberId);
    if (!m) { return { ok: false, error: 'Unbekanntes Mitglied.' }; }
    var items = selectedItems(state, memberId, iids);
    if (items.length === 0) { return { ok: false, error: 'Keine Zeilen ausgew\u00e4hlt.' }; }
    for (var ii = 0; ii < items.length; ii++) {
      for (var hh = 0; hh < state.holds.length; hh++) {
        if (state.holds[hh].itemIds.indexOf(items[ii].iid) !== -1) {
          return { ok: false, error: 'Zeile ist bereits zur\u00fcckgehalten (' + state.holds[hh].id + ') \u2013 keine erneute Abwicklung.' };
        }
      }
    }
    var decision = decideSettlement(method, scenario);
    var amount = itemsCents(items);
    if (decision.status === 'paid') {
      removeItems(state, memberId, iids);
      m.openDebtCents = Math.max(0, m.openDebtCents - amount);
      addPayment(state, memberId, method, amount);
      return { ok: true, status: 'paid', amountCents: amount, reason: decision.reason };
    }
    if (decision.status === 'pending' || decision.status === 'unknown') {
      addHold(state, memberId, items.map(function (i) { return i.iid; }), amount, method, decision.status === 'pending' ? 'PENDING' : 'UNKNOWN', decision.reason, 'settlement');
      return { ok: true, status: decision.status, amountCents: amount, reason: decision.reason, note: 'Zeilen bleiben offen und zur\u00fcckgehalten. Die Schuld gilt NICHT als bezahlt.' };
    }
    return { ok: false, status: 'blocked', error: decision.reason };
  }

  /* Eigenzahlung des (simulierten) Mitglieds: eigene Zeilen, Bar oder Karte. */
  function selfPay(state, memberId, iids, method, scenario) {
    return settleItems(state, memberId, iids, method, scenario);
  }

  /* Guthaben aufladen: Zahlungsvorgang -> nur online. PENDING/UNKNOWN bleibt
     als unklarer Vorgang zurueckgehalten (kein Guthaben, keine Einnahme) und
     spaerrt weitere Aufladeversuche (auch Bar) fuer dieses Mitglied. */
  function topUp(state, memberId, cents, method, scenario) {
    var m = memberById(state, memberId);
    if (!m) { return { ok: false, error: 'Unbekanntes Mitglied.' }; }
    if (cents <= 0) { return { ok: false, error: 'Betrag muss gr\u00f6\u00dfer als null sein.' }; }
    for (var i = 0; i < state.holds.length; i++) {
      if (state.holds[i].memberId === memberId && state.holds[i].purpose === 'topup') {
        return { ok: false, error: 'Offener Aufladevorgang (' + state.holds[i].id + ') \u2013 keine weiteren Aufladeversuche (auch nicht per Bar), bis er gekl\u00e4rt ist.' };
      }
    }
    var decision = decideSettlement(method, scenario);
    if (decision.status === 'paid') {
      m.creditCents += cents;
      addPayment(state, memberId, method, cents);
      return { ok: true, credit: m.creditCents, reason: decision.reason };
    }
    if (decision.status === 'pending' || decision.status === 'unknown') {
      var holdId = addHold(state, memberId, [], cents, method, decision.status === 'pending' ? 'PENDING' : 'UNKNOWN', decision.reason + ' Kein Guthaben gutgeschrieben.', 'topup');
      return { ok: false, held: true, holdId: holdId, status: decision.status, reason: decision.reason, note: 'Kein Guthaben gutgeschrieben \u2013 der Vorgang bleibt offen und zur\u00fcckgehalten. Wiederholte Aufladeversuche (auch Bar) sind gesperrt, bis der Vorgang gekl\u00e4rt ist.' };
    }
    return { ok: false, error: decision.reason + ' Aufladen wurde nicht ausgef\u00fchrt.' };
  }

  /* Namenhafte Veranstaltungen: separate Zeilen, NICHT Teil der Strichliste.
     Veranstaltungsbuchungen sind online-only (offline bleibt nur die
     normale Getraenke-Buchung eines Mitglieds). */
  function eventAddBooking(state, eventId, memberId, drinkId, qty, scenario) {
    if (!scenario || !scenario.online) { return { ok: false, error: 'Veranstaltungsbuchungen sind online-only \u2013 offline bleibt nur die normale Getr\u00e4nkebuchung.' }; }
    var ev = null;
    for (var i = 0; i < state.events.length; i++) { if (state.events[i].id === eventId) { ev = state.events[i]; } }
    if (!ev) { return { ok: false, error: 'Unbekannte Veranstaltung.' }; }
    if (ev.status !== 'offen') { return { ok: false, error: 'Veranstaltung ist geschlossen \u2013 keine Buchungen mehr.' }; }
    var m = memberById(state, memberId); var d = drinkByName(state, drinkId);
    if (!m || !d || qty < 1) { return { ok: false, error: 'Unbekanntes Mitglied/Getr\u00e4nk oder Menge.' }; }
    ev.lines.push({ memberId: m.id, drinkId: d.id, qty: qty, unitCents: d.priceCents });
    return { ok: true };
  }

  /* ------------------------------------------------------------------ *
   * Veranstaltungsrechnung (DP-046, Ziel): Original bleibt erhalten
   * ------------------------------------------------------------------ */
  function invLine(inv, id) {
    for (var i = 0; i < inv.lines.length; i++) { if (inv.lines[i].id === id) { return inv.lines[i]; } }
    return null;
  }
  function invAdjustQty(state, lineId, delta) {
    var line = invLine(state.invoice, lineId);
    if (!line) { return { ok: false, error: 'Zeile nicht gefunden.' }; }
    var from = line.qty;
    var to = Math.max(0, line.qty + delta);
    if (to === from) { return { ok: true, line: line, changed: false }; }
    line.qty = to;
    line.provenance.push({ at: SIM_NOW, by: 'simulierte Verwaltung', change: (delta > 0 ? '+' : '') + delta + ' (Menge ' + from + ' \u2192 ' + to + ')' });
    return { ok: true, line: line, changed: true };
  }
  function invAddManual(state, desc, qty, unitCents, discPct) {
    if (typeof desc !== 'string' || desc.trim().length < 2) { return { ok: false, error: 'Bezeichnung fehlt.' }; }
    if (!(qty >= 1 && qty <= 999)) { return { ok: false, error: 'Menge muss 1\u2013999 sein.' }; }
    if (!(unitCents > 0 && unitCents <= 100000)) { return { ok: false, error: 'Einzelpreis ung\u00fcltig.' }; }
    if (!(discPct >= 0 && discPct <= 100)) { return { ok: false, error: 'Rabatt 0\u2013100 %.' }; }
    state.invoice.manualSeq += 1;
    var line = {
      id: 'mv' + state.invoice.manualSeq, desc: desc.trim(),
      origQty: qty, qty: qty, unitCents: unitCents, origUnitCents: unitCents,
      discPct: discPct, manual: true,
      provenance: [{ at: SIM_NOW, by: 'simulierte Verwaltung', change: 'manuell erg\u00e4nzt' }]
    };
    state.invoice.lines.push(line);
    return { ok: true, line: line };
  }
  function invRemoveManual(state, lineId) {
    var line = invLine(state.invoice, lineId);
    if (!line || !line.manual) { return { ok: false, error: 'Nur manuell erg\u00e4nzte Zeilen k\u00f6nnen entfernt werden (Original wird nicht angefasst).' }; }
    state.invoice.lines = state.invoice.lines.filter(function (l) { return l.id !== lineId; });
    return { ok: true };
  }
  function invLineTotal(line) {
    var gross = line.qty * line.unitCents;
    var disc = Math.round(gross * line.discPct / 100);
    return { grossCents: gross, discCents: disc, netCents: gross - disc };
  }
  function invPreview(state) {
    var lines = state.invoice.lines.map(function (l) {
      var t = invLineTotal(l);
      return { id: l.id, desc: l.desc, origQty: l.origQty, qty: l.qty, unitCents: l.unitCents, origUnitCents: l.origUnitCents, discPct: l.discPct, manual: l.manual, provenance: l.provenance.slice(), grossCents: t.grossCents, discCents: t.discCents, netCents: t.netCents };
    });
    var gross = 0, disc = 0, net = 0;
    for (var i = 0; i < lines.length; i++) { gross += lines[i].grossCents; disc += lines[i].discCents; net += lines[i].netCents; }
    return { event: state.invoice.event, lines: lines, grossCents: gross, discCents: disc, netCents: net, synthetic: true };
  }
  function invCSV(state) {
    var p = invPreview(state);
    /* Betraege sind ganze Cent-Werte: Ganzzahlteil per floor, kein Runden. */
    function csvNum(c) {
      var sign = c < 0 ? '-' : '';
      var a = Math.abs(Math.round(c));
      var euro = String(Math.floor(a / 100)).replace(/\B(?=(\d{3})+(?!\d))/g, '.');
      var rest = a % 100;
      return sign + euro + ',' + (rest < 10 ? '0' : '') + rest;
    }
    /* Zellen mit Semikolon, Anfuhrungszeichen oder Zeilenumbruch werden
       CSV-gemaess in Anfuhrungszeichen gesetzt (innere "" verdoppelt). */
    function csvCell(s) {
      s = String(s == null ? '' : s);
      if (/[;"\n\r]/.test(s)) { return '"' + s.replace(/"/g, '""') + '"'; }
      return s;
    }
    var rows = [];
    rows.push('Veranstaltung;Beschreibung;Menge (Original);Menge (aktuell);Einzelpreis;Rabatt (%);Brutto;Rabatt;Netto');
    for (var i = 0; i < p.lines.length; i++) {
      var l = p.lines[i];
      rows.push([csvCell(p.event), csvCell(l.desc), l.origQty, l.qty, csvNum(l.unitCents), l.discPct, csvNum(l.grossCents), csvNum(l.discCents), csvNum(l.netCents)].join(';'));
    }
    rows.push('Gesamt;;;;;;' + csvNum(p.grossCents) + ';' + csvNum(p.discCents) + ';' + csvNum(p.netCents));
    return { bom: true, encoding: 'UTF-8 mit BOM (wird beim echten Export vorangestellt)', delimiter: ';', text: rows.join('\n') };
  }

  /* ------------------------------------------------------------------ *
   * Erweiterte Auswahlen: strukturierte, begrenzte AND/OR-Bedingungen
   * KEIN Code, KEINE Abfrage-Sprache, keine Regex-Ausf\u00fchrung.
   * ------------------------------------------------------------------ */
  var COND_MAX_DEPTH = 3;
  var COND_MAX_LEAVES = 12;
  var COND_MAX_CHILDREN = 6;
  var COND_FIELDS = [
    { id: 'open_debt', label: 'Offene Schulden', unit: 'eur', kind: 'cents' },
    { id: 'credit', label: 'Guthaben', unit: 'eur', kind: 'cents' },
    { id: 'open_drinks', label: 'Offene Getränke', unit: 'Anzahl', kind: 'int' },
    { id: 'last_active_days', label: 'Tage seit letzter Aktivität', unit: 'Tage', kind: 'int' },
    { id: 'name_regex', label: 'Name enthält (regulärer Ausdruck \u2013 nur Vorschlag)', unit: '', kind: 'regex' }
  ];
  var COND_OPS = [
    { id: '>', label: 'gr\u00f6\u00dfer als', sym: '>' },
    { id: '>=', label: 'gr\u00f6\u00dfer oder gleich', sym: '\u2265' },
    { id: '<', label: 'kleiner als', sym: '<' },
    { id: '<=', label: 'kleiner oder gleich', sym: '\u2264' },
    { id: '=', label: 'gleich', sym: '=' },
    { id: '!=', label: 'ungleich', sym: '\u2260' }
  ];
  var REGEX_BOUND = 40;
  var REGEX_CHARSET = /^[A-Za-z0-9\u00e4\u00f6\u00fc\u00c4\u00d6\u00dc\u00df_.*() \u00a0-]+$/;

  function condField(id) { for (var i = 0; i < COND_FIELDS.length; i++) { if (COND_FIELDS[i].id === id) { return COND_FIELDS[i]; } } return null; }
  function condOp(id) { for (var i = 0; i < COND_OPS.length; i++) { if (COND_OPS[i].id === id) { return COND_OPS[i]; } } return null; }
  function condCountLeaves(tree) {
    if (tree.kind === 'leaf') { return 1; }
    var n = 0; for (var i = 0; i < tree.children.length; i++) { n += condCountLeaves(tree.children[i]); }
    return n;
  }
  function condDepth(tree, d) {
    d = d || 1;
    if (tree.kind === 'leaf') { return d; }
    var m = d;
    for (var i = 0; i < tree.children.length; i++) { m = Math.max(m, condDepth(tree.children[i], d + 1)); }
    return m;
  }
  function condHasRegex(tree) {
    if (tree.kind === 'leaf') { return tree.field === 'name_regex'; }
    for (var i = 0; i < tree.children.length; i++) { if (condHasRegex(tree.children[i])) { return true; } }
    return false;
  }
  function validateConditionTree(tree, path) {
    path = path || 'Wurzel';
    var errors = [];
    if (!tree || (tree.kind !== 'group' && tree.kind !== 'leaf')) { errors.push(path + ': ung\u00fcltiger Knoten.'); return { ok: false, errors: errors }; }
    if (tree.kind === 'group') {
      if (tree.op !== 'and' && tree.op !== 'or') { errors.push(path + ': Logik muss UND oder ODER sein.'); }
      if (condDepth(tree) > COND_MAX_DEPTH) { errors.push(path + ': maximale Tiefe ' + COND_MAX_DEPTH + ' \u00fcberschritten.'); }
      if (condCountLeaves(tree) > COND_MAX_LEAVES) { errors.push(path + ': h\u00f6chstens ' + COND_MAX_LEAVES + ' Bedingungen.'); }
      if (!tree.children || tree.children.length < 1 || tree.children.length > COND_MAX_CHILDREN) { errors.push(path + ': 1\u2013' + COND_MAX_CHILDREN + ' Unterpunkte.'); }
      for (var i = 0; i < (tree.children || []).length; i++) {
        var r = validateConditionTree(tree.children[i], path + ' \u2192 ' + (i + 1));
        for (var e = 0; e < r.errors.length; e++) { errors.push(r.errors[e]); }
      }
    } else {
      var f = condField(tree.field);
      if (!f) { errors.push(path + ': unbekanntes Feld.'); return { ok: false, errors: errors }; }
      if (f.kind === 'regex') {
        /* Gueltige Regex ist strukturell valide, aber NICHT ausfuehrbar \u2013
           die Nicht-Ausfuehrbarkeit meldet runConditionSelection (notExecutable). */
        if (typeof tree.value !== 'string' || tree.value.length < 1 || tree.value.length > REGEX_BOUND) { errors.push(path + ': Eingabe 1\u2013' + REGEX_BOUND + ' Zeichen.'); }
        else if (!REGEX_CHARSET.test(tree.value)) { errors.push(path + ': nur Buchstaben, Ziffern und * . ( ) _ - erlaubt.'); }
      } else {
        var op = condOp(tree.op);
        if (!op) { errors.push(path + ': unbekannter Vergleich.'); }
        var v = tree.value;
        if (f.kind === 'cents') {
          if (typeof v !== 'number' || !isFinite(v) || v < 0 || v > 10000000 || Math.round(v) !== v) { errors.push(path + ': Betrag als Cent-Wert 0\u201310000000.'); }
        } else {
          if (typeof v !== 'number' || !isFinite(v) || v < 0 || v > 100000 || Math.round(v) !== v) { errors.push(path + ': ganze Zahl 0\u2013100000.'); }
        }
      }
    }
    return { ok: errors.length === 0, errors: errors };
  }
  function explainConditionTree(tree) {
    function fmtLeaf(l) {
      var f = condField(l.field);
      if (!f) { return '?'; }
      if (f.kind === 'regex') { return f.label + ' (Vorschlag: \u201e' + l.value + '\u201c) \u2013 wird hier nicht ausgef\u00fchrt'; }
      var op = condOp(l.op);
      var val = f.kind === 'cents' ? fmtEUR(l.value) : fmtNum(l.value) + ' ' + f.unit;
      return f.label + ' ' + (op ? op.sym : '?') + ' ' + val;
    }
    if (tree.kind === 'leaf') { return fmtLeaf(tree); }
    var joiner = tree.op === 'and' ? ' UND ' : ' ODER ';
    var parts = tree.children.map(explainConditionTree);
    return '(' + parts.join(joiner) + ')';
  }
  /* Ergebnis: true/false, oder null wenn nicht ausf\u00fchrbar (Regex-Vorschlag). */
  function matchConditionTree(tree, member) {
    if (condHasRegex(tree)) { return null; }
    if (tree.kind === 'leaf') {
      var f = condField(tree.field);
      if (!f) { return false; }
      var mv;
      if (tree.field === 'open_debt') { mv = member.openDebtCents; }
      else if (tree.field === 'credit') { mv = member.creditCents; }
      else if (tree.field === 'open_drinks') { mv = tallyCents(member) === 0 ? 0 : member.openItems.reduce(function (s, it) { return s + it.qty; }, 0); }
      else { mv = member.lastActiveDays; }
      var v = tree.value;
      if (tree.op === '>') { return mv > v; }
      if (tree.op === '>=') { return mv >= v; }
      if (tree.op === '<') { return mv < v; }
      if (tree.op === '<=') { return mv <= v; }
      if (tree.op === '=') { return mv === v; }
      if (tree.op === '!=') { return mv !== v; }
      return false;
    }
    var vals = tree.children.map(function (c) { return matchConditionTree(c, member); });
    for (var i = 0; i < vals.length; i++) { if (vals[i] === null) { return null; } }
    return tree.op === 'and' ? vals.every(Boolean) : vals.some(Boolean);
  }
  function runConditionSelection(state, tree) {
    var v = validateConditionTree(tree);
    if (!v.ok) { return { ok: false, errors: v.errors, matches: [] }; }
    var matches = [];
    for (var i = 0; i < state.members.length; i++) {
      var r = matchConditionTree(tree, state.members[i]);
      if (r === true) { matches.push(state.members[i].id); }
      else if (r === null) { return { ok: false, notExecutable: true, note: 'Die Auswahl enth\u00e4lt \u201eName enth\u00e4lt (regul\u00e4rer Ausdruck)\u201c \u2013 das ist nur ein Vorschlag und wird in dieser Simulation nicht ausgef\u00fchrt.', matches: [] }; }
    }
    return { ok: true, explanation: explainConditionTree(tree), matches: matches, note: 'Strukturierte Bedingung ohne Code- und Abfrage-Ausf\u00fchrung. Regex bleibt Vorschlag.' };
  }

  /* ------------------------------------------------------------------ *
   * Erinnerungen: Schwelle, K\u00fchlzeit, Plan, Vorschau, Fehler, Dedupe
   * ------------------------------------------------------------------ */
  /* onlyMemberIds (optional): Lauf auf eine strukturierte Auswahl begrenzen. */
  function runReminders(state, onlyMemberIds) {
    var cfg = state.reminder;
    var results = [];
    var sent = 0, skippedCooldown = 0, skippedBelow = 0, failed = 0;
    for (var i = 0; i < state.members.length; i++) {
      var m = state.members[i];
      if (onlyMemberIds && onlyMemberIds.indexOf(m.id) === -1) { continue; }
      if (m.openDebtCents < cfg.thresholdCents) {
        skippedBelow += 1;
        results.push({ member: m, action: 'skipped_below', reason: 'unter Schwelle (' + fmtEUR(cfg.thresholdCents) + ')' });
        continue;
      }
      if (m.lastReminder === SIM_NOW) {
        skippedCooldown += 1;
        results.push({ member: m, action: 'skipped_dedupe', reason: 'bereits in diesem Lauf erinnert (Deduplizierung)' });
        continue;
      }
      if (m.lastReminder && daysBetween(m.lastReminder, SIM_NOW) < cfg.cooldownDays) {
        skippedCooldown += 1;
        results.push({ member: m, action: 'skipped_cooldown', reason: 'in K\u00fchlzeit (zuletzt ' + m.lastReminder + ')' });
        continue;
      }
      var text = cfg.template.replace('{betrag}', fmtEUR(m.openDebtCents)).replace('{oberes_limit}', fmtEUR(cfg.thresholdCents));
      if (cfg.smtpOffline) {
        failed += 1;
        results.push({ member: m, action: 'failed_smtp', reason: 'SMTP (simuliert) nicht erreichbar \u2013 kein automatisches Wiederholen, kein Wiedereintrag', text: text });
        continue;
      }
      m.lastReminder = SIM_NOW;
      sent += 1;
      results.push({ member: m, action: 'sent', reason: 'erinnert (simuliert, kein echter Versand)', text: text });
    }
    cfg.lastRun = SIM_NOW + ' (simuliert)';
    return { ok: true, results: results, summary: { sent: sent, skipped_cooldown: skippedCooldown, skipped_below: skippedBelow, failed_smtp: failed } };
  }

  /* ------------------------------------------------------------------ *
   * Berichte: Schulden / Guthaben / Einnahmen / R\u00fcckerstattungen getrennt
   * ------------------------------------------------------------------ */
  function buildReports(state) {
    var debts = state.members.filter(function (m) { return m.openDebtCents > 0; }).map(function (m) {
      return { id: m.id, name: m.name, cents: m.openDebtCents };
    }).sort(function (a, b) { return b.cents - a.cents; });
    var credit = state.members.filter(function (m) { return m.creditCents > 0; }).map(function (m) {
      return { id: m.id, name: m.name, cents: m.creditCents };
    }).sort(function (a, b) { return b.cents - a.cents; });
    var bar = 0, karte = 0, barN = 0, karteN = 0;
    state.payments.forEach(function (p) {
      if (p.method === 'bar') { bar += p.cents; barN += 1; }
      if (p.method === 'karte') { karte += p.cents; karteN += 1; }
    });
    var refunds = state.refunds.slice();
    var debtSum = 0, creditSum = 0, refundSum = 0;
    debts.forEach(function (d) { debtSum += d.cents; });
    credit.forEach(function (c) { creditSum += c.cents; });
    refunds.forEach(function (r) { refundSum += r.cents; });
    return {
      debts: { rows: debts, totalCents: debtSum },
      credit: { rows: credit, totalCents: creditSum },
      revenue: { barCents: bar, barCount: barN, karteCents: karte, karteCount: karteN, totalCents: bar + karte },
      refunds: { rows: refunds, totalCents: refundSum }
    };
  }

  /* ------------------------------------------------------------------ *
   * Kartenanbieter: Maske, Konfiguration vs. Bereitschaft, nie verifiziert
   * ------------------------------------------------------------------ */
  /* Das Szenario „bereit (simuliert)“ modelliert ausdruecklich eine
     vollstaendige simulierte Konfiguration \u2013 Diagnose und Verhalten
     bleiben konsistent; echtes Readiness wird nicht behauptet. */
  function sumupStatus(state, scenario) {
    var scenarioModeled = scenario.online && scenario.provider === 'ready';
    var configured = !!state.sumup.simulatedConfigured || scenarioModeled;
    var providerReady = scenario.online && scenario.provider === 'ready';
    var ready = configured && providerReady;
    var verified = false; /* niemals: es gibt keinen echten Anbieter in der Simulation */
    var note;
    if (!configured) { note = 'Konfiguration unvollst\u00e4ndig (simuliert). Nicht verifiziert bedeutet: keine Kartenzahlung, keine Self-Pay, keine Geb\u00fchren-/Rundungssteuerung. Echte Zugangsdaten geh\u00f6ren nicht in dieses Formular.'; }
    else if (!providerReady) { note = 'Konfiguration (simuliert) vollst\u00e4ndig \u2013 der Anbieterstatus ist aber nicht bereit. Konfiguration \u2260 Bereitschaft \u2260 Zahlungsf\u00e4higkeit.'; }
    else { note = 'Bereit (simuliert): das Szenario modelliert eine vollst\u00e4ndige simulierte Konfiguration \u2013 kein echter Anbieter verbunden, keine echte Verifizierung, keine echten Zahlungen.'; }
    return { configured: configured, providerReady: providerReady, ready: ready, verified: verified, scenarioModeled: scenarioModeled, note: note, maskedKey: '\u2022\u2022\u2022\u2022 \u2022\u2022\u2022\u2022 \u2022\u2022\u2022\u2022' };
  }

  /* ------------------------------------------------------------------ *
   * Sicherung / Wiederherstellung: separate Wurzel, nachlaufende Aktivit\u00e4t
   * ------------------------------------------------------------------ */
  function backupTake(state) {
    if (state.backup.stage !== 'idle' && state.backup.stage !== 'activated') { return { ok: false, error: 'Vorheriger Lauf noch aktiv \u2013 neu starten.' }; }
    state.backup.stage = 'backed_up';
    state.backup.point = SIM_NOW + ' 02:00 (simuliert)';
    state.backup.postBackup = [];
    state.backup.reconciled = false;
    state.backup.activated = false;
    state.backup.activatedNote = null;
    return { ok: true, point: state.backup.point };
  }
  function backupAddPostActivity(state, label) {
    if (state.backup.stage === 'idle') { return { ok: false, error: 'Erst Sicherung anlegen.' }; }
    if (state.backup.activated) { return { ok: false, error: 'Nach Aktivierung sind keine neuen nachlaufenden Schritte mehr Teil dieses Laufs.' }; }
    state.backup.postBackup.push({ at: SIM_NOW + ' (simuliert)', label: label });
    /* Neue nachlaufende Aktivitaet macht einen abgeschlossenen Vergleich
       ungueltig: die Aktivierung ist gesperrt, bis erneut verglichen wurde. */
    var invalidated = false;
    if (state.backup.reconciled) {
      state.backup.reconciled = false;
      state.backup.stage = 'prepared';
      invalidated = true;
    }
    return { ok: true, count: state.backup.postBackup.length, invalidated: invalidated };
  }
  function backupPrepare(state) {
    if (state.backup.stage !== 'backed_up') { return { ok: false, error: 'Erst Sicherung anlegen.' }; }
    state.backup.stage = 'prepared';
    return { ok: true };
  }
  function backupReconcile(state) {
    if (state.backup.stage !== 'prepared') { return { ok: false, error: 'Erst Wiederherstellung vorbereiten.' }; }
    state.backup.stage = 'reconciled';
    state.backup.reconciled = true;
    return { ok: true, preserved: state.backup.postBackup.length };
  }
  function backupActivate(state) {
    if (!state.backup.reconciled) { return { ok: false, error: 'Vergleich (Reconcile) fehlend \u2013 Aktivierung ist gesperrt.' }; }
    state.backup.stage = 'activated';
    state.backup.activated = true;
    state.backup.activatedNote = 'Wiederherstellung auf isolierten neuen Zustand aktiviert (simuliert). Der alte Zustand und alle nachlaufenden finanziellen Aktivit\u00e4ten verbleiben in Wurzel B und bleiben unabh\u00e4ngig wiederherstellbar.';
    return { ok: true };
  }

  /* ------------------------------------------------------------------ *
   * Update-Bereitschaft: keine Erlaubnis zum Host-/Container-Ersatz
   * ------------------------------------------------------------------ */
  function updateReadiness(state) {
    var items = [
      { label: 'Pinned Release bekannt (simulierte SHA d749d21\u2026)', ok: true },
      { label: 'Migrationspfad gepr\u00fcft (simuliert)', ok: true },
      { label: 'Sicherung vorhanden', ok: !!state.backup.point },
      { label: 'Draining / Stilllegung aller Schreibzugriffe geplant', ok: true },
      { label: 'Separate Genehmigung f\u00fcr Container-/Host-Ersatz', ok: false }
    ];
    var ready = items.slice(0, 4).every(function (i) { return i.ok; });
    return {
      items: items,
      ready: ready,
      mayReplaceHost: false,
      note: 'Bereitschaft ist KEINE Genehmigung. Ein Container-/Host-Wechsel ben\u00f6tigt eine eigene, separate Freigabe \u2013 auch wenn alle anderen Punkte bereit sind.'
    };
  }

  /* ------------------------------------------------------------------ *
   * Geleitete Einrichtung: SICHERE Vergabe per Installations-Claim
   * (Vorschlag, PO-Gate offen, hier NUR simuliert). Der erste Besucher
   * erh\u00e4lt die Verwaltung NICHT \u2013 es gibt keinen First-Visitor-Grant.
   * ------------------------------------------------------------------ */
  function setupReset(state) {
    state.setup = { initialized: false, adminName: null, pinSet: false, step: 1, claimIssued: false, claimToken: null };
    return { ok: true };
  }
  /* Simulierter (sicherer) Installations-Claim: wird bei der Installation
   * einmalig erzeugt und ausb\u00e4ndig \u00fcbergeben \u2013 NICHT an den ersten
   * Browser-Besucher. Hier nur als Konzept demonstriert, nicht implementiert. */
  function setupIssueClaim(state) {
    if (state.setup.initialized) { return { ok: false, error: 'Einrichtung ist bereits abgeschlossen \u2013 es erfolgt keine weitere Vergabe.' }; }
    if (state.setup.claimIssued) { return { ok: false, error: 'Der (simulierte) Installations-Claim ist bereits ausgegeben \u2013 kein erneutes Ausstellen ohne neuen Installationszustand.' }; }
    state.seq += 1;
    state.setup.claimToken = 'CLAIM-' + (1000 + state.seq);
    state.setup.claimIssued = true;
    return { ok: true, token: state.setup.claimToken };
  }
  function setupComplete(state, name, claim, pin, pin2) {
    if (state.setup.initialized) { return { ok: false, error: 'Einrichtung ist bereits abgeschlossen \u2013 die Verwaltung wird NICHT erneut vergeben (kein First-Visitor-Grant).' }; }
    if (!state.setup.claimIssued || claim !== state.setup.claimToken) {
      return { ok: false, error: 'Vergabe nur \u00fcber den (simulierten) Installations-Claim \u2013 der erste Besucher erh\u00e4lt die Verwaltung NICHT. Bitte Claim ausstellen und eingeben.' };
    }
    if (typeof name !== 'string' || name.trim().length < 2) { return { ok: false, error: 'Name angeben (mind. 2 Zeichen).' }; }
    if (!/^[0-9]{4}$/.test(pin)) { return { ok: false, error: 'PIN: genau 4 Ziffern (simuliert, keine echte Anmeldung).' }; }
    if (pin !== pin2) { return { ok: false, error: 'PIN-Wiederholung stimmt nicht \u00fcberein.' }; }
    state.setup.initialized = true;
    state.setup.adminName = name.trim();
    state.setup.pinSet = true;
    state.setup.step = 3;
    return { ok: true, note: 'Vergabe \u00fcber (simulierten) Installations-Claim \u2013 nicht per First-Visitor. Der sichere Claim ist Vorschlag (PO-Gate offen), hier nicht implementiert.' };
  }

  /* ------------------------------------------------------------------ *
   * Kleine Pruef-/Vorgangs-Helfer (alles simuliert, keine Kontakte/Netz)
   * ------------------------------------------------------------------ */
  function validateEmail(input) {
    if (typeof input !== 'string') { return { ok: false, error: 'Keine Eingabe.' }; }
    var v = input.trim().toLowerCase();
    if (v.length < 5) { return { ok: false, error: 'mind. 5 Zeichen.' }; }
    if (v.length > 80) { return { ok: false, error: 'max. 80 Zeichen.' }; }
    if (!/^[^\s@]+@[^\s@]+\.[^\s@]+$/.test(v)) { return { ok: false, error: 'Format name@domain.tld, ohne Leerzeichen.' }; }
    return { ok: true, value: v };
  }
  function reminderScheduleValid(input) {
    return typeof input === 'string' && /^([01][0-9]|2[0-3]):[0-5][0-9]$/.test(input);
  }
  /* Synthetischer Zahlungslink: kein Netzwerkzugriff, keine Abrechnung bei
     Erzeugung \u2013 nur ein Statusobjekt im Arbeitsspeicher. */
  function paymentLinkCreate(state, memberId) {
    var m = memberById(state, memberId);
    if (!m) { return { ok: false, error: 'Unbekanntes Mitglied.' }; }
    var amount = tallyCents(m);
    if (amount <= 0) { return { ok: false, error: 'Keine offenen Zeilen \u2013 kein Zahlungslink noetig.' }; }
    state.seq += 1;
    var link = { id: 'SIM-PL-' + state.seq, memberId: m.id, amountCents: amount, status: 'offen', at: SIM_NOW + ' (simuliert)', note: 'Synthetischer Zahlungslink \u2013 kein Netzwerkzugriff, keine Abrechnung bei Erzeugung.' };
    state.paymentLinks.unshift(link);
    return { ok: true, link: link };
  }
  function paymentLinkExpire(state, linkId) {
    var l = null;
    for (var i = 0; i < state.paymentLinks.length; i++) { if (state.paymentLinks[i].id === linkId) { l = state.paymentLinks[i]; } }
    if (!l) { return { ok: false, error: 'Zahlungslink nicht gefunden.' }; }
    if (l.status === 'abgelaufen') { return { ok: false, error: 'Zahlungslink ist bereits abgelaufen.' }; }
    l.status = 'abgelaufen';
    return { ok: true };
  }
  /* Geleiteter Ablauf: Schrittwechsel mit Grenzen (1 Diagnose, 2 Vergabe,
     3 abgeschlossen). */
  function setupGoToStep(state, step) {
    if (step !== 1 && step !== 2 && step !== 3) { return { ok: false, error: 'Unbekannter Schritt.' }; }
    if (step === 3 && !state.setup.initialized) { return { ok: false, error: 'Einrichtung noch nicht abgeschlossen.' }; }
    if (state.setup.initialized && step < 3) { return { ok: false, error: 'Einrichtung abgeschlossen \u2013 Schritte nicht mehr \u00e4nderbar.' }; }
    state.setup.step = step;
    return { ok: true };
  }

  /* ------------------------------------------------------------------ *
   * Export
   * ------------------------------------------------------------------ */
  return {
    SIM_NOW: SIM_NOW,
    SCENARIOS: SCENARIOS,
    COND_FIELDS: COND_FIELDS,
    condField: condField,
    COND_OPS: COND_OPS,
    COND_MAX_DEPTH: COND_MAX_DEPTH,
    COND_MAX_LEAVES: COND_MAX_LEAVES,
    REGEX_BOUND: REGEX_BOUND,
    fmtEUR: fmtEUR,
    fmtNum: fmtNum,
    parseDecimalComma: parseDecimalComma,
    daysBetween: daysBetween,
    createInitialState: createInitialState,
    scenarioById: scenarioById,
    memberById: memberById,
    drinkByName: drinkByName,
    tallyCents: tallyCents,
    decideSettlement: decideSettlement,
    bookDrink: bookDrink,
    selectedItems: selectedItems,
    itemsCents: itemsCents,
    settleItems: settleItems,
    selfPay: selfPay,
    topUp: topUp,
    eventAddBooking: eventAddBooking,
    invAdjustQty: invAdjustQty,
    invAddManual: invAddManual,
    invRemoveManual: invRemoveManual,
    invLineTotal: invLineTotal,
    invPreview: invPreview,
    invCSV: invCSV,
    validateConditionTree: validateConditionTree,
    explainConditionTree: explainConditionTree,
    matchConditionTree: matchConditionTree,
    runConditionSelection: runConditionSelection,
    runReminders: runReminders,
    buildReports: buildReports,
    sumupStatus: sumupStatus,
    backupTake: backupTake,
    backupAddPostActivity: backupAddPostActivity,
    backupPrepare: backupPrepare,
    backupReconcile: backupReconcile,
    backupActivate: backupActivate,
    updateReadiness: updateReadiness,
    setupReset: setupReset,
    setupIssueClaim: setupIssueClaim,
    setupComplete: setupComplete,
    setupGoToStep: setupGoToStep,
    validateEmail: validateEmail,
    reminderScheduleValid: reminderScheduleValid,
    paymentLinkCreate: paymentLinkCreate,
    paymentLinkExpire: paymentLinkExpire
  };
});
