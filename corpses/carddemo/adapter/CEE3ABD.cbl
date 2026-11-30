       IDENTIFICATION DIVISION.
       PROGRAM-ID. CEE3ABD.
      *****************************************************************
      * Dead Ringer adapter, not part of AWS CardDemo.
      * Stand-in for the z/OS Language Environment service CEE3ABD,
      * which CBACT04C calls to abend. It ends the run with the abend
      * code as the process return code (999 becomes exit status 231).
      *****************************************************************
       DATA DIVISION.
       LINKAGE SECTION.
       01  ABCODE                  PIC S9(9) BINARY.
       01  TIMING                  PIC S9(9) BINARY.
       PROCEDURE DIVISION USING ABCODE TIMING.
           DISPLAY "CEE3ABD: ABEND U" ABCODE UPON SYSERR
           MOVE ABCODE TO RETURN-CODE
           STOP RUN.
