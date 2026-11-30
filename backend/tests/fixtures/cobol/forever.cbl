       IDENTIFICATION DIVISION.
       PROGRAM-ID. FOREVER.
      * Fixture: never terminates. The Crypt must kill it.
       DATA DIVISION.
       WORKING-STORAGE SECTION.
       01  WS-N                    PIC 9(9) VALUE 0.
       PROCEDURE DIVISION.
       LOOP-PARA.
           PERFORM UNTIL 1 = 2
               ADD 1 TO WS-N
           END-PERFORM
           STOP RUN.
