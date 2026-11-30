       IDENTIFICATION DIVISION.
       PROGRAM-ID. RUNJCL.
      *****************************************************************
      * Dead Ringer adapter, not part of AWS CardDemo.
      * Stands in for the JCL step INTCALC:
      *     //STEP15 EXEC PGM=CBACT04C,PARM='2022071800'
      * On z/OS the PARM string reaches the program through the
      * LINKAGE SECTION. Here it comes from the PARM_DATE environment
      * variable, and this driver CALLs the unchanged CBACT04C.
      *****************************************************************
       DATA DIVISION.
       WORKING-STORAGE SECTION.
       01  EXTERNAL-PARMS.
           05  PARM-LENGTH         PIC S9(04) COMP.
           05  PARM-DATE           PIC X(10).
       PROCEDURE DIVISION.
           ACCEPT PARM-DATE FROM ENVIRONMENT "PARM_DATE"
           MOVE 10 TO PARM-LENGTH
           CALL "CBACT04C" USING EXTERNAL-PARMS
           STOP RUN.
