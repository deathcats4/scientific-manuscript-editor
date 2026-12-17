---
name: scientific-manuscript-editor
description: >-
  Draft, revise, polish, translate, or review scientific manuscript prose in
  Chinese or English, and run mechanical/style checks across Markdown, Word
  (.docx), and LaTeX (.tex). Use for new, resumed, and delegated manuscript
  tasks, including brief requests to turn a discussion into prose, continue a
  section, or apply an earlier choice (“按第二种写”, “把这段改顺”) when the
  manuscript target is clear from context. Covers 论文写作、论文润色、学术改稿、中英翻译、
  去AI味/降AI腔、去防御性写作、参考范文学习/提取期刊规范、审稿意见修改、文献引文与图表核对、
  补充材料与附录、投稿前格式与双盲体检, as well as manuscript passages,
  titles, abstracts, Introduction, Methods, Results, Discussion, conclusions,
  evidence-to-claim reasoning, citation fit,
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
auditable with a compact reasoning summary unless the author requests
manuscript-only output (`只给修改稿`). Never expose private chain-of-thought;
report only decision-relevant premises, evidence roles, inferred relations,
uncertainties, and gaps grounded in supplied material. Preserve a sound
passage, execute an outline's intended scientific relations rather than
mechanically mirroring its item order, and honor author or journal requirements
within scientific boundaries.

## 1. Recover basis and route dynamically

**Resolve the current task on each turn.** Use the requested output, target
passage, relevant earlier decisions, and any supplied project state or handoff.
When planning turns into writing, recover the selected approach and section
even from a short follow-up. Respect planning-only and read-only requests.
Follow changes of target or scope. Keep unrelated work outside this workflow.

Read the supplied manuscript, relevant figures, methods, notes, and inspected
sources before asking the author to restate them. Read each active reference
individually and in full. Use successive reads if needed to avoid truncation.
Apply all matching Tier 1 triggers and immediately add Tier 2 references when
new signals appear. Reuse complete, current guidance still available in this
context. After compaction or handoff, reload missing guidance before writing.
Reading and reporting may follow dependencies outside the requested span.
Keep edits within the authorized scope.

**Mandatory reading for every prose task:** Before writing, revising, polishing,
or translating any manuscript text or reviewer reply, read both
[academic-naturalness.md](references/academic-naturalness.md) and
[academic-protection.md](references/academic-protection.md). This also applies
to style-only reviews, single-sentence edits, pasted text, and manuscript-only
delivery. Task size, output format, and tooling never waive these reads.

### Tier 1 · Add references by current task and content

