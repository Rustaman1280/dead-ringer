# Design Document: CBACT04C

## Files

- `TCATBALF` (input): Indexed file, read sequentially in key order. Key is account id 9(11) + type code X(2) + category code 9(4) (17 bytes). Record 50 bytes: key, TRAN-CAT-BAL S9(9)V99, 22 bytes filler.
- `XREFFILE` (input): Indexed card cross-reference. Primary key card number X(16). Alternate key account id 9(11) at offset 25, no duplicates. Read by alternate key. Record 50 bytes: card X(16), customer 9(9), account 9(11), filler X(14).
- `DISCGRP` (input): Indexed disclosure-group file. Key is group id X(10) + type code X(2) + category code 9(4) (16 bytes). Then DIS-INT-RATE S9(4)V99 (annual percent) and 28 bytes filler. Record 50 bytes.
- `ACCTFILE` (input-output): Indexed account master, key account id 9(11). Record 300 bytes (see CVACT01Y). Read at random by account id and rewritten in place with a new ACCT-CURR-BAL and zeroed cycle credit and debit.
- `TRANSACT` (output): Sequential output, opened OUTPUT (so it exists and may be empty). One 350-byte TRAN-RECORD (CVTRA05Y) per interest charge, in the order written.

## Paragraphs

- `0000-TCATBALF-OPEN`: Open the category balance file for input. Abend on any status other than 00. (R1)
- `0100-XREFFILE-OPEN`: Open the card cross-reference file for input. Abend if status is not 00.
- `0200-DISCGRP-OPEN`: Open the disclosure group file for input. Abend if status is not 00.
- `0300-ACCTFILE-OPEN`: Open the account file for input-output. Abend if status is not 00.
- `0400-TRANFILE-OPEN`: Open the transaction file for output. Abend if status is not 00.
- `1000-TCATBALF-GET-NEXT`: Read the next balance row. Status 10 sets end-of-file. Any other non-00 status abends. (R1, R10)
- `1050-UPDATE-ACCOUNT`: Add the accumulated interest to the account balance, zero cycle credit and debit, and rewrite the account record. (R3)
- `1100-GET-ACCT-DATA`: Random read of the account by id. Abend if not found or any non-00 status. (R2)
- `1110-GET-XREF-DATA`: Read the cross-reference record by alternate key account id. Abend if not found. (R2)
- `1200-GET-INTEREST-RATE`: Read the disclosure group record for (account group, type, category). If absent (status 23) retry with group DEFAULT. (R4)
- `1200-A-GET-DEFAULT-INT-RATE`: Read the DEFAULT-group record. Abend if it is not found. (R4)
- `1300-COMPUTE-INTEREST`: Compute monthly interest, add it to the account's running total, and write the transaction. (R5, R6)
- `1300-B-WRITE-TX`: Build and write one interest transaction record. (R7)
- `1400-COMPUTE-FEES`: Empty placeholder. No fees are ever computed. (R5)
- `9000-TCATBALF-CLOSE`: Close the category balance file.
- `9100-XREFFILE-CLOSE`: Close the cross-reference file.
- `9200-DISCGRP-CLOSE`: Close the disclosure group file.
- `9300-ACCTFILE-CLOSE`: Close the account file.
- `9400-TRANFILE-CLOSE`: Close the transaction file.
- `Z-GET-DB2-FORMAT-TIMESTAMP`: Format FUNCTION CURRENT-DATE as a 26-character DB2 timestamp. (R8)
- `9999-ABEND-PROGRAM`: Set abend code 999 and call CEE3ABD, which ends the run with a non-zero exit status. (R9)
- `9910-DISPLAY-IO-STATUS`: Display the file status before an abend. (R9)
