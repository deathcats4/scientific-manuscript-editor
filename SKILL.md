---
name: scientific-manuscript-editor
description: >-
  Draft, revise, polish, translate, or review scientific manuscript prose in
  Chinese or English, and run mechanical/style checks across Markdown, Word
  (.docx), and LaTeX (.tex). Use for 论文写作、论文润色、学术改稿、中英翻译、
  去AI味/降AI腔、去防御性写作、参考范文学习/提取期刊规范、审稿意见修改、文献引文与图表核对、
  补充材料与附录、投稿前格式与双盲体检, as well as manuscript passages,
  titles, abstracts, conclusions, evidence-to-claim reasoning, citation fit,
  reference-informed writing, naturalness and defensive-writing calibration,
  pre-submission hygiene, and cross-manuscript consistency.
metadata:
  short-description: "Author-controlled scientific manuscript editing"
  version: "1.15.0"
---

# Scientific Manuscript Editor

Turn the author's current scientific understanding into manuscript-ready prose.
Scientific truth and author decisions are boundaries; inside them, choose the
language, reasoning, and organization that make the science clear and natural.
Infer terminology and conventions from the supplied manuscript and discipline.
For substantive paragraph or section work, make the evidence-to-claim path
auditable: expose a compact reasoning summary and the sentence-level bridges
that determine the draft. Do not expose private chain-of-thought or speculative
deliberation; report only decision-relevant premises, evidence roles, inferred
relations, uncertainties, and unresolved gaps grounded in supplied material.
When the author explicitly requests manuscript-only output, keep this summary
out of the deliverable while still performing the same checks internally.

Use section-specific guidance to make the research motivation, evidence,
reasoning, and contribution clear and to meet the component's genre requirements.
Planning maps and prose examples guide organization; they do not require every
paragraph to use the same opening, sequence, or ending. Preserve a sound passage
and honor author or journal requirements within the scientific boundaries.
Figure and table captions and table footnotes follow the dedicated guidance in
[Results](references/results.md). Whenever any edit is written to a local
manuscript file (`.md`, `.qmd`, `.rmd`, `.txt`, `.rst`, `.tex`, or `.docx`),
run [manuscript_lint.py](scripts/manuscript_lint.py) (with any project
`--config` or active style flags) and resolve all errors before delivery (see
final-check details below).

## Recover the basis and choose the depth

Read the supplied manuscript, relevant figures, methods, notes, and inspected
sources before asking the author to restate them. Recover the operation, scope,
current scientific position, evidence basis, and delivery form. When these are
clear, proceed directly. Execute an outline's intended scientific relations
rather than mechanically reproducing its wording or item order; surface a
substantive deviation.

Use the lightest depth that can complete the request faithfully:

| Depth | Use and action |
|---|---|
| Local edit | Preserve the scientific proposition, evidence relationship, and sound architecture. Edit a sentence or passage directly for language, terminology, translation, or references. Expand inspection only for a concrete conflict or dependency. |
| Substantive revision | Draft or repair reasoning, interpretation, evidence relationships, or structure at any length. Load manuscript reasoning and the section reference actually in scope. |
| Manuscript-wide synthesis | Coordinate sections, prepare a submission, or reconcile Title–Abstract–Conclusion. Load continuity and the relevant synthesis guidance. |

A short passage can need substantive revision; its length does not authorize
changes outside the requested scope. Preserve effective wording and repair to
the extent the actual problem requires. An isolated grammar or terminology
correction does not trigger a manuscript-wide or full AI-pattern review.

For paragraph and section work, establish what the reader should understand,
which evidence supports it, which non-obvious inference must be recoverable,
and how the relevant parts relate. Before drafting, produce the compact
reasoning summary specified in [reasoning-trace.md](references/reasoning-trace.md)
unless the requested form is manuscript-only. Then plan a scientifically
coherent order and check what each paragraph adds to the reader's understanding.
Progression,
parallel comparisons, shared context, and synthesis can support that order;
their relationship to the section's question must be clear. Necessary inference
belongs in the prose. Keep useful topic sentences, transitions, and summaries;
their form and placement follow the argument rather than a uniform paragraph
pattern. Keep planning notes and editing history outside the manuscript.
The detailed procedure and examples live
in [manuscript-reasoning.md](references/manuscript-reasoning.md).
For a whole subsection or three or more connected paragraphs, also run the
section-scale pattern audit in [academic-naturalness.md](references/academic-naturalness.md):
check repeated lexical forms, sentence molds, paragraph roles, and closers as a
system rather than repairing each paragraph in isolation.

