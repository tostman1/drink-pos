# SumUp Solo Self-Checkout

## Aktuelle synthetische zentrale Abgleiche

`SQLiteHostedReconciliationStore.reconcile_pending(owner=..., limit=1..100)`
bearbeitet einen begrenzten Durchlauf über bestehende Schuld- und Aufladeabsichten.
Die Auswahl erfolgt anhand des ältesten letzten Zustands; aktive, nicht abgelaufene
Leases und abschließende Zustände werden übersprungen. Jeder Lookup verwendet die
bestehende dauerhafte Lease/Fencing-Logik. Ein fehlerhafter Vorgang verhindert nicht
die Bearbeitung anderer Vorgänge; Statuszähler enthalten keine Providerantworten.
UNKNOWN erlaubt späteren **lesenden Abgleich**, niemals eine erneute Erstellung,
angenommenes Zahlungsversagen oder automatische Erstattung. Der Durchlauf erstellt
keine Zahlung und bucht weder Schuld noch Guthaben. Er bleibt synthetisch und ist
noch nicht als öffentlicher oder produktiver Laufzeitdienst freigegeben.

Die Mitglieder-Selbstzahlung läuft über die normale Listenansicht. Name antippen, offene Posten prüfen und unten `Kartenzahlung starten` öffnen. `/self-pay` bleibt als Test- und Fallbackseite erhalten.

Der SumUp API Key liegt nur auf dem Server. Das Frontend bekommt nur öffentliche Statusinformationen und startet keine direkte SumUp-API-Anfrage.

Serverseitige ENV-Variablen:

```dotenv
PAYMENT_PROVIDER=sumup
SUMUP_API_BASE=https://api.sumup.com
SUMUP_API_KEY=
SUMUP_MERCHANT_CODE=
SUMUP_READER_ID=
SUMUP_AFFILIATE_KEY=
SUMUP_AFFILIATE_APP_ID=
SUMUP_CURRENCY=EUR
SUMUP_TIMEOUT_SECONDS=120
```

Reader koppeln:

1. SumUp Solo mit dem Internet verbinden und im Solo-Menü den API-/Pairing-Code anzeigen.
2. Server-ENV mindestens mit `PAYMENT_PROVIDER=sumup`, `SUMUP_API_KEY` und `SUMUP_MERCHANT_CODE` starten.
3. Pairing-Code an `POST /api/admin/sumup/pair-reader` senden.
4. Die zurückgegebene Reader-ID als `SUMUP_READER_ID` in `.env` setzen und Container neu starten.

Im Kartenzahlungs-Popup wird automatisch `Kartenzahlung +3 % (min. 0,20 €)` als zusätzliche
Zeile addiert. Danach muss eine Rundungsoption gewählt werden: `Nicht aufrunden` oder, sofern
sinnvoll, ein dynamisch berechnetes Ziel auf volle Euro, den nächsten 5er oder den nächsten 10er.
Der Button `Mit Karte zahlen` startet SumUp erst nach dieser Auswahl.

Die Kassaansicht `/kassa` zeigt dieselbe Kartenabrechnung im Zahlungsdialog für Kassierer.
`Bar buchen` bleibt eine normale Kassa-/Barbuchung ohne Kartengebühr, `Mit Karte zahlen`
startet die SumUp-Zahlung mit Gebühr und optionalem Aufrunden.

Eine Zahlung legt lokal eine `self_payment_sessions`-Zeile an. Doppelklicks oder wiederholte Requests mit derselben `client_payment_id` verwenden diese bestehende Session und starten keine zweite SumUp-Zahlung.

Nur ein eindeutig erfolgreicher SumUp-Status führt zu `PAID_SUMUP` und setzt die offenen Posten in einer SQLite-Transaktion auf bezahlt. Ein manueller Abbruch fordert auch den Abbruch am SumUp Solo an. Falls SumUp trotzdem noch Erfolg meldet, wird die Zahlung nachträglich als bezahlt verbucht. Bei Fehler, Abbruch ohne erfolgreichen SumUp-Status, Timeout oder unklarem Status bleiben die Posten offen.
## Verified public reader capabilities

