# Requirements Document: CBACT04C

## Introduction

Batch interest calculator. It reads the transaction-category balance file (TCATBALF) sequentially, grouped by account. For each category balance it looks up the interest rate for the account's disclosure group (falling back to the 'DEFAULT' group). If the rate is non-zero it writes one interest transaction to TRANSACT with amount balance*rate/1200 truncated to cents. The per-account interest total is added to the account's current balance and the cycle credit and debit are zeroed when the next account starts. The last account in the file is never updated (see quirks).

_Excavated by the Dead Ringer Archaeologist. Each rule cites its source paragraph._

## Requirements

### R1: Startup and file opens

Source: `0000-TCATBALF-OPEN`, `0100-XREFFILE-OPEN`, `0200-DISCGRP-OPEN`, `0300-ACCTFILE-OPEN`, `0400-TRANFILE-OPEN`, `9000-TCATBALF-CLOSE`, `9100-XREFFILE-CLOSE`, `9200-DISCGRP-CLOSE`, `9300-ACCTFILE-CLOSE`, `9400-TRANFILE-CLOSE`

#### Acceptance Criteria

1. WHEN Start of run, before any record is processed (main line, then the open paragraphs) THEN the program SHALL Display 'START OF EXECUTION OF PROGRAM CBACT04C'. Open TCATBALF, XREFFILE and DISCGRP as input, ACCTFILE as I-O, and TRANSACT as output, in that order. If any open does not return status '00', display an error text and the file status, then abend (R11). At normal end, close all five files in the same order (each close must return '00' or the run abends). Then display 'END OF EXECUTION OF PROGRAM CBACT04C' and GOBACK with normal exit status.
2. Edge case: A missing input file gives an open status other than '00' and an abend.
3. Edge case: An empty TCATBALF gives no transactions, no account rewrites and a normal exit, with TRANSACT created empty.

### R2: Sequential read of category balances

Source: `1000-TCATBALF-GET-NEXT`

#### Acceptance Criteria

1. WHEN Each iteration of the main loop while END-OF-FILE is 'N' THEN the program SHALL Read the next TCATBALF record into TRAN-CAT-BAL-RECORD (acct id 9(11), type cd X(2), cat cd 9(4), balance S9(9)V99). Status '00' means a record was read: add 1 to WS-RECORD-COUNT and DISPLAY the whole 50-byte record to stdout. Status '10' sets END-OF-FILE to 'Y', which ends the loop without processing that iteration. Any other status displays 'ERROR READING TRANSACTION CATEGORY FILE' and abends. Records are processed in key order, so records of one account are contiguous.
2. Edge case: WS-RECORD-COUNT is only incremented and never output.

### R3: Account control break

Source: `1050-UPDATE-ACCOUNT`, `1100-GET-ACCT-DATA`, `1110-GET-XREF-DATA`

#### Acceptance Criteria

1. WHEN A TCATBALF record's account id (compared as 11 characters) differs from WS-LAST-ACCT-NUM. WS-LAST-ACCT-NUM starts as spaces, so the first record always triggers it THEN the program SHALL If this is not the first record (WS-FIRST-TIME not 'Y'), perform 1050-UPDATE-ACCOUNT for the previous account (R7). Otherwise set WS-FIRST-TIME to 'N' and do no update. Then set WS-TOTAL-INT to 0 and WS-LAST-ACCT-NUM to the new account id. Read the new account (R4) and then the cross-reference for it (R5).
2. Edge case: The update of the previous account happens before the new account is read, so ACCOUNT-RECORD still holds the previous account's data at that moment.
3. Edge case: An account with a single TCATBALF record still goes through all of this.

### R4: Account lookup

Source: `1100-GET-ACCT-DATA`

#### Acceptance Criteria

1. WHEN At each account break THEN the program SHALL Random READ of ACCTFILE with key = TCATBALF account id, into ACCOUNT-RECORD. If the key is not found, display 'ACCOUNT NOT FOUND: ' and the id. Any status other than '00' (including 23) then displays 'ERROR READING ACCOUNT FILE' and abends.
2. Edge case: A TCATBALF account that is missing from ACCTFILE abends the run.

### R5: Card cross-reference lookup

Source: `1110-GET-XREF-DATA`

#### Acceptance Criteria

1. WHEN At each account break, after R4 THEN the program SHALL Random READ of XREFFILE by the alternate key account id (11 digits) into CARD-XREF-RECORD. If not found, display 'ACCOUNT NOT FOUND: ' and the id. Any status other than '00' displays 'ERROR READING XREF FILE' and abends. XREF-CARD-NUM from this record is later copied into every interest transaction of the account.
2. Edge case: An account with no xref entry abends the run, even if it would have produced no interest.