| Trigger | Add to the applicable reading |
|---|---|
| **Named or identifiable section or manuscript component** | Load the target's playbook before drafting, polishing, translating, or reviewing. Resolve the target from the request, surrounding text and headings, earlier turns, or handoff. If Results supply evidence for a Discussion paragraph, use Discussion. Switch playbooks when the target changes. For genuinely unlabelled passages apply the common and relevant task rules. Clarify only if an unresolved choice would change the result. |
| **Drafting, restructuring, or work on argument, causality, logic, evidence, scientific terminology, or claim strength** | Load [manuscript-reasoning.md](references/manuscript-reasoning.md), [scientific-integrity.md](references/scientific-integrity.md), and [reasoning-trace.md](references/reasoning-trace.md). Check the reasoning internally even when the user only wants revised prose. |
| **Cross-section consistency, multi-section revision/translation, or whole-manuscript work** | Load [continuity-and-consistency.md](references/continuity-and-consistency.md) and [scientific-review-axes.md](references/scientific-review-axes.md). Reconcile evidence, terms, numbers, negation, and modality across sections. When drafting or editing across sections, work sequentially in one context by default; load each playbook individually before working on its section and finish with a cross-section check. |
| **Reviewer-requested revision or point-by-point reply** (`审稿意见修改`, `Response to Reviewers`, rebuttal) | Load [scientific-integrity.md](references/scientific-integrity.md), [reasoning-trace.md](references/reasoning-trace.md), [continuity-and-consistency.md](references/continuity-and-consistency.md), and the playbooks for the sections each comment affects. Apply the argument route above when the requested changes affect reasoning. For each comment, match the reply to the actual or proposed edit and its location. Distinguish completed work from proposals and explain unsupported requests within the evidence boundary. Never invent data, imply analyses were performed, or strengthen conclusions to appease a reviewer. |
| **Read-only AI-style/repetition scan or defensive-writing cleanup** | For scan-only requests, report passage functions and defects without rewriting or inferring authorship. For defensive-writing cleanup, add [scientific-integrity.md](references/scientific-integrity.md); state actual conditions, methods, and scope once at their proper location in plain, direct terms, keep only limitations that materially change interpretation, and cut prebuttals, repeated caveats, and unsolicited self-undermining. |
| **Style samples, reference learning, or venue profiling** | Load [reference-learning.md](references/reference-learning.md) and [style-source-contract.md](references/style-source-contract.md); distinguish observed prose tendencies from venue requirements. |
| **Pre-submission, double-blind, Highlights, or supplementary checks** | Load [continuity-and-consistency.md](references/continuity-and-consistency.md) and [scientific-review-axes.md](references/scientific-review-axes.md); add [supplementary.md](references/supplementary.md) when SI/appendices are in scope. For anonymization, verify identifying text, headers/footers, comments/revisions, and metadata in supplied main and supplementary files. Report the exact coverage. |
| **Two-axis review** (`双轴审查`) | Load [scientific-review-axes.md](references/scientific-review-axes.md) and apply the logic and evidence route above. Report *Scientific fidelity* and *Argument and genre quality* separately, then dispositions and gaps. |
| **Assigning manuscript drafting or review to another agent** | Before dispatch, read [handoff-drafting.md](references/handoff-drafting.md). Explicitly tell each writer or reviewer to load `$scientific-manuscript-editor` and the applicable playbook in its own context. Pass the actual assignment and sources, including for a single paragraph. |
| **Multi-section or repeated project work, existing relevant project state, or a request to preserve context** | Load [manuscript-context.md](references/manuscript-context.md). For resuming from or preparing a next-session handoff, also load [manuscript-session-handoff.md](references/manuscript-session-handoff.md). |

**Section playbooks.** For merged *Results and Discussion*, read both playbooks
and apply them by paragraph function.
- Introduction → [introduction.md](references/introduction.md)
- Methods → [methods.md](references/methods.md)
- Results, figure/table captions, or table footnotes → [results.md](references/results.md)
- Discussion → [discussion.md](references/discussion.md)
- Title, Abstract, Conclusion, or contribution compression → [synthesis.md](references/synthesis.md)
- Supplementary materials, appendices, or accompanying datasets → [supplementary.md](references/supplementary.md)

### Tier 2 · Dynamic expansion (on signals found while reading or editing)

**Optional pre-edit probe for local files.** When Python and the file reader
are available, prefer one quiet, read-only run of
[manuscript_lint.py](scripts/manuscript_lint.py) on the supplied target files
before editing. Use a basic scan or `--style-audit` without benchmark extraction
for a quick prose check. Use applicable project rules and companion files, and
enable `--double-blind` when anonymization is requested or required. Read
reported findings even when lint returns a nonzero status. Pasted text, missing
dependencies, or an unavailable scan use the same reading and manual checks
without a setup prompt. Never represent an unavailable scan as completed.

| Signal in text, notes, workflow, or probe findings | Load immediately & action boundary |
|---|---|
| Redundant caveats, chained scope-brakes, translationese, or lint style clusters/repetition | Apply the mandatory naturalness and protection guides. For suspected redundant hedging or braking, also load [scientific-integrity.md](references/scientific-integrity.md) and verify qualifier function in context. Lint flags surface patterns; assess hedging and braking from the actual prose. |
| Causal/mechanism leaps, cross-scale/cross-method comparisons, citation-support doubts, or missing load-bearing data/methods | Apply the logic and evidence route above. Flag exact sentences and missing evidence before altering author scientific claims. |
| Weak paragraph progression, missing sentence bridges, or structural reorganization | Apply the argument route above and check the relevant section's function. |
| Companion notes, cross-section number/term conflicts, deletions affecting displays/references, or lint cross-reference findings (e.g. `display-ref`, `display-order`, `citation-missing-ref`, `supp-missing`, `tex-ref-missing`) | Load [continuity-and-consistency.md](references/continuity-and-consistency.md) and the applicable playbooks. Verify each link against the supplied files; citation presence and citation support require separate checks. |
| Identity leak in a blinded file (e.g. `blind-leak`) | Apply the pre-submission route above and verify the affected file and location before proposing a repair. |
| Unsettled draft voice (rough/AI draft vs. approved anchor), style consistency across sections, or an explicit style-sample/venue request | [style-source-contract.md](references/style-source-contract.md) (+ [reference-learning.md](references/reference-learning.md) when external papers/guides are used for style or venue rules; citation-fact checks stay on [scientific-integrity.md](references/scientific-integrity.md)) |
| Mechanism/causality sensitivity, Title–Abstract–Conclusion alignment, or deletion with scientific dependencies | [scientific-review-axes.md](references/scientific-review-axes.md) |
| Unresolved choice in operation, scope, scientific position, or `content-only` vs. `approved-anchor` that changes the result | [author-intent-interview.md](references/author-intent-interview.md) |
| Cross-section shared decisions, a next-session handoff, or a need to isolate planning from drafting | Apply the project-work trigger above for the matching context, session, or drafting handoff. |

