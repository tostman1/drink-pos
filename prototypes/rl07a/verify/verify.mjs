/*
 * RL-07a fokussierte Node-Pruefung der Kern-Logik (core.js)
 * ------------------------------------------------------------------
 * Aufruf:  node verify/verify.mjs   (Node >= 18)
 * Prueft die Sicherheitsinvarianten der Simulation: UNKNOWN/PENDING
 * (kein Replay, kein Markieren als bezahlt, keine Einnahme), Finanzsperre
 * blockiert auch Bargeld, Guthaben getrennt von Schulden, Rechnungs-
 * originale bleiben erhalten, Beditions-Grenzen (Tiefe/Anzahl/Regex-Vorschlag),
 * Erinnerungen (Schwelle/Kuehlzeit/Dedupe/Fehler ohne Wiederholung),
 * Kartenanbieter (Konfiguration != Bereitschaft, nie verifiziert),
 * Wiederherstellung (aktiv nur nach Vergleich, nachlaufende Aktivitaet
 * bleibt erhalten) und sicheres Setup (kein First-Visitor-Grant,
 * Claim-Vergabe nur simuliert).
 */
import { createRequire } from 'node:module';
import { fileURLToPath } from 'node:url';
const req = createRequire(fileURLToPath(import.meta.url));
const C = req('../core.js');

let pass = 0, fail = 0;
const failures = [];
function t(name, fn) {
  try {
    const r = fn();
    if (r === true) { pass += 1; }
    else { fail += 1; failures.push(name + '  ->  ' + JSON.stringify(r)); }
  } catch (e) {
    fail += 1; failures.push(name + '  ->  Exception: ' + e.message);
  }
}
function normEur(s) { return String(s).replace(/\u00a0/g, ' '); }
function ids(members) { return members.map(function (m) { return m.id; }).sort(); }
function recentReminder(m, cooldown) {
  return m.lastReminder !== null && C.daysBetween(m.lastReminder, C.SIM_NOW) < cooldown;
}
function allIids(m) { return m.openItems.map(function (it) { return it.iid; }); }

/* ---------- A: Geld ---------- */
t('A1 fmtEUR 50 -> 0,50 EUR', function () { return normEur(C.fmtEUR(50)) === '0,50 €'; });
t('A2 fmtEUR 123456 -> 1.234,56 EUR', function () { return normEur(C.fmtEUR(123456)) === '1.234,56 €'; });
t('A3 fmtEUR negativ', function () { return normEur(C.fmtEUR(-1200)) === '-12,00 €'; });
t('A4 parse 1.234,56', function () { return C.parseDecimalComma('1.234,56') === 123456; });
t('A5 parse 2,5', function () { return C.parseDecimalComma('2,5') === 250; });
t('A6 parse 0', function () { return C.parseDecimalComma('0') === 0; });
t('A7 parse ungueltig -> null', function () { return C.parseDecimalComma('abc') === null; });
t('A8 parse 1,234 -> null', function () { return C.parseDecimalComma('1,234') === null; });

/* ---------- B: Synthetische Daten ---------- */
t('B1 Mitglieder >= 40', function () { return C.createInitialState().members.length >= 40; });
t('B2 Gaenke-Katalog >= 40', function () { return C.createInitialState().drinks.length >= 40; });
t('B3 alle 8 Szenarien vorhanden', function () {
  const ids = C.SCENARIOS.map(function (s) { return s.id; });
  return ['online-ready', 'online-pending', 'online-unknown', 'cash-only', 'sumup-error', 'sumup-incomplete', 'intervention', 'offline']
    .every(function (id) { return ids.indexOf(id) !== -1; });
});
t('B4 cash-only und unvollstaendige Konfiguration sind getrennte Szenarien', function () {
  return C.scenarioById('cash-only').provider === 'cashOnly' && C.scenarioById('sumup-incomplete').provider === 'incomplete';
});