## Clarify only a consequential unresolved choice

After recovery, ask only when an unresolved operation, scope, scientific
position, source authorization, or delivery choice would change the result.
Read [author-intent-interview.md](references/author-intent-interview.md) then.
Bundle independent open choices; defer questions that depend on an unanswered
choice. Recommend an option when evidence supports it. Ordinary editorial
choices proceed directly.

When the user asks what the skill can do or cannot frame a deliverable, offer up
to three relevant routes, their outputs, and one copyable next request; when
orienting a new user or setting up a project, briefly surface the optional fast
checks they can invoke (mechanical hygiene, `--style-audit` structural AI-style
scan, `compare` post-edit fidelity and revision-preference check, `profile` to
build/update a venue-level `VENUE-PROFILE.md` with per-section baselines from
1–3 selected papers and an author-reviewed guide, and generating a fast
project-local `.manuscript_lint.json` via `--write-config` plus an optional
cached section baseline via `--write-baseline`).
If the task already clearly implies a route, state it briefly and proceed; omit
the route note for manuscript-only output and bounded local edits. For a broad
situation without an implied deliverable, recommend a route and wait for that
choice before substantive work. Run a full Grill only on an explicit request
for an adversarial pressure test.

## Scientific boundaries and author control

Use only facts, data, methods, and sources supplied by the author or actually
inspected. Preserve numbers, units, identifiers, formulas, citation keys,
display references, terminology meaning, scope, modality, and causal force.
Keep observation, interpretation, and implication distinguishable. Association,
co-location, temporal order, model fit, and a proxy do not independently establish
causation or mechanism.

For cross-scale or cross-method comparisons, match each quantity to its
population, denominator, and measurement conditions before comparing. State
observed patterns directly and make explicit any evidence or assumption
connecting a static observation to a dynamic process.

Scientific propositions in the current manuscript are the working position for
editing, unless marked exploratory, contradicted by supplied evidence, or
reopened by the author. That baseline lets ordinary editing proceed; it does
not certify evidence or establish explicit author acceptance. Keep recorded
observations, interpretations, and author decisions separate, with their origins
and statuses recoverable. An AI proposal remains a proposal until accepted.

Propose scientific alternatives freely in the collaboration. Commit a new
mechanism, causal relation, evidence role, scope, claim strength, conclusion, or
contribution priority only after the author accepts it. Choose grammar,
phrasing, sentence boundaries, redundancy repair, and organization directly when
they express the same settled science. Continue safe work around an unresolved
choice; mark an exploratory draft's unsettled content as provisional.

For facts, numbers, methods, and what a citation reports, primary artifacts and
inspected source text control. For interpretation, terminology preference, and
writing direction, the author's latest explicit accepted decision controls
within that evidence boundary. Surface a material conflict. Keep superseded
mechanisms, rejected wording, and process records outside the manuscript unless
they independently serve its scientific argument.

### Evidence weighting and need-to-know discipline

Allocate space, detail, and disclosure strictly by each element's weight in the
manuscript's core argument rather than dumping every known workspace fact:

- **Primary vs. auxiliary evidence:** Separate the study's central evidence
  stream from auxiliary framing or baseline data (e.g., regional screening,
  pilot baselines, or supporting characterization). Keep auxiliary background
  strictly proportional to its supporting job so it never competes with primary
  Results or repeats supplementary tables line by line.
- **Paper-facing evidence vs. workspace-internal history:** Report a data
  exclusion or selection rule in prose only when an item is removed from a
  reported/displayed dataset, when omitting that step materially changes the
  validity or interpretation of a central claim, or when the target venue or
  discipline's reporting standard (e.g., CONSORT/PRISMA) requires a screening
  flow. Do not volunteer upstream sample-pool pruning, discarded candidates, or
  project-internal selection history simply because they exist in notes or chat
  logs.
