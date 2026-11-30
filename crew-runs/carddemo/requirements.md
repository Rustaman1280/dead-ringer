# Requirements Document: CBACT04C

## Introduction

Batch interest calculator (job INTCALC). It reads the transaction-category balance file in key order. For each row it finds the interest rate of the account's disclosure group, writes one monthly-interest transaction, and sums the interest per account. When the next account starts, it adds the sum to the previous account's balance, zeroes that account's cycle credit and debit, and rewrites it.

_Excavated by the Dead Ringer Archaeologist. Each rule cites its source paragraph._

## Requirements

### R1: Process balance rows in file order

Source: `1000-TCATBALF-GET-NEXT`, `0000-TCATBALF-OPEN`

#### Acceptance Criteria

1. WHEN The run starts and all five files open with status 00 THEN the program SHALL Read TCATBALF sequentially in ascending key order (account id, type code, category code) until end of file. Handle every row with the steps below. An empty TCATBALF produces no transactions and no account updates.
2. Edge case: Empty TCATBALF: TRANSACT is created empty, ACCTFILE is unchanged, exit status 0.
3. Edge case: Any non-00, non-10 read status abends.

### R2: Account break: load account and card

Source: `1100-GET-ACCT-DATA`, `1110-GET-XREF-DATA`

#### Acceptance Criteria

1. WHEN A row's account id differs from the previous row's account id (the first row always counts as a break) THEN the program SHALL Set the running interest total WS-TOTAL-INT to 0. Read the account record by account id (random read). Read the XREF record by its alternate key, the account id, and keep XREF-CARD-NUM. Both reads happen only at a break, not for every row.
2. Edge case: Account missing from ACCTFILE: abend.
3. Edge case: No XREF row for the account: abend.
4. Edge case: The first row never triggers an account update.

### R3: Update the previous account at a break

Source: `1050-UPDATE-ACCOUNT`

#### Acceptance Criteria

1. WHEN A row starts a new account and it is not the first row THEN the program SHALL Before loading the new account, add WS-TOTAL-INT to ACCT-CURR-BAL of the previous account, set ACCT-CURR-CYC-CREDIT and ACCT-CURR-CYC-DEBIT to 0, and rewrite the previous account record in ACCTFILE. All other account fields are written back unchanged. The rewrite happens even if the previous account earned no interest, so its cycle fields are zeroed anyway.
2. Edge case: Account whose rows all have rate 0: balance unchanged, cycle credit and debit still zeroed.
3. Edge case: ACCT-CURR-BAL is S9(10)V99. An addition that overflows 10 integer digits drops the high-order digits (no ON SIZE ERROR).
4. Edge case: Negative total interest reduces the balance.

### R4: Find the interest rate

Source: `1200-GET-INTEREST-RATE`, `1200-A-GET-DEFAULT-INT-RATE`

#### Acceptance Criteria

1. WHEN For every balance row, after R2 and R3 THEN the program SHALL Read DISCGRP with key (ACCT-GROUP-ID of the current account, TRANCAT-TYPE-CD, TRANCAT-CD). If the record exists, use its DIS-INT-RATE. If the key is not found (status 23), print two messages, read again with the same type and category but group id 'DEFAULT', and use that rate.
2. Edge case: Group id compare is exact on 10 characters, space padded.
3. Edge case: DEFAULT record also missing: abend.
4. Edge case: Any status other than 00 or 23 on the first read: abend.

### R5: Skip zero rates

Source: `1400-COMPUTE-FEES`, `1300-COMPUTE-INTEREST`

#### Acceptance Criteria

1. WHEN After R4 THEN the program SHALL If DIS-INT-RATE equals 0, do nothing for this row: no transaction, no change to the running total, no TRAN-ID number used. Otherwise run R6 and then the (empty) fee paragraph.
2. Edge case: A negative rate is not zero, so it produces a transaction with negative amount.

### R6: Monthly interest amount

Source: `1300-COMPUTE-INTEREST`

#### Acceptance Criteria

1. WHEN The rate is not 0 THEN the program SHALL WS-MONTHLY-INT = (TRAN-CAT-BAL * DIS-INT-RATE) / 1200, stored into S9(9)V99. The rate is an annual percent, so /1200 gives a monthly fraction. The intermediate result is exact. It is cut (truncated toward zero, not rounded) to 2 decimals when stored. High-order digits beyond 9 integer digits are dropped. Then ADD WS-MONTHLY-INT TO WS-TOTAL-INT (S9(9)V99, same overflow behaviour).
2. Edge case: Balance 1000.00 * rate 17.25 / 1200 = 14.375 becomes 14.37.
3. Edge case: Negative balance 23.7375 magnitude: result goes toward zero, for example -23.7375 becomes -23.73.
4. Edge case: Balance 999999999.99 with rate 9999.99 overflows 9 integer digits: leading digits are lost.
5. Edge case: Balance 0.00 with non-zero rate: writes a transaction with amount 0.00.

### R7: Write one interest transaction

Source: `1300-B-WRITE-TX`

#### Acceptance Criteria

