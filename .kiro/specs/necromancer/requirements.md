# Requirements Document

## Introduction

Necromancer resurrects dead code into Python 3 (and optionally Rust) and proves the new code
behaves like the old code using differential property-based testing. It ships as a public web
app for judges and as a Kiro Crew app (conductor + worker agents) that anyone can run locally.

## Requirements

### Requirement 1: Run legacy code safely

**User Story:** As a modernization engineer, I want the original legacy program to run unchanged,
so that it stays the source of truth for behavior.

#### Acceptance Criteria
1. WHEN a COBOL corpse is executed THEN the system SHALL compile it with GnuCOBOL and run it with
   the given input file, returning the output file bytes.
2. WHEN legacy or generated code runs THEN the system SHALL enforce a timeout, a memory limit,
   no network access and an isolated temporary working directory.
3. IF a run exceeds its timeout THEN the system SHALL kill it and report a timeout error.

### Requirement 2: Understand the data layout

**User Story:** As a modernization engineer, I want record layouts derived from copybooks,
so that inputs can be generated and outputs compared field by field.

#### Acceptance Criteria
1. WHEN a copybook is parsed THEN the system SHALL produce a schema for PIC X, 9, S9, V,
   COMP-3 and simple OCCURS fields.
2. IF a clause is unsupported THEN the system SHALL fail with an error naming the field and clause.
3. FOR ALL valid records, decoding an encoded record SHALL return the original values.

### Requirement 3: Prove equivalence

**User Story:** As a decision maker, I want evidence that the port behaves like the original,
so that I can retire the legacy system with confidence.

#### Acceptance Criteria
1. WHEN the Witness runs THEN the system SHALL execute both implementations on the same
   generated inputs and compare outputs field by field.
2. IF outputs differ THEN the system SHALL report a shrunk minimal counterexample.
3. WHEN a run finishes THEN the system SHALL report cases run, seed and per-field results,
   and the same seed SHALL reproduce the same result.

### Requirement 4: Resurrect with agents

**User Story:** As a developer, I want agents to write the spec and the port and repair it from
counterexamples, so that resurrection needs little manual work.

#### Acceptance Criteria
1. WHEN a corpse is excavated THEN the Archaeologist SHALL produce a Kiro-format spec where each
   business rule references its source paragraph or function.
2. WHEN the Witness reports a counterexample THEN the Exorcist SHALL receive it and produce a
   revised port, up to N rounds.
3. WHEN the port is equivalent THEN the job state SHALL be `risen`; after N failed rounds it
   SHALL be `restless`.
4. The same flow SHALL be runnable as a Kiro Crew conductor with worker agents.

### Requirement 5: Graveyard UI

**User Story:** As a judge, I want to watch a resurrection live in the browser, so that I
understand the result without installing anything.

#### Acceptance Criteria
1. WHEN a job runs THEN the UI SHALL stream progress events and show one tombstone per paragraph
   or function, which rises when proven equivalent.
2. The UI SHALL show old and new code side by side and the counterexample when one exists.
3. The UI SHALL respect prefers-reduced-motion, keep WCAG AA contrast and be keyboard navigable.
4. WHEN a job is risen THEN the user SHALL be able to download a proof certificate.

### Requirement 6: Safe public deployment

**User Story:** As the operator, I want the public demo to be cheap and safe.

#### Acceptance Criteria
1. WHILE in public mode the system SHALL only run curated corpses and SHALL reject uploads.
2. WHILE in public mode the system SHALL serve cached LLM output and rate limit job creation.
3. Secrets SHALL only come from environment variables or an IAM role.
