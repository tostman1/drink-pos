---
name: drink-pos-financial-integrity
description: Make safe Drink-POS financial changes: server-calculated totals, uncertain-payment handling, correction/audit/round-cancellation/payment contracts, failing regression first; use for payments, credit, rounds, corrections, reporting.
---

# Drink-POS financial integrity

Binding rules come from [AGENTS.md](../../../AGENTS.md) (Preserve runtime and
financial behavior) and the affected entries in
[requirements.json](../../../docs/requirements.json); this skill only orders
the work. Commands run from the repository root; check `$LASTEXITCODE` after
each dependent PowerShell step.

## Workflow

1. Identify the `DP-*`/`EF-*`/`RL-*` requirement ID first and read its test
   references. Open debt, the `event_open` tally and named
   `event_sessions`/`event_lines` are distinct; none is interchangeable with
   payment or settlement. Never infer unresolved accounting policy
   (settlement, fees, taxes remain open decisions).

2. Failing regression before any behavior change, in the owning module:
   `tests/test_financial_integrity.py`, `tests/test_financial_history.py`,
   `tests/test_transaction_integrity.py`, `tests/test_review_reporting.py`,
   `tests/test_credit_ledger.py`, `tests/test_payments.py`.

   ```powershell
   python -m unittest discover -s tests -p test_credit_ledger.py -v
   if ($LASTEXITCODE -ne 0) { Write-Error "Regression still failing or errored"; exit 1 }
   ```

3. Implement the smallest change that preserves: server-calculated totals;
   uncertain results never mark debt paid; no blind payment-creation retries;
   cancellation/timeout never assumed as failure; offline writes limited to
   ordinary member drink bookings; German wording, EUR, decimal comma and CSV
   encoding unchanged.

4. Financial changes require the correction/audit, round-cancellation,
   financial-history and payment contracts to stay green, plus the targeted
   iteration profile:

   ```powershell
   python scripts\standard_checks.py --profile credit
   if ($LASTEXITCODE -ne 0) { Write-Error "Targeted credit checks failed"; exit 1 }
   python scripts\standard_checks.py
   if ($LASTEXITCODE -ne 0) { Write-Error "Full gate failed"; exit 1 }
   ```

5. SumUp fail-closed: while a provider is incomplete, unverified, inactive or
   unavailable, expose no normal card/Self-Pay/fee/rounding controls and make
   no card-creation calls; no fake payment, production rejects fake/test
   providers. Cash stays subject to holds.

## Evidence and stops

- Report command, environment, RED/GREEN results and which financial contracts
  executed; warnings and skips are evidence gaps.
- Unknown provider outcomes stay held for intervention — no unsafe replay, no
  automatic refund, no marking debt paid.
- The full un-profiled gate is required before push/PR delivery; exact-head CI
  is required before integration. Real terminal acceptance (MV-04) is a separate authorized
  manual gate.