1. WHEN Each time R6 runs THEN the program SHALL Add 1 to the counter WS-TRANID-SUFFIX (9(6), starts at 0, never reset). Write one 350-byte TRANSACT record: TRAN-ID = PARM-DATE (10 chars) followed by the 6-digit counter (16 chars). TRAN-TYPE-CD '01'. TRAN-CAT-CD 0005. TRAN-SOURCE 'System' padded to 10. TRAN-DESC = 'Int. for a/c ' + ACCT-ID (11 digits), padded with spaces to 100. TRAN-AMT = WS-MONTHLY-INT. TRAN-MERCHANT-ID 0. Merchant name, city and zip are spaces. TRAN-CARD-NUM = XREF-CARD-NUM of the account. TRAN-ORIG-TS and TRAN-PROC-TS are both the timestamp from R8. The 20-byte filler is spaces.
2. Edge case: The counter counts transactions across all accounts, so ids run 000001, 000002, ... over the whole file.
3. Edge case: After 999999 transactions the 6-digit counter overflows and loses its high digit.
4. Edge case: Type and category on the transaction are fixed ('01', 0005), not those of the balance row.
5. Edge case: PARM-DATE is not validated. It is the 10 characters given, space padded or cut to 10.

### R8: Timestamp format

Source: `Z-GET-DB2-FORMAT-TIMESTAMP`

#### Acceptance Criteria

1. WHEN Building each transaction THEN the program SHALL Take FUNCTION CURRENT-DATE (YYYYMMDDHHMMSShh...) and format it as YYYY-MM-DD-HH.MM.SS.hh0000 (26 characters): the hundredths go in two digits and '0000' follows. Under test the clock is fixed, so every record carries the same value.
2. Edge case: Clock 2026103112000000+0000 gives 2026-10-31-12.00.00.000000.

### R9: Abend on any file error

Source: `9999-ABEND-PROGRAM`, `9910-DISPLAY-IO-STATUS`

#### Acceptance Criteria

1. WHEN Any open, read, rewrite, write or close returns a status the program does not accept, or a required record is missing (R2, R4) THEN the program SHALL Display an error message and the file status, then call CEE3ABD with code 999. The run ends with a non-zero exit status. Work already done stays: transactions already written and accounts already rewritten are kept, and the abended step has no further effect.
2. Edge case: Output files after an abend hold only what was done before it.
3. Edge case: The account being accumulated when the abend happens is not rewritten.

### R10: Console messages

Source: `1000-TCATBALF-GET-NEXT`

#### Acceptance Criteria

1. WHEN During the run THEN the program SHALL The program DISPLAYs start and end messages, every balance row read, and error text. These go to standard output and are not part of the data outputs (TRANSACT, ACCTFILE).
2. Edge case: Exit status and the two data files are what must match.

## Quirks to preserve

- **The last account is never updated** 1050-UPDATE-ACCOUNT runs only when a new account starts. When the last row is read and end of file is reached, the loop ends. The ELSE branch that would call 1050-UPDATE-ACCOUNT is never reached, because the loop condition END-OF-FILE = 'Y' stops first. So the last account in TCATBALF keeps its old balance and cycle totals, even though its interest transactions were written. A single-account run updates nothing. `1050-UPDATE-ACCOUNT`, `1000-TCATBALF-GET-NEXT`
- **Interest is truncated, not rounded** COMPUTE has no ROUNDED. 23.7375 becomes 23.73. A port that rounds is wrong on most inputs. Use Decimal and ROUND_DOWN at the store. `1300-COMPUTE-INTEREST`
- **Silent loss of high-order digits** WS-MONTHLY-INT and WS-TOTAL-INT hold 9 integer digits, and there is no ON SIZE ERROR. A large balance times a large rate silently keeps only the low 9 integer digits, with the sign. The same holds for ACCT-CURR-BAL (10 digits) and the 6-digit transaction counter. `1300-COMPUTE-INTEREST`, `1050-UPDATE-ACCOUNT`, `1300-B-WRITE-TX`
- **DEFAULT group fallback** A missing group/type/category record is not an error. The program retries with group 'DEFAULT' and the same type and category. If that is missing too, it abends. `1200-GET-INTEREST-RATE`, `1200-A-GET-DEFAULT-INT-RATE`
- **Fees are not implemented** 1400-COMPUTE-FEES only contains EXIT. It has no effect on any output. `1400-COMPUTE-FEES`
- **Transaction type and category are hard-coded** Every interest transaction has type '01' and category 0005, whatever the balance row's type and category were. The transaction id counter is global to the run, not per account. `1300-B-WRITE-TX`
- **Accounts without balance rows are untouched** Only accounts that appear in TCATBALF are read or rewritten. Every other ACCTFILE record is carried through unchanged. `1100-GET-ACCT-DATA`, `1050-UPDATE-ACCOUNT`
- **Zero-rate accounts are still reset** An account with only zero-rate rows gets no transaction, but at its account break its cycle credit and debit are still set to 0 and the record is rewritten (unless it is the last account, see the first quirk). `1050-UPDATE-ACCOUNT`
- **Abend leaves partial output** On abend nothing is rolled back. Accounts rewritten and transactions written before the failure stay in the output files. `9999-ABEND-PROGRAM`