### R6: Interest-rate lookup with DEFAULT fallback

Source: `1200-GET-INTEREST-RATE`, `1200-A-GET-DEFAULT-INT-RATE`

#### Acceptance Criteria

1. WHEN For every TCATBALF record, after the break handling THEN the program SHALL Build the DISCGRP key from ACCT-GROUP-ID of the current account, TRANCAT-TYPE-CD and TRANCAT-CD. Do a random READ into DIS-GROUP-RECORD. Status '00' uses the rate found. Status '23' (not found) displays 'DISCLOSURE GROUP RECORD MISSING' and 'TRY WITH DEFAULT GROUP CODE'. It then sets the key's group id to 'DEFAULT' (type and category unchanged) and reads again. If the second read does not return '00', it displays 'ERROR READING DEFAULT DISCLOSURE GROUP' and abends. Any other status on the first read displays 'ERROR READING DISCLOSURE GROUP FILE' and abends. DIS-INT-RATE (S9(4)V99, an annual percent) is then taken from the record read.
2. Edge case: The key is looked up on every record (the group id is re-moved from ACCT-GROUP-ID each time), so an earlier fallback does not carry over.
3. Edge case: A missing DEFAULT row for that type and category abends.
4. Edge case: ACCT-GROUP-ID is spaces or unknown: the key is not found and the DEFAULT fallback is used.

### R7: Account update

Source: `1050-UPDATE-ACCOUNT`

#### Acceptance Criteria

1. WHEN At an account break that is not the first one (R3) THEN the program SHALL Compute ACCT-CURR-BAL = ACCT-CURR-BAL + WS-TOTAL-INT. ADD has no ON SIZE ERROR, so a result larger than S9(10)V99 loses its high-order digits. Set ACCT-CURR-CYC-CREDIT and ACCT-CURR-CYC-DEBIT to 0. REWRITE the 300-byte account record from ACCOUNT-RECORD, which keeps all other fields as read. A status other than '00' displays 'ERROR RE-WRITING ACCOUNT FILE' and abends.
2. Edge case: The rewrite and cycle reset happen even when WS-TOTAL-INT is 0 or no interest was computed for the account.
3. Edge case: The sign of WS-TOTAL-INT is honoured (negative interest reduces the balance).
4. Edge case: Accounts that never appear in TCATBALF are not touched.

### R8: Zero rate skips interest

Source: `1300-COMPUTE-INTEREST`, `1400-COMPUTE-FEES`

#### Acceptance Criteria

1. WHEN After the rate lookup THEN the program SHALL If DIS-INT-RATE = 0, do nothing for this record: no transaction is written, the total is unchanged and the transaction-id counter is not incremented. Otherwise perform 1300-COMPUTE-INTEREST and then 1400-COMPUTE-FEES (an empty stub).
2. Edge case: A negative non-zero rate is processed like any other.
3. Edge case: The rate is tested after the DEFAULT fallback, so a DEFAULT rate of 0 also skips.

### R9: Monthly interest computation

Source: `1300-COMPUTE-INTEREST`

#### Acceptance Criteria

1. WHEN For each record with a non-zero rate THEN the program SHALL WS-MONTHLY-INT (S9(9)V99) = (TRAN-CAT-BAL * DIS-INT-RATE) / 1200 with no ROUNDED, so the result is truncated toward zero to 2 decimals. Then ADD WS-MONTHLY-INT TO WS-TOTAL-INT (S9(9)V99, per-account running sum of the truncated values, reset at each account break). With no ON SIZE ERROR, either result keeps only its low-order 9 integer digits when it overflows. Then perform 1300-B-WRITE-TX.
2. Edge case: Example: balance 1000.00 and rate 18.00 give 15.00; balance 0.50 and rate 1.00 give 0.00 (still written).
3. Edge case: A negative balance gives negative interest, truncated toward zero (-0.019 becomes -0.01).
4. Edge case: A zero balance with a non-zero rate gives a transaction with amount 0.00.
5. Edge case: The sum of the truncated per-category amounts is added, not a truncation of the total.

### R10: Interest transaction record

Source: `1300-B-WRITE-TX`, `Z-GET-DB2-FORMAT-TIMESTAMP`

#### Acceptance Criteria