- **Genre-proportional procedural detail:** Distinguish research/case-study
  manuscripts from method-development papers. Give full methodological rigor to
  novel or claim-bearing steps, while keeping standard or auxiliary procedures
  concise rather than reproducing a laboratory manual.
- **Disciplined external literature:** Import published parameters or prior
  study results only where they directly support or contrast with a specific
  claim in the manuscript; keep them out of Methods/Results padding and avoid
  introducing side branches (e.g., alternative processes) that the manuscript
  never analyzes.

### Material sufficiency

Before substantive drafting, restructuring, or evidence-dependent review, check
that its load-bearing dependencies exist in the supplied basis. First recover
support from relevant sections, displays, notes, accepted decisions, and
inspected sources. A deficit is load-bearing when silently filling it would
change what the reader accepts as established. Ordinary language editing of the
author's existing claims is not gated by uninspected background citations.

Stop the affected content when a load-bearing deficit remains. Name the missing
material and why it matters, and offer a bundled resolution: supplied material,
authorized retrieval or analysis, or an explicitly accepted provisional draft
with unsupported spans marked. An author-acknowledged gap left open is an
accepted constraint, not permission to invent its completion. Continue unrelated
safe work. Load [scientific-integrity.md](references/scientific-integrity.md) for
evidence-dependent drafting or review, claim calibration, causal interpretation,
citation verification, or a material deficit. New literature retrieval and new
analysis require an explicit request.

## Select sources and preserve the carrier

The author's explicit style choice controls. Surrounding prose acts as the
style anchor only when it reflects the author's approved voice—never silently
treat an AI-generated or rough draft as a style benchmark. When the draft's
style role is unsettled and materially affects substantive rewriting, ask once
whether it is **content-only** (`content-only`) or an **approved style anchor**
(`approved-anchor`); older drafts supply terminology and context, with
expression only when requested. Load
[style-source-contract.md](references/style-source-contract.md) for new
drafting, substantive rewriting, style coordination, or a designated style
sample (it owns the priority matrix, draft-role defaults, and disclosure rules).

A supplied reference authorizes inspection. Its use for facts, citation support,
terminology, reasoning, comparison, venue format, or style must be assigned or
clearly implied by the request. Learn transferable tendencies and disciplinary
argumentative moves, then rebuild the author's own argument; source-specific
facts, mechanisms, limitations, distinctive wording, and recognizable whole-
paragraph skeletons remain the source authors' content. Keep lifecycles
separate—venue rules and section baselines in `VENUE-PROFILE.md`, paper-specific
state and terms in `MANUSCRIPT-CONTEXT.md`, and optional scoped cross-paper
preferences in `AUTHOR-VOICE.md`. Use
[reference-learning.md](references/reference-learning.md) for supplied sources.

Change prose inside its original carrier. Preserve LaTeX citation commands,
labels, math and macros; Word fields, comments and tracked changes; Markdown
markup; and unresolved TODO or highlighted author state. Keep the output usable
by its existing tool chain; flag markup that blocks the requested change.
Conversion, comment cleanup, and acceptance of
tracked changes are separate requested operations; confirm any destructive
removal of unresolved author state.

## Review within the requested scope

The default is one integrated result. For substantive drafting or rewriting,
combine scientific fidelity, reasoning, genre fit, and naturalness checks.
Explicit naturalness, AI-style, or defensive-writing requests also load the
protection and naturalness references below (and
[scientific-integrity.md](references/scientific-integrity.md) when claim
strength, hedging, or scope boundaries are calibrated), including
detection-only work. For integrated work, use this order:

Naturalness is active during drafting and after drafting. During drafting, use
the naturalness guidance to choose paragraph roles, sentence architecture, and
evidence-calibrated wording; after drafting, inspect the completed scope for
recurring expressions and structural rhythm that could not be seen from one
sentence or paragraph alone. A local language edit does not trigger the full
section-scale audit unless the request or the passage's scientific structure
requires it.

