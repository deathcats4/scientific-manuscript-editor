# Methods

Use for Methods drafting, completeness review, diagnosis, or substantive
restructuring. For a local language edit, preserve a sound existing dependency
structure.

## Scientific function

Methods should make the study inspectable: what entered the study, how the
design created a valid comparison or observation, how measurements were
produced, how raw inputs became reported quantities, and how consequential
uncertainty or validity threats were handled.

Exact replication is not always possible. The reader must still be able to
evaluate validity, compare the work with other studies, and understand the
conditions under which the evidence was produced.

## Recover the method dependency

Use only the roles relevant to the study:

- identity and provenance of samples, sites, participants, datasets, standards,
  or other inputs;
- selection, assignment, controls, comparisons, and study design;
- preparation, intervention, or experimental conditions;
- acquisition, measurement, calibration, and resolution;
- processing and transformations from raw observations to analysable inputs;
- analysis, modelling, simulation, or derived quantities;
- validation, quality control, uncertainty, and load-bearing exclusions or
  decision rules affecting the reported dataset;
- linkage from processed outputs to reported Results.

These are diagnostic roles, not required headings.

## Recover from the supplied record before asking

A brief request does not mean the procedure must be re-elicited question by
question. Before drafting, mine the supplied record: thesis, report, and
laboratory materials; earlier method drafts; the figures, tables, and
analyses the Results rely on; and decisions already accepted in the
collaboration. Reconstruct the dependency chain as the record supports it
and draft from that basis. Ask only for a load-bearing gap—a step,
condition, or parameter whose absence changes validity, reproduction,
comparison, or interpretation—and bundle such questions into one request.
Section order and the level of procedural detail are editorial choices, not
questions to escalate.

## Organize by scientific dependency

Choose the organization that makes the procedure easiest to reconstruct. It may
follow a workflow, study design, data lifecycle, experimental system, scientific
question, model, sampling-to-inference chain, multiple evidence streams, shared
protocol with variants, or another dependency present in the work. Let scientific
dependency lead the order; use laboratory chronology when it clarifies that
dependency.

Consequential methodological information is a hard constraint; prose order is
not. Compress shared procedures, use cross-references where they preserve
recoverability, and keep rationale near a choice when it affects validity or
interpretation.

## Missing information

Never fill a gap with a plausible default. Sample size, replicate count,
instrument setting, exposure condition, software version, statistical test,
random seed, inclusion rule, threshold, calibration, ethics information, or a
design rationale must come from the supplied record.

Ask for or mark missing information when it is necessary for validity,
reproduction, comparison, or accurate interpretation. Keep decorative detail out
of the workflow so the method remains inspectable.

## Guardrails

- Organize Methods around inspectability and scientific dependency rather than
  an equipment catalogue, parameter dump, or generic checklist; match detail depth
  to the paper's genre (full rigor for novel or claim-bearing workflows, concise
  summary for routine or auxiliary tests).
- Make each consequential transformation, assumption, default, and load-bearing
  exclusion visible when it affects the reported dataset or central claim, or
  when required by the venue or discipline's reporting standard (e.g.,
  CONSORT/PRISMA). Do not volunteer routine upstream sample-pool pruning or
  workspace-internal selection history when only the final representative suite
  is reported.
- Mark retrospective analytical choices with their actual status only when they
  affect how the reader evaluates reported evidence.
- Keep substantive outcomes, supplementary-table breakdowns, and premature
  Discussion conclusions out of Methods; include a brief baseline value only
  when needed to orient the starting material or explain a downstream
  methodological branch, and omit external literature parameters that belong in
  Discussion or open unaddressed side branches.
- Keep identifiers, units, and method citations consistent with the manuscript.
- When an active `VENUE-PROFILE.md` is present, align Methods placement
  (in-body vs. post-References) and main-text vs. supplementary reporting
  granularity with the venue contract and `Methods` baseline.

## Completion check

Every central reported output should be traceable through every applicable
stage, including acquisition, transformation, and analysis where they occur,
with no invented step and no missing condition that would materially change
evaluation of the evidence.