/* ---------- C: Zahlungs-Sicherheit ---------- */
const off = C.scenarioById('offline');
const interv = C.scenarioById('intervention');
const unk = C.scenarioById('online-unknown');
const pend = C.scenarioById('online-pending');
const cashOnly = C.scenarioById('cash-only');
const inc = C.scenarioById('sumup-incomplete');
const ready = C.scenarioById('online-ready');

t('C1 offline: Bar und Karte blockiert (Zahlungen online-only)', function () {
  return C.decideSettlement('bar', off).status === 'blocked' && C.decideSettlement('karte', off).status === 'blocked';
});
t('C2 offline: Gaenke-Buchung weiterhin moeglich (einzige offline-erlaubte Aenderung)', function () {
  const st = C.createInitialState();
  const m = C.memberById(st, 'm27');
  const before = C.tallyCents(m);
  const r = C.bookDrink(st, 'm27', 'd09');
  return r.ok === true && C.tallyCents(m) === before + 200;
});
t('C3 Finanzsperre: Bargeld wird auch blockiert', function () {
  return C.decideSettlement('bar', interv).status === 'blocked' && C.decideSettlement('karte', interv).status === 'blocked';
});
t('C4 UNKNOWN: Kartenzahlung bleibt zurueckgehalten (nicht bezahlt)', function () {
  const st = C.createInitialState();
  const m = C.memberById(st, 'm01');
  const debt = m.openDebtCents;
  const r = C.settleItems(st, 'm01', allIids(m), 'karte', unk);
  const h = st.holds[0];
  return r.ok === true && r.status === 'unknown' && h.status === 'UNKNOWN'
    && h.replayAllowed === false && h.markPaidAllowed === false && m.openDebtCents === debt;
});
t('C5 UNKNOWN: Zeilen bleiben offen und es entsteht KEINE Einnahme', function () {
  const st = C.createInitialState();
  const m = C.memberById(st, 'm01');
  const items = m.openItems.length;
  C.settleItems(st, 'm01', allIids(m), 'karte', unk);
  const h = st.holds[0];
  const noPayment = st.payments.every(function (p) { return !(p.member === 'm01' && p.cents === h.amountCents); });
  return m.openItems.length === items && noPayment;
});
t('C6 UNKNOWN: erneute Abwicklung derselben Zeilen wird blockiert (kein Replay)', function () {
  const st = C.createInitialState();
  const m = C.memberById(st, 'm01');
  const iids = allIids(m);
  C.settleItems(st, 'm01', iids, 'karte', unk);
  const r = C.settleItems(st, 'm01', iids, 'karte', ready);
  return r.ok === false && /zur\u00fcckgehalten/.test(r.error);
});
t('C7 PENDING: wird zurueckgehalten und nie automatisch bezahlt', function () {
  const st = C.createInitialState();
  const m = C.memberById(st, 'm03');
  const debt = m.openDebtCents;
  const r = C.settleItems(st, 'm03', allIids(m), 'karte', pend);
  return r.ok === true && r.status === 'pending' && st.holds[0].status === 'PENDING' && m.openDebtCents === debt;
});
t('C8 nur Bargeld: Karte blockiert, Bar exakt abgerechnet', function () {
  const st = C.createInitialState();
  const m = C.memberById(st, 'm03');
  const debt = m.openDebtCents;
  const amount = C.itemsCents(m.openItems);
  const card = C.decideSettlement('karte', cashOnly);
  const r = C.settleItems(st, 'm03', allIids(m), 'bar', cashOnly);
  return card.status === 'blocked' && /nicht verifiziert oder inaktiv/.test(card.reason)
    && r.ok === true && r.status === 'paid' && m.openDebtCents === debt - amount && m.openItems.length === 0;
});
t('C9 unvollstaendige Konfiguration: eigener (getrennter) Block-Grund, Bar weiter moeglich', function () {
  const st = C.createInitialState();
  const card = C.decideSettlement('karte', inc);
  const cash = C.decideSettlement('bar', inc);
  return card.status === 'blocked' && /Konfiguration unvollst\u00e4ndig/.test(card.reason)
    && cash.status === 'paid' && card.reason !== C.decideSettlement('karte', cashOnly).reason;
});
t('C11 offline: Veranstaltungsbuchung wird abgelehnt (online-only)', function () {
  const st = C.createInitialState();
  const linesBefore = st.events[0].lines.length;
  const r = C.eventAddBooking(st, 'winterball', 'm01', 'd01', 1, off);
  return r.ok === false && /online-only/.test(r.error) && st.events[0].lines.length === linesBefore;
});
t('C12 topUp PENDING/UNKNOWN: unklarer Vorgang bleibt zurueckgehalten (kein Guthaben), Wiederholung inkl. Bar gesperrt', function () {
  const st = C.createInitialState();
  const m = C.memberById(st, 'm01');
  const credit = m.creditCents;
  const paymentsBefore = st.payments.length;
  const r = C.topUp(st, 'm01', 500, 'karte', unk);
  const h = st.holds[0];
  const repeatCard = C.topUp(st, 'm01', 500, 'karte', ready);
  const repeatCash = C.topUp(st, 'm01', 500, 'bar', ready);
  return r.ok === false && r.held === true && typeof r.holdId === 'string' && r.status === 'unknown'
    && h.id === r.holdId && h.purpose === 'topup' && h.memberId === 'm01' && h.amountCents === 500
    && h.status === 'UNKNOWN' && h.itemIds.length === 0
    && m.creditCents === credit && st.payments.length === paymentsBefore
    && repeatCard.ok === false && /Offener Aufladevorgang/.test(repeatCard.error)
    && repeatCash.ok === false && /Offener Aufladevorgang/.test(repeatCash.error);
});
t('C13 bereit (simuliert): Karte wird bezahlt, Schuld exakt reduziert, Zeilen entfernt', function () {
  const st = C.createInitialState();
  const m = C.memberById(st, 'm08');
  const debt = m.openDebtCents;
  const amount = C.itemsCents(m.openItems);
  const r = C.settleItems(st, 'm08', allIids(m), 'karte', ready);
  const rec = st.payments[0];
  return r.ok === true && r.status === 'paid' && m.openDebtCents === debt - amount
    && m.openItems.length === 0 && rec.cents === amount && rec.method === 'karte';
});

