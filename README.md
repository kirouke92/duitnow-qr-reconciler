# DuitNow QR Reconciler

Compare merchant QR receipts against orders in MYR. The program reads local CSV files and produces review reports without accessing a bank, moving money or changing the inputs. It works with normalized exports and has no affiliation with a payment network.

## Run a worked example

Use Python 3.9+ with the standard library. Open a terminal in the source directory.

```sh
python3 -m unittest -v
python3 -c 'from pathlib import Path; from test_reconcile import sample; sample(Path("private"))'
python3 reconcile.py private reports/first
cat reports/first/candidates.csv
```

A MYR 41 receipt pays MYR 35 on order A. The remaining **MYR 6** appears against order B. Add the line `R1,B,6.00` to private/splits.csv and run again with output directory `reports/second`. Both balances now reach zero after proposals. A duplicate row for R1 counts once.

## Input contract

Use UTF-8 comma-separated files with these exact headers. Convert provider-specific columns first. Use one settlement period per run and identifiers unique across that period.

| File | Header | Rules |
|---|---|---|
| receipts.csv | id,amount,phone | One row per transaction |
| orders.csv | id,amount,phone | One row per order |
| splits.csv (optional) | receipt,order,amount | One allocation per ID pair. Sum repeated pairs before import |

Amounts are positive decimal MYR with up to two fractional digits. Phone accepts a Malaysian mobile number starting with 01, 601 or +601, or an empty field. Use text format in spreadsheets to retain leading zeroes. IDs begin with a letter or digit and may contain dots, underscores and hyphens.

## Read the reports

1. Check duplicates.csv. Repeated identical IDs are counted once. Conflicting duplicates stop the run.
2. Review matches.csv. Manual allocations run first. Only untouched rows with a unique phone and amount on **both** sides receive a proposal. A shared phone or recycled ID can mislead. Check the original payment evidence.
3. Inspect receipts.csv and orders.csv for balances after proposals. The open orders in candidates.csv list phone matches first, then partial receipts, then other available receipts. One receipt can appear under multiple orders. These choices do not reserve money.
4. To override a proposal, edit the input splits and run into a fresh folder. Overallocations and repeated pairs are rejected.

This utility targets small daily batches. Candidate lists can grow quadratically. It does not handle refunds, cross-currency payments or verification of bank settlement. Keep real inputs, identifiers and reports private. For contributions include a synthetic regression test. MIT licensed.
