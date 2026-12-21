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

Compress shared procedures and use cross-references where readers can
recover the details. Keep consequential choices close to the operations
they govern.

## Decide which choices need explanation

Separate the need to **report a setting** from the need to **explain its
selection**. Preserve details needed to reproduce or evaluate the work.
Routine settings can often stand on their own. Ask what a reader would
misunderstand about the sampled population, measurement scale, comparison
or analysis if the passage gave only the value. Explain that point briefly
where the setting first matters.

When asked “why this value?”, identify which part of the choice is at
issue. The design, its dimensions and the exact setting can have different
bases. Use only the distinctions relevant to the passage.

- **What was done?** Verify the value, units, reference frame and operation
  against the study record. Distinguish a software default from the setting
  actually used. If a rule determined the value, report the rule and its
  inputs when needed to reconstruct the choice.
- **What follows from the setting?** A direct conversion or geometric
  consequence can make the measurement intelligible. Check units, sampling
  intervals and rounding. For overlapping windows, width and step tell
  readers how much data adjacent estimates share. Window count alone
  cannot establish independent replication. Attribute a purpose to the
  researchers only when the protocol, study records or author confirm it.
- **What supports this choice?** Identify the documented constraint,
  protocol, calibration or selection criterion. A source may establish the
  method, use a particular value, or evaluate that value under specified
  conditions. Cite it for the part it supports. For an adapted protocol,
  attach the citation to the borrowed procedure and identify the study's
  own settings. Literature found during revision can help assess suitability
  but cannot establish the authors' original motivation.
- **What was tested?** Tie a claim of robustness to the settings varied,
  the range tested and the outcome evaluated. An optimization claim requires
  a stated objective, the alternatives considered and evidence of the result.
  Describe the selection procedure here and report its empirical performance
  with the results. Preserve consequential data-dependent choices and
  required disclosures, including whether selection used the evaluation data.

Prefer a concise clause relating the choice to the measurement. Discuss
alternatives when the comparison affects interpretation or documents an
actual selection procedure. Omit hypothetical objections and the history
of discarded drafts. A question about whether an explanation is needed
can be answered in chat without changing the manuscript.

**Constructed examples**

- The survey record gives the geometry alone. “We divided the 100 km
  transect into 20 equal segments of 5 km each.” The geometry establishes
  the scale of aggregation. It cannot establish why the team chose 20
  segments or whether shorter segments would be unreliable.
- The protocol also records alignment with an earlier survey. “We used
  the same 5 km segments as the previous survey to compare counts at
  matched locations.” Check that the boundaries coincide. A sensitivity
  check that shifts those boundaries tests placement. It leaves the
  effect of changing segment length open.

## Missing information

Never fill a gap with a plausible default. Sample size, replicate count,
instrument setting, exposure condition, software version, statistical test,
random seed, inclusion rule, threshold, calibration, ethics information, or a
design rationale must come from the supplied record.

When the setting is known but its rationale is undocumented, keep the
verified procedure and any relevant direct consequence. If the author
asked why, identify the limit in the reply. Seek missing records or ask
only when the gap materially affects the requested judgment, validity,
reproduction or interpretation. Apply the entrypoint's literature rules
for a missing external basis. A new sensitivity analysis requires an
explicit request.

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

Trace each central output through all applicable stages of the method.
For each consequential choice, check that the reader can recover what was
done and what it means for the result. Check every stated reason against
its source. Flag unsupported claims of necessity or superiority. When
authorized to correct them, preserve the procedure, its documented basis
and material limitations.