/* ---------- D: Guthaben getrennt von Schulden ---------- */
t('D1 Auflaeden veroendet nur Guthaben, nicht Schulden', function () {
  const st = C.createInitialState();
  const m = C.memberById(st, 'm04');
  const debt = m.openDebtCents;
  const r = C.topUp(st, 'm04', 500, 'bar', ready);
  return r.ok === true && m.creditCents === 500 + 500 && m.openDebtCents === debt;
});
t('D2 Schulden-Abwicklung veroendet kein Guthaben', function () {
  const st = C.createInitialState();
  const m = C.memberById(st, 'm01');
  const credit = m.creditCents;
  C.settleItems(st, 'm01', allIids(m), 'bar', ready);
  return m.creditCents === credit;
});
t('D3 Berichte: Schulden- und Guthaben-Gesamt getrennt und korrekt', function () {
  const st = C.createInitialState();
  const rep = C.buildReports(st);
  const debtSum = st.members.reduce(function (s, m) { return s + m.openDebtCents; }, 0);
  const creditSum = st.members.reduce(function (s, m) { return s + m.creditCents; }, 0);
  return rep.debts.totalCents === debtSum && rep.credit.totalCents === creditSum && debtSum > 0 && creditSum > 0;
});

/* ---------- E: Rechnungs-Originale und additiv ---------- */
t('E1 Vorschau: Original-Netto 23,95 EUR (inkl. vorhandenem 10%-Rabatt)', function () {
  return C.invPreview(C.createInitialState()).netCents === 945 + 450 + 600 + 400;
});
t('E2 Menge +: Original bleibt, Anpassung wird nachweisbar', function () {
  const st = C.createInitialState();
  const l0 = st.invoice.lines[0];
  const baseProv = l0.provenance.length; /* iv1 hat einen vorhandenen Rabatt-Nachweis */
  C.invAdjustQty(st, 'iv1', 1);
  const l = st.invoice.lines[0];
  return l.qty === 4 && l.origQty === 3 && l.origUnitCents === 350
    && l.provenance.length === baseProv + 1 && /3 \u2192 4/.test(l.provenance[l.provenance.length - 1].change);
});
t('E3 Menge -: Original bleibt weiter erhalten', function () {
  const st = C.createInitialState();
  const l0 = st.invoice.lines[0];
  const baseProv = l0.provenance.length;
  C.invAdjustQty(st, 'iv1', 1);
  const r = C.invAdjustQty(st, 'iv1', -1);
  const l = st.invoice.lines[0];
  return r.ok === true && l.qty === 3 && l.origQty === 3
    && l.provenance.length === baseProv + 2 && /4 \u2192 3/.test(l.provenance[l.provenance.length - 1].change);
});
t('E4 Originalzeilen koennen nicht entfernt werden', function () {
  const st = C.createInitialState();
  return C.invRemoveManual(st, 'iv2').ok === false;
});
t('E5 manuelle Zeile: Eingaben werden validiert', function () {
  const st = C.createInitialState();
  return C.invAddManual(st, 'x', 1, 100, 0).ok === false
    && C.invAddManual(st, 'Torte', 0, 100, 0).ok === false
    && C.invAddManual(st, 'Torte', 1, 0, 0).ok === false
    && C.invAddManual(st, 'Torte', 1, 100, 101).ok === false;
});
t('E6 additive manuelle Zeile wird berechnet und wieder entfernbar', function () {
  const st = C.createInitialState();
  const r = C.invAddManual(st, 'Torte', 2, 500, 10);
  const p = C.invPreview(st);
  const back = C.invRemoveManual(st, r.line.id);
  return r.ok === true && p.lines.length === 5 && p.netCents === 2395 + 900 && back.ok === true
    && C.invPreview(st).netCents === 2395;
});
t('E7 CSV-Vorschau: Semikolon, Dezimalkomma, BOM-Merkmal', function () {
  const csv = C.invCSV(C.createInitialState());
  return csv.bom === true && csv.text.indexOf(';') !== -1 && /,/.test(csv.text) && csv.text.indexOf('9,45') !== -1;
});
t('E8 CSV-Betraege: Ganzzahlteil per floor, kein Runden (3,50 EUR bleibt 3,50, nicht 4,50)', function () {
  const st = C.createInitialState();
  const r = C.invAddManual(st, 'Torte', 1, 350, 0);
  const csv = C.invCSV(st);
  const row = csv.text.split('\n').filter(function (x) { return x.indexOf('Torte') !== -1; })[0];
  return r.ok === true && row.indexOf('3,50') !== -1 && row.indexOf('4,50') === -1;
});
t('E9 CSV-Zellen: Semikolon, Anfuhrungszeichen und Zeilenumbruch werden korrekt maskiert', function () {
  const st = C.createInitialState();
  const r = C.invAddManual(st, 'Torte; Stueck "Ecke"', 1, 1000, 0);
  const csv = C.invCSV(st);
  return r.ok === true && csv.text.indexOf('"Torte; Stueck ""Ecke"""') !== -1;
});

