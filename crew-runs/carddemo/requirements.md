# Requirements: CBACT04C (CardDemo interest calculation)

Hand-written from `spec.json`. Not rendered by `ringer spec-check`.

## Summary

Batch interest calculator (job INTCALC). It reads the transaction-category balance file in key order. For each row it finds the interest rate of the account's disclosure group, writes one monthly-interest transaction, and sums the interest per account. When the next account starts, it adds the sum to the previous account's balance, zeroes that account's cycle credit and debit, and rewrites it.

## Files

| Name | Role | Layout |
|---|---|---|
| TCATBALF | input | Indexed, read in key order. Key: account 9(11) + type X(2) + category 9(4). Then balance S9(9)V99, 22 bytes filler. 50 bytes. |
| XREFFILE | input | Indexed. Key: card X(16). Alternate key: account 9(11) at offset 25, no duplicates. 50 bytes. |
| DISCGRP | input | Indexed. Key: group X(10) + type X(2) + category 9(4). Then rate S9(4)V99 (annual percent). 50 bytes. |
| ACCTFILE | input-output | Indexed, key account 9(11). 300 bytes. Rewritten in place. |
| TRANSACT | output | Sequential, 350-byte records. Created even when empty. |

## Rules

### R1. Process balance rows in file order
When: the run starts and all five files open with status 00.
Shall: read TCATBALF in ascending key order until end of file. An empty TCATBALF gives no transactions and no account updates.
Edge: empty input leaves TRANSACT empty and ACCTFILE unchanged, exit 0. A read status other than 00 or 10 abends.
Source: 1000-TCATBALF-GET-NEXT, 0000-TCATBALF-OPEN

### R2. Account break: load account and card
When: a row's account id differs from the previous row's (the first row always counts).
Shall: set the running total WS-TOTAL-INT to 0. Read the account by id. Read the XREF row by its alternate key (account id) and keep the card number. Both reads happen only at a break.
Edge: account missing, abend. No XREF row, abend.
Source: 1100-GET-ACCT-DATA, 1110-GET-XREF-DATA

### R3. Update the previous account at a break
When: a new account starts and it is not the first row.
Shall: add WS-TOTAL-INT to ACCT-CURR-BAL of the previous account. Set its cycle credit and cycle debit to 0. Rewrite the record. Other fields stay as they were. This happens even if the account earned no interest.
Edge: ACCT-CURR-BAL is S9(10)V99. Overflow drops high-order digits. Negative interest lowers the balance.
Source: 1050-UPDATE-ACCOUNT

### R4. Find the interest rate
When: every row, after R2 and R3.
Shall: read DISCGRP with key (account group id, row type, row category). If found, use its rate. If not found (status 23), print two messages, read again with group `DEFAULT` and the same type and category, and use that rate.
Edge: group id compare is exact over 10 characters, space padded. `DEFAULT` missing, abend. Any status other than 00 or 23 on the first read, abend.
Source: 1200-GET-INTEREST-RATE, 1200-A-GET-DEFAULT-INT-RATE

### R5. Skip zero rates
When: after R4.
Shall: if the rate is 0, do nothing for the row. No transaction, no change to the total, no TRAN-ID number used. Otherwise run R6, then the empty fee paragraph.
Edge: a negative rate is not zero. It gives a negative amount.
Source: 1300-COMPUTE-INTEREST, 1400-COMPUTE-FEES

### R6. Monthly interest amount
When: the rate is not 0.
Shall: `WS-MONTHLY-INT = (TRAN-CAT-BAL * DIS-INT-RATE) / 1200`, stored into S9(9)V99. The intermediate result is exact. The store truncates toward zero to 2 decimals (no ROUNDED) and drops digits above 9 integer digits. Then add it to WS-TOTAL-INT (S9(9)V99, same overflow behaviour).
Edge: 1000.00 * 17.25 / 1200 = 14.375 becomes 14.37. -23.7375 becomes -23.73. 999999999.99 * 9999.99 overflows 9 integer digits. Balance 0.00 with a non-zero rate writes a transaction of 0.00.
Source: 1300-COMPUTE-INTEREST

### R7. Write one interest transaction
When: each time R6 runs.
Shall: add 1 to WS-TRANID-SUFFIX (9(6), starts at 0, never reset). Write one TRANSACT record:

| Field | Value |
|---|---|
| TRAN-ID | PARM-DATE (10 chars) + 6-digit counter |
| TRAN-TYPE-CD | `01` |
| TRAN-CAT-CD | 0005 |
| TRAN-SOURCE | `System`, padded to 10 |
| TRAN-DESC | `Int. for a/c ` + ACCT-ID (11 digits), padded to 100 |
| TRAN-AMT | WS-MONTHLY-INT |
| TRAN-MERCHANT-ID | 0 |
| Merchant name, city, zip | spaces |
| TRAN-CARD-NUM | card number from XREF |
| TRAN-ORIG-TS, TRAN-PROC-TS | timestamp from R8 |
| Filler (20) | spaces |

Edge: the counter runs across all accounts. After 999999 it loses its high digit. Type and category are fixed, not copied from the row. PARM-DATE is not validated.
Source: 1300-B-WRITE-TX

### R8. Timestamp format
When: building each transaction.
Shall: format FUNCTION CURRENT-DATE as `YYYY-MM-DD-HH.MM.SS.hh0000` (26 chars). Under test the clock is fixed.
Edge: clock `2026103112000000+0000` gives `2026-10-31-12.00.00.000000`.
Source: Z-GET-DB2-FORMAT-TIMESTAMP

### R9. Abend on any file error
When: any open, read, rewrite, write or close returns an unaccepted status, or a required record is missing (R2, R4).
Shall: display an error and the status, then call CEE3ABD with code 999. The run ends with a non-zero exit status. Nothing is rolled back.
Edge: output files hold only what was done before the abend. The account being accumulated is not rewritten.
Source: 9999-ABEND-PROGRAM, 9910-DISPLAY-IO-STATUS

### R10. Console messages
Shall: DISPLAY start and end messages, every balance row read, and error text to standard output. These are not data outputs.
Edge: only exit status, TRANSACT and ACCTFILE must match.
Source: 1000-TCATBALF-GET-NEXT

## Quirks (a faithful port must reproduce these)

1. **The last account is never updated.** 1050-UPDATE-ACCOUNT runs only when a new account starts. At end of file the loop stops before its ELSE branch can run. The last account keeps its old balance and cycle totals, though its transactions were written. A single-account run updates nothing.
2. **Interest is truncated, not rounded.** Use Decimal with ROUND_DOWN at the store.
3. **High-order digits are lost silently.** WS-MONTHLY-INT and WS-TOTAL-INT keep 9 integer digits. ACCT-CURR-BAL keeps 10. The transaction counter keeps 6.
4. **DEFAULT fallback.** A missing group is retried with `DEFAULT`. If that is missing too, abend.
5. **Fees are not implemented.** 1400-COMPUTE-FEES only holds EXIT.
6. **Transaction type and category are fixed** (`01`, 0005). The id counter is global to the run.
7. **Accounts without balance rows are untouched.**
8. **Zero-rate accounts are still reset.** No transaction, but cycle credit and debit are zeroed at the break (unless the account is last).
9. **Abend leaves partial output.**