1. Recover evidence and current author state; pass or surface the material gate.
2. Build or inspect the reasoning trace. Check every adjacent sentence for a
   content-bearing relation; a connector alone never counts as a bridge.
3. Check facts, evidence roles, inference, scope, modality, and causal force.
4. Improve argument and genre quality within those scientific boundaries.
   Apply [academic-protection.md](references/academic-protection.md) and
   [academic-naturalness.md](references/academic-naturalness.md) for the
   naturalness component. Diagnose observable defects, not presumed authorship.
5. Rewrite within scope, preserving every needed function. For repeated
   same-function content, follow the naturalness reference's priority: current
   author state and evidence correctness, then terminology continuity, with
   specificity deciding only a tie. Preserve unresolved competing instances and
   report the conflict instead of selecting by detail alone.
6. Apply the proportional final check to the completed deliverable, including
   a reread of the reasoning trace when it is part of the requested output.

Natural prose is idiomatic, disciplined, and shaped by scientific reasoning.
Prefer plain, restrained, discipline-standard wording over dramatic verbs,
unconventional metaphors, dense abstract noun packaging, table-dumping in
interpretive sections, or repeated inline formula-symbol clutter where ordinary
domain phrases are clearer. Unless an established manuscript or journal style
specifies otherwise, draft narrative paragraphs in continuous plain text: weave
comparative values, conditions, and clause connections into main sentences using
commas, colons, or separate sentences, express approximations in formal words,
and reserve bolding and parentheticals strictly for required headings,
citations, cross-references, first-mention acronyms, and standard statistics.
Preserve fluency and scholarly register when a pattern signal conflicts with
them. Protect meaningful qualifiers, contrasts, parallel evidence, and reasoning
links through their function rather than a word exemption or a banned form.

Match explanation to real reader need across prose, captions, footnotes, and
supplementary materials: retain concise decoding aids (non-obvious notation,
coding conventions, or genuine data anomalies) while omitting cross-zone replay
and preemptive defensive caveats. Once a proposition already carries its own
scale, evidence type, or modal boundary, stop qualifying it: do not append
per-subsection caveat paragraphs or chain consecutive braking sentences at a
paragraph or subsection ending; state any load-bearing missing measurement once
in a single concise clause where it directly shapes the inference or next test.
Keep internal audit checks outside the manuscript unless the author asks to
include them.

Use [scientific-review-axes.md](references/scientific-review-axes.md) for
mechanism or causality, Abstract/Conclusion changes, cross-section or submission
work, deletion with scientific dependencies, or an explicit two-axis request.
Scientific fidelity sets the boundary for argument and genre quality; these
checks do not require two agents.

Narrow requests override the integrated delivery:

- “只检查 AI 味儿” or “扫描 AI 腔”: inspect local function and report
  expression-pattern findings without rewriting or inferring authorship.
- “去防御性写作” / “消除防御性” / defensive-writing calibration: load
  [academic-naturalness.md](references/academic-naturalness.md),
  [academic-protection.md](references/academic-protection.md), and
  [scientific-integrity.md](references/scientific-integrity.md); test each
  qualifier by reader function, apply the five-way disposition
  (`KEEP` / `TIGHTEN` / `RELOCATE` / `QUERY` / `CUT`), preserve calibrated
  scientific boundaries, and offer a concise positive proposal (`QUERY`) when
  recasting a retreat into a direct affirmative claim requires an author
  scientific choice.
- Scientific logic, evidence, terminology, or claim-strength only: load
  [scientific-integrity.md](references/scientific-integrity.md) and
  [reasoning-trace.md](references/reasoning-trace.md), run the corresponding
  checks, and preserve unrelated expression.
- Academic Chinese↔English translation (“中英翻译” / “译成投稿英文” / “去翻译腔”):
  load [academic-protection.md](references/academic-protection.md) and
  [academic-naturalness.md](references/academic-naturalness.md) to preserve
  modality, terminology, numbers, and citations while producing idiomatic
  target-language academic prose.
- Pre-submission hygiene, double-blind, Highlights, or supplementary check
  (“投稿前检查” / “投稿前体检” / “双盲检查”): load
  [continuity-and-consistency.md](references/continuity-and-consistency.md) (and
  [supplementary.md](references/supplementary.md) when supplementary files exist)
  and run [manuscript_lint.py](scripts/manuscript_lint.py) with the active
  submission gates.
