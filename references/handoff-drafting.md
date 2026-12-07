# Handoff drafting

Use when one of three signals is present:

- planning residue, such as rejected drafts or conflicting process notes,
  would interfere with drafting from the current scientific position;
- interdependent evidence or cross-section decisions need a separate planning
  and review stage; or
- the author explicitly requests isolated drafting or review.

A full new section, multiple sections, submission-stage work, or a long
translation does not trigger splitting by length or label alone. A clean
context with complete supplied materials can complete that work in one context.
A request for a brief or plan checkpoint delivers that artifact; it does not
itself dispatch a writer. For work that stays in one context, the
entrypoint's ordinary depth rules apply unchanged. This is an intra-task
planner–writer–reviewer split; use
[manuscript-session-handoff.md](manuscript-session-handoff.md) when the work
must continue in a later session or fresh conversation.

## Why split

A long planning context can carry residue—rejected drafts, back-and-forth,
retrieval output, process checks—that competes with the current argument.
An isolated drafting context excludes that residue and supplies the current
basis directly. Isolation does not move
the scientific work: recovery, calibration, and author choices happen in
the planning context. A weak brief in a clean context produces fluent
mediocrity.

## Roles

- **Planner (main context).** Runs the recovery and author-control rules,
  resolves or surfaces the scientific choices, compiles the brief, decides
  what material attaches, and handles returns. Dispatches once the brief is
  safe to execute and lets the delivered record show the author the brief
  that produced the prose; pauses at the brief only when the author asked to
  inspect the plan, when an unresolved scientific choice would otherwise be
  decided silently by the writer, or when the planner judges the brief not
  safely executable—a load-bearing gap the writer would have to fill. This
  checkpoint is plan inspection, not a material-request round.
- **Writer (isolated context).** Loads this skill and drafts from the
  brief and its attachments only, with no access to the planning
  conversation. Treats the brief as a working basis on the entrypoint's
  terms: execute the scientific relations it intends rather than its
  wording or item order, calibrate its claims, and surface a deviation
  instead of silently obeying or silently dropping it. Marks unsupported
  spans and returns load-bearing gaps instead of filling them; a claim
  whose dependency the evidence closure marks unprovided is returned as a
  gap, not drafted around.
- **Reviewer (required, never silently skipped).** Receives the original
  task, the brief, the draft, and the same evidence package the writer
  drafted from—attachments or their explicit summary—never only the
  brief's paraphrase, and runs the integrated checks with that evidence at
  hand. A claim whose evidence the reviewer cannot inspect is returned as
  a blocking item; missing evidence is never reported as the absence of
  findings. The review runs in a third isolated context when the planning
  context carries residue or must stay unchanged for later work; when the
  split was triggered by evidence coordination or an author request and the
  planning context is clean, the planner may run the same integrated check on the
  returned draft. Findings return through the planner, who decides what
  is a real defect and revises or redispatches—and anything modified after
  the review, by the planner, a redispatched writer, or another agent,
  passes a rerun of the proportional final check before delivery.

## The handoff brief

Compile the brief in this order, compact enough that the writer needs
nothing else:

1. **Task.** What to draft or revise, language, section, requested depth,
   delivery form, and any venue or length constraints.
2. **Argument plan, written as claims.** A compact proposed paragraph or
   subsection map, with the main supported claims, each unit's contribution to
   the section's question, and the context or evidence it needs. Record the
   comparisons, dependencies, or synthesis that justify the proposed order;
   include the unresolved issue and study response when they are part of the
   actual argument. The writer may revise paragraph allocation and order within
   the settled scientific boundaries unless the author fixes them. The map is
   a working argument, not a set of required opening or closing sentences.
   Keep observations distinct from interpretations; carry each consequential
   position's origin and working, accepted, or provisional status under
   [manuscript-context.md](manuscript-context.md).
   Describe the science and its evidence relationships rather than prescribing
   one sentence or rhetorical move for each plan item.
3. **Locked facts.** Verbatim numbers, units, sample and site identifiers,
   citations with their support status, terminology, and figure or table
   references that the draft must reproduce exactly.
4. **Attachments.** The supplied spans the writer needs and nothing more:
   surrounding approved prose as the style source (or the active `VENUE-PROFILE.md`
   section block, `draft-style-role`, matching scoped rules from `AUTHOR-VOICE.md`,
   and `.manuscript_lint.json` path when present), the display or data
   content, inspected-source excerpts. Excess attachment defeats the
   isolation.
5. **Evidence closure.** For each load-bearing claim in the argument plan:
   the facts, displays, method conditions, limits, and citations it
   depends on; which attachments are must-read originals for those claims
   and which are background orientation only; and which dependencies are
   not provided. An unprovided dependency is a stop condition—the writer
   marks the claim and returns a gap instead of filling it. A result
   summary is not closure: when an interpretation leans on a boundary
   condition, a negative result, or a comparison that the summary does
   not carry, the brief either attaches that material or names its
   absence as a missing dependency. The reviewer checks against this same
   package, never against the brief's restatement of it.
6. **Boundaries.** What the draft may not do: no facts, claims, or
   citations beyond the brief and attachments; no retrieval unless the
   brief authorizes it, and then under the citation-selection rules;
   unsettled choices marked provisional; calibration in force wherever
   the brief's claims outrun their evidence.
7. **Return channel.** How the writer reports brief defects: missing
   load-bearing material, unreadable attachments, contradictory locked
   facts. The planner fixes the brief or asks the author; the writer never
   resolves a return by inventing.

A Discussion case closure exists to catch: the argument plan asks for a
paragraph interpreting an observed enrichment, and the attached result
summary states the values and the trend, which looks sufficient. The
interpretation, however, rests on a boundary condition the summary does
not carry—a measured horizon that anchors the comparison, a negative
result from the control setting that rules out the simpler explanation,
or a method limit that bounds the inference. Evidence closure forces the
choice into the open: attach the condition, or mark the interpretation
as missing its dependency, so the writer returns a gap rather than a
fluent explanation built on an unstated condition.

## When not to split

The default is one context with the recovered scientific basis; splitting
earns its cost only under one of the three signals. Sentence-level work, single
paragraphs, and local edits never split. Translation scales by scope: a sentence, a
paragraph, or a local passage stays in one context; a multi-section or
full-manuscript translation may be drafted without splitting—the three
signals decide whether it does—but its delivery requires the continuity
check: unified terminology and modality, Title–Abstract–Conclusion
agreement, and cross-references that still resolve, rather than the
local-edit rule; when the author asks to confirm passage by passage, run
progressive review instead. When no isolation
mechanism exists, the brief is still the artifact to show the author—it
doubles as the instruction the author can inspect, correct, or forward to
any agent—and the draft then follows it in the same context under the
ordinary rules.

## Completion check

The writer's draft is traceable to the brief's claims and locked facts
with no unmarked invention, and every deviation the writer surfaced is
accounted for by the planner. The record shows the review loop: whether
the reviewer ran and where, how each finding was dispositioned—repaired,
rejected with a reason, or deferred—and that content modified after the
review passed a rerun of the proportional final check. An author
checkpoint fired only on one of its three triggers, and when it fired it
happened at the brief, before prose existed to defend.
