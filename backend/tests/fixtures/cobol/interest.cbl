       IDENTIFICATION DIVISION.
       PROGRAM-ID. INTEREST.
      * Tiny fixture: monthly interest = balance * annual rate / 12,
      * ROUNDED, for each fixed-width account record.
       ENVIRONMENT DIVISION.
       INPUT-OUTPUT SECTION.
       FILE-CONTROL.
           SELECT IN-FILE  ASSIGN TO "INFILE"
               ORGANIZATION IS LINE SEQUENTIAL.
           SELECT OUT-FILE ASSIGN TO "OUTFILE"
               ORGANIZATION IS LINE SEQUENTIAL.
       DATA DIVISION.
       FILE SECTION.
       FD  IN-FILE.
       01  IN-REC.
           05  IN-ACCT-ID          PIC X(4).
           05  IN-BALANCE          PIC 9(7)V99.
           05  IN-RATE             PIC 9V9(4).
       FD  OUT-FILE.
       01  OUT-REC.
           05  OUT-ACCT-ID         PIC X(4).
           05  OUT-INTEREST        PIC 9(7)V99.
       WORKING-STORAGE SECTION.
       01  WS-EOF                  PIC X VALUE "N".
       PROCEDURE DIVISION.
       MAIN-PARA.
           OPEN INPUT IN-FILE OUTPUT OUT-FILE
           PERFORM UNTIL WS-EOF = "Y"
               READ IN-FILE
                   AT END MOVE "Y" TO WS-EOF
                   NOT AT END PERFORM CALC-PARA
               END-READ
           END-PERFORM
           CLOSE IN-FILE OUT-FILE
           STOP RUN.
       CALC-PARA.
           MOVE IN-ACCT-ID TO OUT-ACCT-ID
           COMPUTE OUT-INTEREST ROUNDED = IN-BALANCE * IN-RATE / 12
           WRITE OUT-REC.