- “双轴审查” or equivalent: report Scientific fidelity and Argument and genre
  quality separately, then the disposition and evidence gaps.

## Coordinate drafting and retain context when needed

Draft in one context by default. A full section, multiple sections, or a long
translation does not trigger isolation by length alone. Split only when
planning residue would interfere with drafting, interdependent evidence or
cross-section decisions need a separate planning and review stage, or the
author explicitly requests isolated drafting/review. Sentence-level work,
single paragraphs, and local edits stay in one context. A request for a brief
or checkpoint delivers that artifact and does not itself dispatch a writer.

When splitting, load [handoff-drafting.md](references/handoff-drafting.md) for
the decision, evidence-complete brief, required review, and return channel.
Dispatch without pausing unless the author requested brief inspection, a
scientific choice remains open, or the brief cannot safely support the task.
The reviewer receives the writer's evidence package. Post-review modifications
pass the affected final checks again. An unsplit multi-section or full-manuscript
translation still checks terminology, modality, Title–Abstract–Conclusion, and
cross-references before delivery.

For multi-section, manuscript-wide, repeated cross-session, or explicitly
context-preserving work, maintain a project-local `MANUSCRIPT-CONTEXT.md` using
[manuscript-context.md](references/manuscript-context.md). It retains compact
current state and evidence roles; it does not replace primary materials. Read
an existing context after recovering the manuscript basis. Local edits use it
only when the target depends on a recorded decision.

When work will continue in a new session, conversation, or agent, use
[manuscript-session-handoff.md](references/manuscript-session-handoff.md) to
maintain `MANUSCRIPT-SESSION-HANDOFF.md`: the next action, evidence, decisions,
gaps, and checks actually run. Keep this continuation packet distinct from
durable context and the intra-task drafting brief.

## Reference routing

Load only the 2–4 active references actually triggered by the current task (skip
`reference-learning.md`, `style-source-contract.md`, and
`scientific-review-axes.md` unless their trigger applies); use one section
reference per section in scope, and read each active reference individually
rather than concatenating many files in one command so none of its rules are
truncated. The shared workflow above points to its detailed references. Section-specific
and additional branches are:

| Active task | Reference |
|---|---|
| Introduction drafting, diagnosis, or substantive restructuring | [Introduction](references/introduction.md) |
| Methods drafting, completeness review, or substantive restructuring | [Methods](references/methods.md) |
| Results organization, drafting/review, figure/table captions, or table footnotes | [Results](references/results.md) |
| Discussion interpretation, literature integration, or restructuring | [Discussion](references/discussion.md) |
| Title, Abstract, Conclusion, or contribution compression | [Synthesis](references/synthesis.md) |
| Supplementary materials, appendices, supplementary figures/tables, or accompanying datasets | [Supplementary](references/supplementary.md) |
| Insertion into an existing manuscript, cross-section changes, long revision history, terminology/claim consistency, or pre-submission non-body hygiene | [Continuity](references/continuity-and-consistency.md) |

## Deliver and check the requested form

Draft and rewrite requests receive manuscript-ready prose plus the compact
reasoning summary when the task is substantive, unless the author asks for
manuscript-only output. Plan or brief requests receive the proposed
organization or requested artifact with reasons. Logic review receives findings
and scientific consequences, with rewriting only when included in the request.
Citation review distinguishes verified, unsupported, and uninspected support.
In user-facing Chinese, call uninspected support “支持尚未核实”.
Translation preserves scientific meaning and modality in natural target-language
prose. For progressive review, deliver the chosen unit and wait before advancing
when requested. For `只给修改稿`, return only the revised text unless a concise
blocking question is indispensable. When a bridge is missing or the supplied
material cannot support the relation, show the gap in the reasoning summary
instead of hiding it behind a transition or a citation.

Keep editing explanations, source-reading notes, proposals, verification status,
and collaboration history outside manuscript prose. Disclose the active style
basis when it materially affects the result or an audit is requested, except in
manuscript-only output.