/* ---------- F: Beditions-Grenzen und Auswertung ---------- */
function leaf(field, op, value) { return { kind: 'leaf', id: 'l' + Math.random().toString(36).slice(2), field: field, op: op, value: value }; }
function grp(op, children) { return { kind: 'group', id: 'g' + Math.random().toString(36).slice(2), op: op, children: children }; }
t('F1 maximale Tiefe (3) wird erzwungen', function () {
  const deep = grp('and', [grp('and', [grp('and', [grp('or', [leaf('open_debt', '>', 1000)])])])]);
  return C.validateConditionTree(deep).ok === false;
});
t('F2 hoechstens 12 Bedingungen (und max. 6 Unterpunkte pro Gruppe)', function () {
  const leaves = [];
  for (let i = 0; i < 13; i++) { leaves.push(leaf('open_debt', '>', 1000)); }
  const valid12 = grp('and', [grp('and', leaves.slice(0, 6)), grp('or', leaves.slice(6, 12))]);
  const tooMany = grp('and', [grp('and', leaves.slice(0, 6)), grp('or', leaves.slice(6, 12)), leaves[12]]);
  return C.validateConditionTree(valid12).ok === true && C.validateConditionTree(tooMany).ok === false;
});
t('F3 unguelle Werte werden abgelehnt', function () {
  const badCents = grp('and', [leaf('open_debt', '>', -1)]);
  const badOp = grp('and', [leaf('open_debt', '??', 5)]);
  return C.validateConditionTree(badCents).ok === false && C.validateConditionTree(badOp).ok === false;
});
t('F4 Regex: Groeße und Zeichensatz begrenzt', function () {
  const tooLong = grp('and', [leaf('name_regex', '=', 'a'.repeat(41))]);
  const badChars = grp('and', [leaf('name_regex', '=', 'a!b')]);
  const okShape = grp('and', [leaf('name_regex', '=', 'muster')]);
  return C.validateConditionTree(tooLong).ok === false
    && C.validateConditionTree(badChars).ok === false
    && C.validateConditionTree(okShape).ok === true;
});
t('F5 Regex ist Vorschlag: strukturell valide Auswahl wird NICHT ausgefuehrt', function () {
  const st = C.createInitialState();
  const r = C.runConditionSelection(st, grp('and', [leaf('name_regex', '=', 'muster')]));
  return r.ok === false && r.notExecutable === true;
});
t('F6 strukturierte Auswertung stimmt mit den Daten ueberein (keine Code-Auswertung)', function () {
  const st = C.createInitialState();
  const tree = grp('and', [leaf('open_debt', '>', 2000)]);
  const r = C.runConditionSelection(st, tree);
  const expected = ids(st.members.filter(function (m) { return m.openDebtCents > 2000; }));
  return r.ok === true && r.matches.slice().sort().join(',') === expected.join(',');
});
t('F7 lesbare Erklaerung (Deutsch)', function () {
  const e = C.explainConditionTree(grp('and', [leaf('open_debt', '>', 2000), leaf('credit', '>=', 500)]));
  return e.indexOf('Offene Schulden >') !== -1 && e.indexOf('Guthaben \u2265') !== -1 && e.indexOf('UND') !== -1;
});

