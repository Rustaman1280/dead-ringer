# Design Document: CBACT04C

## Files

- `TCATBALF` (input): Indexed file (50-byte records), read sequentially in key order (acct id 9(11), type code X(2), category code 9(4)). The remaining fields are the balance TRAN-CAT-BAL S9(9)V99 (signed display, 2 implied decimals) and 22 bytes of filler. This file drives the whole run.
- `XREFFILE` (input): Card cross-reference (50 bytes: card number X(16), customer id 9(9), account id 9(11), filler X(14)). It is read randomly by the alternate key account id, once per account, to get the card number.
- `DISCGRP` (input): Disclosure-group interest rates (50 bytes). Key is group id X(10), type code X(2), category code 9(4). DIS-INT-RATE is S9(4)V99 (an annual percentage). It is read randomly once per TCATBALF record.
- `ACCTFILE` (input-output): Account master (300 bytes), opened I-O with random access by account id. An account is read when its first TCATBALF record is met. It is rewritten in full (all 300 bytes) with updated ACCT-CURR-BAL and zeroed ACCT-CURR-CYC-CREDIT and ACCT-CURR-CYC-DEBIT. Accounts that were not rewritten are written back unchanged.
- `TRANSACT` (output): Sequential file of 350-byte TRAN-RECORDs, opened OUTPUT (so it is created or emptied). One interest transaction is written per TCATBALF record whose rate is non-zero. A run with no such records leaves an empty file.

## Paragraphs

- `0000-TCATBALF-OPEN`: Opens TCATBALF for input; abends if status is not '00'. (R1)
- `0100-XREFFILE-OPEN`: Opens XREFFILE for input; abends if status is not '00'. (R1)
- `0200-DISCGRP-OPEN`: Opens DISCGRP for input; abends if status is not '00'. (R1)
- `0300-ACCTFILE-OPEN`: Opens ACCTFILE I-O; abends if status is not '00'. (R1)
- `0400-TRANFILE-OPEN`: Opens TRANSACT for output; abends if status is not '00'. (R1)
- `1000-TCATBALF-GET-NEXT`: Reads the next TCATBALF record into TRAN-CAT-BAL-RECORD; status '10' sets END-OF-FILE to 'Y'; any other non-'00' status abends. (R2)
- `1050-UPDATE-ACCOUNT`: Adds WS-TOTAL-INT to ACCT-CURR-BAL, zeroes the cycle credit and debit, and REWRITEs the account record; abends on a non-'00' status. (R3, R7)
- `1100-GET-ACCT-DATA`: Random read of ACCTFILE by account id into ACCOUNT-RECORD; any status other than '00' (including not found) displays a message and abends. (R3, R4)
- `1110-GET-XREF-DATA`: Random read of XREFFILE by alternate key account id into CARD-XREF-RECORD; any status other than '00' abends. (R3, R5)
- `1200-GET-INTEREST-RATE`: Reads DISCGRP by (account group, type code, category code); on status '23' retries with group 'DEFAULT'; any status other than '00' or '23' abends. (R6)
- `1200-A-GET-DEFAULT-INT-RATE`: Reads DISCGRP again with the key as modified to group 'DEFAULT'; abends if the status is not '00'. (R6)
- `1300-COMPUTE-INTEREST`: Computes the monthly interest for one category balance, adds it to the account total, and writes the transaction. (R8, R9)
- `1300-B-WRITE-TX`: Builds the interest TRAN-RECORD and writes it to TRANSACT; abends on a non-'00' status. (R10)
- `1400-COMPUTE-FEES`: Empty stub ('To be implemented'); does nothing. (R8)
- `9000-TCATBALF-CLOSE`: Closes TCATBALF; abends if status is not '00'. (R1)
- `9100-XREFFILE-CLOSE`: Closes XREFFILE; abends if status is not '00'. (R1)
- `9200-DISCGRP-CLOSE`: Closes DISCGRP; abends if status is not '00'. (R1)
- `9300-ACCTFILE-CLOSE`: Closes ACCTFILE; abends if status is not '00'. (R1)
- `9400-TRANFILE-CLOSE`: Closes TRANSACT; abends if status is not '00'. (R1)
- `Z-GET-DB2-FORMAT-TIMESTAMP`: Formats FUNCTION CURRENT-DATE as a 26-character DB2-style timestamp YYYY-MM-DD-HH.MM.SS.hh0000. (R10)
- `9999-ABEND-PROGRAM`: Displays 'ABENDING PROGRAM', sets ABCODE to 999 and TIMING to 0, and CALLs CEE3ABD, which ends the run with a non-zero exit status. (R11)
- `9910-DISPLAY-IO-STATUS`: Displays 'FILE STATUS IS: NNNN' followed by a 4-digit status (diagnostic output only). (R11)