Public SumUp documentation checked on 2026-12-13, without credentials or live
provider access: [reader checkout lookup](https://developer.sumup.com/api/readers/get-checkout/index.md),
[termination](https://developer.sumup.com/api/readers/terminate-checkout/index.md)
and [reader status](https://developer.sumup.com/api/readers/).
Checkout lookup exposes checkout/client transaction references, status and integer
minor-unit amount/currency. Reader connectivity alone is not verified payment success.
Termination is asynchronous: HTTP 202 acknowledges dispatch, not cancellation.
Local timeout/expiry or cancellation dispatch must retain reconciliation and UNKNOWN
holds until exact provider evidence resolves the operation. These capabilities do
not establish support for hosted payment links or authorize live acceptance tests.

## Verified public hosted-checkout capabilities

Separate public documentation checked on 2026-12-13, without credentials or live
provider requests: [create](https://developer.sumup.com/api/checkouts/create/index.md),
[retrieve](https://developer.sumup.com/api/checkouts/get/index.md) and
[deactivate](https://developer.sumup.com/api/checkouts/deactivate/index.md).
Creation supports merchant reference, major-unit amount/currency, `valid_until` and
`hosted_checkout.enabled`; the response can contain a hosted checkout URL. Retrieve
uses the provider checkout ID. Exact receipt verification still requires authoritative
transaction evidence, not a callback, redirect or high-level PAID status alone.
Deactivation uses DELETE and cannot deactivate an already processed checkout; retain
late reconciliation after local invalidation or a cancellation attempt. Documentation
does not establish rate limits, guaranteed URL lifetime or atomic cancellation, and
does not authorize a live call or implement RL-14.

The local synthetic creation/deactivation interface now uses an explicit trusted
in-process capability, never a default live transport. Its exact EUR-cent request
includes immutable reference, merchant and aware UTC expiry. One create/delete call
only is permitted per invocation; UNKNOWN, timeout and 409 are never retried.
Official top-level `hosted_checkout_url` is validated when present: HTTPS on exactly
`checkout.sumup.com`, no credentials/explicit port/fragment/whitespace, bounded
length, no configured-secret reflection. The 4096-character bound is local safety,
not a provider limit. Creation and deletion acknowledgement are not payment,
failure, expiry or claim-release proof. Raw responses remain server-only/unwired,
not browser/log/receipt-safe. The subsequent v16 synthetic creation store durably
fixes the original local claim, configuration, amount, reference and expiry before
its one outbound call. A committed attempt permanently prevents recreation after
an uncertain response, including replacement claims. Sanitized acknowledged results
are retained before restart-safe attachment to the existing central debt intent;
no link is exposed while attachment or current claim eligibility is unresolved.
UNKNOWN provider recovery is still an explicit unfinished intervention journey.
Neither this synthetic interface nor a creation acknowledgement establishes payment,
authentic live evidence, production readiness or permission to issue real links.

Central synthetic tick fairness uses durable reconciliation lease epochs before
observation time, so a failing old candidate cannot monopolize a bounded prefix.
An otherwise unleased failed observation records only fenced LEASED/UNKNOWN
evidence; active owners, terminal receipts, source claims and financial holds stay
untouched. This is scheduling progress, never payment-creation retry or proof of
failure. A damaged database which cannot retain that evidence still requires
operator repair; its financial fence is not bypassed.

The local RL-14 read-only continuation adds checkout lookup by exact provider ID
and [authoritative transaction lookup](https://developer.sumup.com/api/transactions/get/index.md)
by transaction `id` using the existing bounded, redirect-free transport. Public
transaction documentation was checked on 2026-12-15 without credentials. Synthetic
tests verify encoded identities, pre-request validation and single-call propagation
of missing/uncertain results. These helpers are not routed or activated: they create
no checkout, infer no paid/failure decision, allocate no receipt and change no debt
or credit. Exact ownership/amount/merchant/currency verification and durable leased
reconciliation remain unfinished.

The local pure `verify_hosted_receipt` continuation binds a server-owned immutable
intent to exact checkout ID/reference, merchant, EUR cents and PAID status plus an
authoritative transaction with the checkout's exact transaction ID, merchant,
amount/currency and SUCCESSFUL status. Numeric major-unit amounts are compared with
Decimal without rounding; missing, non-finite, fractional-cent, refunded or
mismatched evidence rejects. It returns an immutable evidence object only: no
network call, paid flag, allocation, credit posting or durable deduplication.
This is not a routed reconciliation service or proof that the caller supplied
authentic lookup data; durable provider identity, leases, late/duplicate holds and
atomic allocation remain required before payable links or self-top-up. The
subsequent synthetic-only implementation below does not establish live authenticity.

The subsequent local synthetic fixture increment exercises the real verifier with
queued lookup-only evidence: UNKNOWN followed by late exact success, identical
duplicate receipts, mismatches and fixture restart with original identities. Nine
deterministic tests passed independently. Fixture snapshots are in-memory test
state, not durable application receipts or permission to retry provider creation.
The subsequent v13/v14 local implementation uses migration-backed central leased
reconciliation and exact-source synthetic debt allocation. It is not routed or
activated for live use.

## Local synthetic reconciliation and allocation

The independently reviewed v13 foundation binds immutable provider identities to
existing local debt claims. It commits a fenced lease before bounded injected
lookups outside the database transaction, then revalidates ownership and expiry
before retaining evidence. UNKNOWN, missing responses, cancellation and late/source
drift remain held; an exact receipt alone does not mark debt paid. Merchant and
provider-transaction identity collisions require intervention.

The independently reviewed v14 allocation API explicitly consumes an exact held
synthetic receipt against its still-active, unexpired local reservation. One
transaction validates original CONSUME source attribution and competing writers,
writes existing PAID_SUMUP details plus immutable source allocations and replay
evidence, closes only claimed quantities, and releases the reservation. Original
consumption and historical NONPAYABLE/NOT_ISSUED request evidence remain unchanged.
Matching historical payments without exact source attribution reject rather than
inventing ownership. Fault, restart, concurrent duplicate and isolated recovery
tests exercise this boundary; see [migration safety](migration-safety.md).

These APIs require an explicit in-process synthetic lookup capability and have no
runtime routes, provider creation calls or live activation. Synthetic receipt
evidence is not authentic live-payment proof. Credit self-top-up is the next local
integration slice; protected provider configuration, all-writer operational
acceptance and payable links remain separate gates.

## Transport safety boundary

The transport increment rejects redirects rather than forwarding credentials or
replaying payment-creating requests. It bounds provider responses to 1 MiB and
returns fixed, secret-free errors instead of provider bodies or exception details.
Malformed, oversized or uncertain responses do not prove payment failure; existing
UNKNOWN/reconciliation safeguards remain authoritative. No automatic retry is added.
This does not approve alternate API hosts or replace configuration/activation gates.