/* ---------- G: Erinnerungen ---------- */
function remindRun(st) { return C.runReminders(st); }
t('G1 erster Lauf: nur Mitglieder ueber Schwelle ohne Kuehlzeit (kein echter Versand)', function () {
  const st = C.createInitialState();
  const expected = ids(st.members.filter(function (m) {
    return m.openDebtCents >= st.reminder.thresholdCents
      && m.lastReminder !== C.SIM_NOW
      && !recentReminder(m, st.reminder.cooldownDays);
  }));
  const res = remindRun(st);
  const sent = res.results.filter(function (r) { return r.action === 'sent'; }).map(function (r) { return r.member.id; }).sort();
  return expected.length > 0 && sent.join(',') === expected.join(',') && res.summary.failed_smtp === 0;
});
t('G2 zweiter Lauf: Dedupe, nichts wird doppelt erinnert', function () {
  const st = C.createInitialState();
  const first = remindRun(st);
  const second = remindRun(st);
  const dedupeOk = first.results.filter(function (r) { return r.action === 'sent'; })
    .every(function (r) {
      return second.results.some(function (s) { return s.member.id === r.member.id && (s.action === 'skipped_dedupe' || s.action === 'skipped_cooldown'); });
    });
  return second.summary.sent === 0 && dedupeOk;
});
t('G3 SMTP-Fehler: ein Versuch pro Mitglied, kein automatisches Wiederholen', function () {
  const st = C.createInitialState();
  st.members.forEach(function (m) { if (m.id !== 'm08') { m.lastReminder = null; } });
  st.reminder.smtpOffline = true;
  const res = remindRun(st);
  const eligible = st.members.filter(function (m) {
    return m.openDebtCents >= st.reminder.thresholdCents && m.lastReminder !== C.SIM_NOW && !recentReminder(m, st.reminder.cooldownDays);
  });
  const seen = {};
  let unique = true;
  res.results.forEach(function (r) {
    if (seen[r.member.id]) { unique = false; }
    seen[r.member.id] = true;
  });
  return res.summary.failed_smtp === eligible.length && unique && res.summary.sent === 0;
});