**Plain-language interaction.** Proceed when the request is clear. If the
author needs help choosing a deliverable, offer up to three relevant options
with outputs and one copyable next request. Describe checks, choices, and
findings in ordinary language. Keep routing labels, internal file names (e.g.
`MANUSCRIPT-CONTEXT.md`, `VENUE-PROFILE.md`, `AUTHOR-VOICE.md`), and CLI
options out of routine replies. Introduce project records or advanced tooling
when helpful for repeated long-manuscript work or when the author asks. Run a
full adversarial Grill only on explicit request.

## 2. Scientific boundaries, evidence weighting, and author control

- **Strict factual & causal discipline:** Use only supplied or inspected facts,
  data, methods, and sources. Preserve numbers, units, identifiers, formulas,
  citation keys, display references, terminology meaning, scope, modality, and
  causal force. Keep observation, interpretation, and implication distinct;
  association, co-location, temporal order, model fit, and proxies never
  independently establish causation or mechanism. For cross-scale or cross-method
  comparisons, match population, denominator, and measurement conditions first.
- **Author control & provenance:** Primary artifacts and inspected sources
  govern facts. Within that evidence boundary, use the author's latest explicit
  decision for interpretation, terminology, scope, and claim strength, then
  consult current project records before older drafts or notes. Surface
  conflicts that affect the requested work. Keep observations, interpretations,
  and decisions separate with recoverable origins.
- **Decision status** (complete contract in [manuscript-context.md](references/manuscript-context.md)):
  `working` is the current manuscript position and can guide ordinary edits
  unless marked exploratory, reopened, or contradicted. `accepted` requires
  explicit author acceptance of that specific decision. `provisional` is an
  open interpretation or proposal; keep its unresolved consequence visible
  outside settled prose.
  `rejected` is kept only to prevent regression. Evidence verification is
  independent of author acceptance.
- **Evidence weighting and need-to-know discipline:** Allocate space and detail
  by weight in the core argument: (1) separate primary evidence from auxiliary
  framing/baselines so auxiliary data never competes with primary Results or
  replays SI tables line by line; (2) report data exclusions only when items are
  removed from reported displays, omitting them materially changes validity, or
  the discipline's reporting standard (e.g., CONSORT/PRISMA) requires a flow—never
  volunteer upstream workspace pruning history; (3) match procedural detail to
  paper genre (full rigor for novel/claim-bearing steps, concise summary for
  routine/auxiliary tests); (4) import external literature parameters only where
  they directly support or contrast with a specific claim.
- **Material sufficiency gate:** Before substantive drafting or review, check
  load-bearing dependencies. Stop affected spans when a load-bearing deficit
  remains; name the missing material, why it matters, and offer bundled options
  (supplied material, authorized retrieval/analysis, or explicitly accepted
  provisional draft with gaps marked). New literature retrieval and new analysis
  require an explicit request.

## 3. Style sources, carrier preservation, and drafting workflow

- **Style-source contract:** Surrounding approved prose is the default style
  anchor, never an uncalibrated/AI rough draft. When unsettled and material to
  rewriting, ask once whether the draft is `content-only` or `approved-anchor`.
  Keep lifecycles separate: venue contracts & per-section baselines in
  `VENUE-PROFILE.md`, paper-specific state/terms in `MANUSCRIPT-CONTEXT.md`,
  optional scoped personal preferences in `AUTHOR-VOICE.md`. Adopting a paper as
  a style benchmark never authorizes citing its facts.