1. WHEN For each interest amount computed in R9 THEN the program SHALL Add 1 to WS-TRANID-SUFFIX (9(6), run-wide, never reset). Set TRAN-ID to PARM-DATE (10 chars as passed, not validated) followed by the 6-digit suffix, 16 characters in total. Set TRAN-TYPE-CD='01', TRAN-CAT-CD=0005, TRAN-SOURCE='System' padded with spaces. Set TRAN-DESC to 'Int. for a/c ' followed by the 11-digit ACCT-ID (24 characters, rest spaces). Set TRAN-AMT to WS-MONTHLY-INT (S9(9)V99, signed, per-record amount, not the running total), TRAN-MERCHANT-ID=0, and merchant name, city and zip to spaces. Set TRAN-CARD-NUM to XREF-CARD-NUM of the current account. TRAN-ORIG-TS and TRAN-PROC-TS both get the timestamp from CURRENT-DATE as 'YYYY-MM-DD-HH.MM.SS.hh0000' (hh = hundredths of a second, then '0000'). The trailing 20-byte filler stays spaces. WRITE the 350-byte record to TRANSACT. A status other than '00' displays 'ERROR WRITING TRANSACTION RECORD' and abends.
2. Edge case: The first record's suffix is 000001; the suffix wraps to 000000 after 999999 because ADD has no size error.
3. Edge case: With RINGER_CLOCK=2026103112000000+0000 the timestamp is 2026-10-31-12.00.00.000000.
4. Edge case: The transaction category written is always 5 and the type '01', regardless of the source category.
5. Edge case: Transaction ids repeat across runs if the same PARM-DATE is used, and repeat within a run after 1,000,000 records.

### R11: Abend behaviour

Source: `9999-ABEND-PROGRAM`, `9910-DISPLAY-IO-STATUS`

#### Acceptance Criteria

1. WHEN Any open, read, rewrite, write or close error described above, or a missing account, xref or default disclosure group THEN the program SHALL Display an error message and the file status (9910), then display 'ABENDING PROGRAM' and CALL 'CEE3ABD' with ABCODE=999 and TIMING=0. The run ends with a non-zero exit status and nothing further is processed. Records already written to TRANSACT and accounts already rewritten stay as they were.
2. Edge case: There is no ON SIZE ERROR anywhere, so numeric overflow never abends.
3. Edge case: No abend is triggered by a zero-record input.

## Quirks to preserve

- **Last account is never updated** The final 1050-UPDATE-ACCOUNT is in the ELSE branch of 'IF END-OF-FILE = N', but the loop is 'PERFORM UNTIL END-OF-FILE = Y'. When end of file sets END-OF-FILE to 'Y' the loop ends, so that branch is dead code. The last account in TCATBALF gets its interest transactions written to TRANSACT, but its ACCT-CURR-BAL is not increased and its cycle credit and debit are not zeroed. It is not rewritten at all. If TCATBALF contains only one account, no account is rewritten. `1000-TCATBALF-GET-NEXT`, `1050-UPDATE-ACCOUNT`
- **Interest is truncated, never rounded** COMPUTE has no ROUNDED. Each category's interest is truncated toward zero to cents, and overflow of the 9-digit integer part of WS-MONTHLY-INT, WS-TOTAL-INT or ACCT-CURR-BAL silently drops high-order digits. `1300-COMPUTE-INTEREST`, `1050-UPDATE-ACCOUNT`
- **Zero-amount transactions are written** A transaction is written whenever the rate is non-zero, even if the truncated interest is 0.00 (small or zero balance). `1300-COMPUTE-INTEREST`, `1300-B-WRITE-TX`
- **Transaction id suffix is global and 6 digits** WS-TRANID-SUFFIX counts all interest transactions in the run (not per account) and wraps silently after 999999. TRAN-ID = PARM-DATE(10) + suffix(6) with no validation of PARM-DATE or PARM-LENGTH. `1300-B-WRITE-TX`
- **Default-rate fallback only on status 23** Only a not-found first read (status 23) causes the 'DEFAULT' group lookup. The fallback keeps the same type and category codes. A missing DEFAULT row abends the run. The messages 'DISCLOSURE GROUP RECORD MISSING' and 'TRY WITH DEFAULT GROUP CODE' go to stdout. `1200-GET-INTEREST-RATE`, `1200-A-GET-DEFAULT-INT-RATE`
- **Account rewritten even without interest, and unconditional cycle reset** Every account that is not the last one in TCATBALF has its cycle credit and debit zeroed and is rewritten, even when its categories all had zero rates. `1050-UPDATE-ACCOUNT`
- **Fees paragraph is a stub** 1400-COMPUTE-FEES contains only EXIT, so no fees are computed. `1400-COMPUTE-FEES`
- **Missing account or xref abends even for accounts that would earn no interest** Lookups at the account break happen before the rate lookup. A missing account or xref record abends the run even if all of that account's rates are zero. `1100-GET-ACCT-DATA`, `1110-GET-XREF-DATA`
- **Diagnostic stdout per record** Each TCATBALF record is DISPLAYed in full. The two start and end banners and the error messages are also printed. Only the files are business output. `1000-TCATBALF-GET-NEXT`, `9910-DISPLAY-IO-STATUS`