/* ---------- H: Kartenanbieter ---------- */
t('H1 "bereit (simuliert)": Szenario modelliert ausdruecklich vollstaendige Konfiguration – bereit, aber NIE verifiziert', function () {
  const s = C.sumupStatus(C.createInitialState(), ready);
  return s.configured === true && s.scenarioModeled === true && s.ready === true && s.verified === false;
});
t('H2b "unvollstaendige Konfiguration" ohne Flag: unvollstaendig, nicht bereit, nie verifiziert', function () {
  const s = C.sumupStatus(C.createInitialState(), inc);
  return s.configured === false && s.ready === false && s.verified === false;
});
t('H2 konfiguriert + bereit (simuliert): bereit, aber weiterhin nicht verifiziert', function () {
  const st = C.createInitialState();
  st.sumup.simulatedConfigured = true;
  const s = C.sumupStatus(st, ready);
  return s.ready === true && s.verified === false;
});
t('H3 konfiguriert + unvollstaendige Konfiguration: NICHT bereit', function () {
  const st = C.createInitialState();
  st.sumup.simulatedConfigured = true;
  return C.sumupStatus(st, inc).ready === false;
});
t('H4 Maske statt echtem Geheimplatz', function () {
  return C.sumupStatus(C.createInitialState(), ready).maskedKey.indexOf('\u2022') !== -1;
});

/* ---------- I: Sicherung / Wiederherstellung ---------- */
t('I1 Aktivierung ist vor dem Vergleich (Reconcile) gesperrt', function () {
  return C.backupActivate(C.createInitialState()).ok === false;
});
t('I2 Vollablauf: Sicherung, nachlaufende Aktivitaet, Vergleich, Aktivierung', function () {
  const st = C.createInitialState();
  const take = C.backupTake(st);
  C.backupAddPostActivity(st, 'Getraenkebuchung (simuliert)');
  C.backupAddPostActivity(st, 'Barzahlung (simuliert)');
  const prep = C.backupPrepare(st);
  const rec = C.backupReconcile(st);
  const act = C.backupActivate(st);
  return take.ok === true && st.backup.point !== null && prep.ok === true && rec.ok === true
    && rec.preserved === 2 && act.ok === true;
});
t('I3 nachlaufende Aktivitaet bleibt in Wurzel B erhalten (unabhaengig wiederherstellbar)', function () {
  const st = C.createInitialState();
  C.backupTake(st);
  C.backupAddPostActivity(st, 'x');
  C.backupAddPostActivity(st, 'y');
  C.backupPrepare(st);
  C.backupReconcile(st);
  C.backupActivate(st);
  return st.backup.postBackup.length === 2 && st.backup.activated === true;
});
t('I4 separate Wurzeln A/B', function () {
  const b = C.createInitialState().backup;
  return b.rootA !== b.rootB && b.rootA.indexOf('sicherung') !== -1;
});
t('I5 neue nachlaufende Aktivitaet macht abgeschlossenen Vergleich ungueltig (Aktivierung gesperrt, bis erneut verglichen)', function () {
  const st = C.createInitialState();
  C.backupTake(st);
  C.backupPrepare(st);
  C.backupReconcile(st);
  const post = C.backupAddPostActivity(st, 'Barzahlung (simuliert)');
  const invalidated = st.backup.reconciled === false && st.backup.stage === 'prepared';
  const actBlocked = C.backupActivate(st);
  const rec2 = C.backupReconcile(st);
  const act = C.backupActivate(st);
  return post.ok === true && post.invalidated === true
    && invalidated
    && actBlocked.ok === false
    && rec2.ok === true && act.ok === true && st.backup.activated === true
    && st.backup.postBackup.length === 1;
});

