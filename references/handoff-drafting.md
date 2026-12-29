# Handoff drafting

Use when one of these signals is present:

- planning residue, such as rejected drafts or conflicting process notes,
  would interfere with drafting from the current scientific position;
- interdependent evidence or cross-section decisions need a separate planning
  and review stage;
- iterative local edits on a core section (typically Introduction or
  Discussion) have removed obvious defects yet remain anchored by an earlier
  draft's framing, cadence, or flat synthesis; or
- the author explicitly requests separate writers or isolated drafting
  or review.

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
basis directly. Likewise, when a core section has no glaring errors after
several local passes yet still reads flat because of anchoring to prior text,
stripping that section to a blank placeholder while supplying the remaining
settled sections (e.g., Results, Discussion, Conclusion, and references) lets a
fresh isolated writer—or author-requested parallel writers—rebuild the section
from the science alone instead of swapping synonyms on an old scaffold.
Isolation does not move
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
- **Writer (isolated context).** Loads the skill and applicable references
  in its own context. Drafts from the brief and its attachments only, keeping
  the planning conversation out of the draft. Treats the brief as a working
  basis under the entrypoint's rules. Follows its scientific intent and
  calibrates its claims. Marks
  unsupported spans and returns load-bearing gaps instead of filling them. If
  evidence closure marks a claim's dependency unprovided, return that gap.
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

Include this instruction in **each** manuscript assignment, including retries
and independent reviews. Name the actual target section and guide when known.
Preserve the author's permissions precisely. “Don't change files” still allows
reading the skill and its guides. “Return only the sentence” limits the reply.
If the author explicitly forbids tool use, respect that restriction and flag
any required guidance missing from the recipient's context.

> Load `$scientific-manuscript-editor` and its applicable guides in your own
> context before working on the assigned passage. If you cannot access the
> skill, a required guide or essential evidence, identify the gap and return
> the affected work to the planner.

For parallel versions, share the current source and approved surrounding text,
evidence, author decisions and scope. Spell out each assigned approach in words.
State the selected argument or order in each assignment. Never invent a
scientific difference to distinguish two writing styles. Keep small briefs
inline and include only applicable details from the following fields.

1. **Task.** What to draft, revise or review, language, target section or
   component, authorized span, assigned approach, requested depth, delivery
   form, and any venue or length constraints.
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
4. **Attachments.** Supply only the spans the writer needs.
   For display or export work, pass the relevant verified layout rows, exact
   source pages, applicable author corrections and target render checks
   from [layout learning](layout-learning.md). Include equivalent instructions
   for a figure generator or document exporter that cannot read this skill.
   For writing, pass relevant active corrections and clearly label tentative
   style examples. State which old claims must stay out even if an earlier
   version supplies the voice. The coordinating agent alone persists feedback.
   Supply surrounding approved prose as the style source and, when present,
   `VENUE-PROFILE.md` (Sections 1–2 plus the active section block),
   `draft-style-role`, matching scoped rules from `AUTHOR-VOICE.md`, and
   `.manuscript_lint.json` path; plus the display or data content and
   inspected-source excerpts. Excess attachment defeats the isolation.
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
6. **Boundaries.** What the draft may not do: no unverified facts, claims, or
   citations beyond the brief and attachments; bounded literature retrieval may
   add inspected sources to close a load-bearing gap during substantive drafting
   or review under the citation-selection rules, unless the brief says supplied
   materials only or no retrieval;
   carry active `Superseded entries` / anti-regression guards from
   `MANUSCRIPT-CONTEXT.md` so retired terms or mechanisms cannot re-enter;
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

Keep sentence, paragraph and local edits in one context by default. Honor
explicit requests for separate agents even for one sentence. Asking for two
versions alone does not request two agents.
Multi-section or full-manuscript translations still enforce continuity checks
([continuity-and-consistency.md](continuity-and-consistency.md)) before delivery
(or progressive review when requested). When no isolation mechanism exists,
state that limitation, deliver the brief for author inspection and draft from
it in the same context under ordinary rules.

## Completion check

Where read records are available, check each writer's own access to the skill
and target guide. Use prompts to confirm the instructions sent, read records to
confirm file access, and the draft to assess how guidance was applied. Mark
absent records as unverified. If a required read was missed, repeat the affected
work with the missing guidance. Check each version against the common evidence,
authorized scope and assigned approach. Keep routine checks internal and
surface material gaps to the author.

The writer's draft is traceable to the brief's claims and locked facts
with no unmarked invention, and every deviation the writer surfaced is
accounted for by the planner. The record shows the review loop: whether
the reviewer ran and where, how each finding was dispositioned—repaired,
rejected with a reason, or deferred—and that content modified after the
review passed a rerun of the proportional final check. An author
checkpoint fired only on one of its three triggers, and when it fired it
happened at the brief, before prose existed to defend.