- **Preserve the carrier:** Edit inside the original carrier—preserve LaTeX
  citation commands, labels, math, and macros; Word fields, comments, and
  tracked changes; Markdown markup; and unresolved TODOs. Format conversion,
  comment cleanup, and accepting tracked changes are separate explicit actions.
- **Integrated drafting order & core invariants:** For substantive work, execute:
  1) recover evidence & pass material gate → 2) build/audit reasoning trace &
  content-bearing bridges → 3) check facts, scope, modality, and causal force →
  4) improve genre fit & naturalness (active both during drafting and as a
  section-scale audit for >=3 connected paragraphs) → 5) reconcile duplicates by
  author state/evidence correctness, then terminology continuity, then
  specificity (report unresolved conflicts) → 6) run final check.
- **Naturalness & once-bounded anti-brake invariants:** Use plain, restrained,
  discipline-standard prose in continuous plain text (reserve parentheticals and
  bolding for required headings, citations, cross-refs, first-mention acronyms,
  and standard statistics; express approximations in formal words). Across prose,
  captions, footnotes, and SI, keep concise decoding aids while omitting
  cross-zone replay and preemptive defensive caveats. **State each distinct
  boundary once at the level where it belongs:** stop appending per-subsection
  disclaimer paragraphs or chaining consecutive braking sentences that merely
  restate the same scope, while retaining genuinely independent conditions (such
  as detection limits or sample constraints) that would alter interpretation if
  omitted, stated once where they govern inference or the next test.
- **Single-context default:** Draft in one context, even for multiple versions.
  Use separate contexts when the author requests independent agents, planning
  residue interferes, or interdependent evidence requires isolated review.

## 4. Delivery and verification checks

Return the requested form cleanly: substantive drafts/rewrites include the
compact reasoning trace unless manuscript-only (`只给修改稿`) is requested; in
user-facing Chinese, mark uninspected citation support as **“支持尚未核实”**.
Show missing bridges/gaps in the reasoning summary rather than smoothing them
over in prose, and keep editing notes outside the manuscript.

**Minimum intervention.** Match the edit and explanation to the request.
Preserve sound syntax and paragraph structure in wording-only edits. For a
sentence or passage polish, return the revised text with one or two plain
sentences on meaningful changes, or just the text if requested. Use a compact
reasoning summary for work that changes the argument, even when the span is
short. For read-only reviews, return findings in the requested scope.

Verify source fidelity, terms, numbers, citations, modality, and grammar for
all edits. Where reasoning changes, check evidence-to-claim links and sentence
progression. For three or more connected paragraphs, audit section-scale
patterns and run `--style-audit` on local files when available. For manuscript-wide
or cross-section work, also check the scientific arc, section-appropriate
expression, and captions, table notes, equations, and SI; use `--style-audit`
on local files when available. Preserve a before version before substantially
rewriting a local file. Run `compare <before> <after>` when both versions and
the tool are available; otherwise check against the supplied basis. Confirm
manually which subject or group each value belongs to.

For any edit to a supported local manuscript (`.md`, `.qmd`, `.rmd`, `.txt`,
`.rst`, `.tex`, or `.docx`), run [manuscript_lint.py](scripts/manuscript_lint.py)
before delivery when available. Resolve errors introduced by the edit or within
authorized scope. Flag pre-existing out-of-scope errors or unresolved `TODO`s
for the author. Use the same manual verification when the script is unavailable.

- **Mechanical & submission gates:** run with project `--config .manuscript_lint.json`
  or active flags (`--supplement <file>`, `--highlights <file>`,
  `--require-section`, `--double-blind`, `--strict-parens`, `--forbid`,
  `--allow-paren`). Keep `.manuscript_lint.json` free of raw PDF paths.
- **Benchmark comparison (`--ref` / `--ref-section`):** pass benchmark paper
  files/dirs or a `profile --write-baseline` JSON (never `VENUE-PROFILE.md` or
  `STYLE-PROFILE.md`). Pair `--ref-section <Section>` when checking one section.
- **Carriers:** `.docx` uses read-only XML extraction (skips `<w:del>`, field
  codes, comments); `.tex` masks preambles, `%` comments, math, and cite macros;
  `.pdf` works for `--ref`, `profile`, and `compare`. Export `.odt`/`.rtf`/cloud
  drafts to text/Markdown to run checks.

Never claim unavailable context was checked. Complete when the deliverable is
usable within authorized scope, faithful to supplied evidence and author state,
and material issues are resolved or surfaced.