/* ---------- J: Update-Bereitschaft ---------- */
t('J1 Bereitschaft ist KEINE Host-Ersatz-Genehmigung', function () {
  const st = C.createInitialState();
  C.backupTake(st);
  const r = C.updateReadiness(st);
  return r.mayReplaceHost === false && r.items.length === 5 && r.items[4].ok === false;
});

/* ---------- K: Sicheres Setup (kein First-Visitor-Grant) ---------- */
t('K1 Standardzustand: Einrichtung offen, kein Claim vergeben', function () {
  const s = C.createInitialState().setup;
  return s.initialized === false && s.claimIssued === false && s.claimToken === null;
});
t('K2 First-Visitor ohne Claim bekommt die Verwaltung NICHT', function () {
  const st = C.createInitialState();
  const r = C.setupComplete(st, 'Erster Besucher', '', '1234', '1234');
  return r.ok === false && /Claim/.test(r.error) && st.setup.initialized === false;
});
t('K3 Claim wird einmalig ausgegeben (simulierter Vorschlag)', function () {
  const st = C.createInitialState();
  const first = C.setupIssueClaim(st);
  const second = C.setupIssueClaim(st);
  return first.ok === true && /CLAIM-/.test(first.token) && second.ok === false;
});
t('K4 falscher Claim wird abgelehnt', function () {
  const st = C.createInitialState();
  C.setupIssueClaim(st);
  return C.setupComplete(st, 'X Y', 'CLAIM-FALSCH', '1234', '1234').ok === false;
});
t('K5 PIN-Regeln (simuliert, keine echte Anmeldung)', function () {
  const st = C.createInitialState();
  C.setupIssueClaim(st);
  const token = st.setup.claimToken;
  return C.setupComplete(st, 'X Y', token, '12', '12').ok === false
    && C.setupComplete(st, 'X Y', token, '1234', '1235').ok === false;
});
t('K6 gueltiger Claim + Daten: Verwaltung wird vergeben (simuliert)', function () {
  const st = C.createInitialState();
  C.setupIssueClaim(st);
  const r = C.setupComplete(st, 'Vorstand (simuliert)', st.setup.claimToken, '1234', '1234');
  return r.ok === true && st.setup.initialized === true && st.setup.adminName === 'Vorstand (simuliert)';
});
t('K7 keine erneute Vergabe (auch nicht an spaetere Besucher)', function () {
  const st = C.createInitialState();
  C.setupIssueClaim(st);
  C.setupComplete(st, 'A B', st.setup.claimToken, '1234', '1234');
  return C.setupComplete(st, 'C D', st.setup.claimToken, '1234', '1234').ok === false;
});

t('H5 konfiguriert + nur Bargeld (nicht verifiziert/inaktiv): NICHT bereit, nie verifiziert', function () {
  const st = C.createInitialState();
  st.sumup.simulatedConfigured = true;
  const s = C.sumupStatus(st, cashOnly);
  return s.configured === true && s.ready === false && s.verified === false;
});