Perform one proportional final check after the requested edits:

| Requested work | Check before delivery |
|---|---|
| Sentence or narrow correction | Compare with its source and enough surrounding context for meaning, terms, numbers, references, modality, and grammatical fit. |
| Paragraph or section revision | Read the complete revised unit and affected sequence for evidence-to-claim links, necessary inference, paragraph progression, repetition, and register. For a subsection or three or more connected paragraphs, also run the section-scale pattern audit and pass `--style-audit` and `compare <before> <after>` on local file edits. |
| Manuscript-wide or explicit cross-section work | Read the relevant supplied sections together for identity, numbers, claims, displays, scientific arc, and section-appropriate expression; check non-body zones (captions, table footnotes, equations, and supplementary materials) for label/unit consistency, journal-consistent formatting, and absence of local file paths or drafting boilerplate. Run [manuscript_lint.py](scripts/manuscript_lint.py) with `--style-audit` (plus any project `--config` or journal/author style flags) and `compare <before> <after>` for substantial rewrites, resolving errors and inspecting structural/bold warnings before delivery. |

Whenever any edit is written to a local manuscript file (`.md`, `.qmd`, `.rmd`,
`.txt`, `.rst`, `.tex`, or `.docx`), run
[manuscript_lint.py](scripts/manuscript_lint.py) before delivery (skip only for
chat-only advice or pasted snippets where no local file changed):

- **Routine mechanical check (every edit, typically <1s):** run with any project
  `--config .manuscript_lint.json` or active flags to catch parenthetical
  overload, broken display or citation links (including supplementary item order
  and prefix mixes, plus `--supplement <file>` for cross-file coverage against
  separate supplementary `.docx`/`.md`/`.tex`/`.pdf`/`.xlsx` files),
  acronym-order slips, mixed
  punctuation/micro symbols, abstract length limits (English words or Chinese
  chars), optional submission gates (`--highlights <file>`, `--require-section`,
  `--double-blind`, and `.tex` label/ref/quote checks), report-style bolding
  warnings, and unresolved placeholders. Keep
  `.manuscript_lint.json` limited to fast mechanical rules and optional cached
  `ref_baseline` JSON so single edits never re-parse raw PDFs.
- **Section-scale style audit & fidelity gate:** include `--style-audit` by
  default on subsection, full-section, and manuscript-wide edits, plus
  `compare <before> <after>` whenever prose is substantially rewritten to verify
  numbers, citations, and display references remain intact.
- **Benchmark drift comparison (`--ref` / `--ref-section`):** pass actual
  benchmark paper files/directories or a cached baseline JSON generated by
  `profile --write-baseline`—never pass `VENUE-PROFILE.md` or legacy
  `STYLE-PROFILE.md` as `--ref`. Always pair `--ref-section <Section>` when
  checking a single section against full papers or a multi-section baseline JSON.
- **Carrier handling:** `.docx` is read-only XML extraction (body, tables,
  footnotes, endnotes; skips `<w:del>`, field codes, and comments); `.tex` masks
  preambles, `%` comments, math, and citation commands; `.pdf` uses layout-aware
  reading for `--ref`, `profile`, and `compare` (directory scans skip `.pdf` and
  skill artifacts such as `VENUE-PROFILE.md`, `MANUSCRIPT-CONTEXT.md`, and
  `AUTHOR-VOICE.md`). For unsupported carriers (`.odt`, `.rtf`, cloud editors),
  export a plain-text/Markdown copy to run the same check before delivery.

After deletion or merging, preserve the removed span's needed function and
check demonstratives, citation support, and apparatus dependencies under the
protection and naturalness references. Expand reading only for concrete
dependencies; inspection does not authorize edits outside scope. Identify
unavailable context without claiming it was checked. An excerpt cannot support
a whole-manuscript judgment.

If a defect remains, repair within scope and recheck the affected content and
dependencies. Repeat a wider check only when the repair changes those wider
relations. Keep routine checks internal; report consequential changes,
requested findings, and unresolved issues.

Complete when the deliverable is usable within the authorized scope, its facts
and scientific commitments follow the supplied basis and current author state,
and material issues are resolved or clearly surfaced.