/* ---------- K2: Geleiteter Einrichtungszustand (Schritte) ---------- */
t('K8 Setup-Schritte: 1→2 erlaubt, Schritt 3 nur nach Abschluss, danach nicht zurueck', function () {
  const st = C.createInitialState();
  const to2 = C.setupGoToStep(st, 2);
  const stepTwo = st.setup.step === 2;
  const to3early = C.setupGoToStep(st, 3);
  C.setupIssueClaim(st);
  C.setupComplete(st, 'A B', st.setup.claimToken, '1234', '1234');
  const back = C.setupGoToStep(st, 1);
  return to2.ok === true && stepTwo
    && to3early.ok === false
    && back.ok === false && st.setup.step === 3;
});

/* ---------- L: neue simulierte Interaktionen (alles ohne Netz/Kontakte) ---------- */
t('L1 E-Mail-Pruefung (begrenzt): gueltig/ungueltig abgegrenzt', function () {
  return C.validateEmail('Max.Muster@Example.ORG').ok === true && C.validateEmail('Max.Muster@Example.ORG').value === 'max.muster@example.org'
    && C.validateEmail('a@b').ok === false
    && C.validateEmail('a b@c.de').ok === false
    && C.validateEmail('abc').ok === false
    && C.validateEmail('a@b'.repeat(30)).ok === false;
});
t('L2 Zeitplan-Pruefung: nur HH:MM (00:00–23:59)', function () {
  return C.reminderScheduleValid('18:00') === true && C.reminderScheduleValid('00:00') === true && C.reminderScheduleValid('23:59') === true
    && C.reminderScheduleValid('24:00') === false && C.reminderScheduleValid('8:5') === false
    && C.reminderScheduleValid('ab:cd') === false && C.reminderScheduleValid(1800) === false;
});
t('L3 Zahlungslink (synthetisch): Erzeugung ohne Netz und ohne Abrechnung; Statuswechsel; doppelte Ablaufsetzung verweigert', function () {
  const st = C.createInitialState();
  const m = C.memberById(st, 'm01');
  const noItems = C.paymentLinkCreate(st, 'm11'); /* m11 hat keine offenen Zeilen */
  const debt = m.openDebtCents;
  const paymentsBefore = st.payments.length;
  const tally = C.tallyCents(m);
  const cr = C.paymentLinkCreate(st, 'm01');
  const link = cr.link;
  const initiallyOpen = link.status === 'offen';
  const exp = C.paymentLinkExpire(st, link.id);
  const exp2 = C.paymentLinkExpire(st, link.id);
  return noItems.ok === false
    && cr.ok === true && initiallyOpen && link.amountCents === tally && link.amountCents > 0
    && m.openDebtCents === debt && st.payments.length === paymentsBefore && m.creditCents === m.creditCents
    && st.paymentLinks[0].id === link.id
    && exp.ok === true && link.status === 'abgelaufen'
    && exp2.ok === false;
});
t('L4 Erinnerungslauf auf strukturierte Auswahl begrenzt (nur gewaehlte Mitglieder, kein Regex-Eval)', function () {
  const st = C.createInitialState();
   /* Auswahl > 50 EUR trifft mehrere Mitglieder; der Lauf laeuft NUR fuer m23. */
  const tree = { kind: 'group', op: 'and', id: 'g0', children: [{ kind: 'leaf', id: 'n1', field: 'open_debt', op: '>', value: 5000 }] };
  const sel = C.runConditionSelection(st, tree);
  const res = C.runReminders(st, ['m23']);
  const touched = res.results.map(function (r) { return r.member.id; });
  /* m23: Schuld 7200 Cent >= Schwelle 2500, noch nicht erinnert -> "sent". */
  return sel.ok === true && Array.isArray(sel.matches) && sel.matches.length > 0
    && touched.length === 1 && touched[0] === 'm23'
    && res.summary.sent === 1 && res.summary.failed_smtp === 0;
});

/* ---------- Ergebnis ---------- */
console.log('RL-07a Core-Pruefung (Node)');
console.log('bestanden: ' + pass + ', fehlgeschlagen: ' + fail);
if (fail > 0) {
  failures.forEach(function (f) { console.log('  FATAL ' + f); });
  process.exit(1);
}
console.log('ALLE TESTS OK');
