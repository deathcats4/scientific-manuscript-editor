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
auditable with a compact reasoning summary unless the author requests
manuscript-only output (`只给修改稿`). Never expose private chain-of-thought;
report only decision-relevant premises, evidence roles, inferred relations,
uncertainties, and gaps grounded in supplied material. Preserve a sound
passage, execute an outline's intended scientific relations rather than
mechanically mirroring its item order, and honor author or journal requirements
within scientific boundaries.

Whenever any edit is written to a local manuscript file (`.md`, `.qmd`, `.rmd`,
`.txt`, `.rst`, `.tex`, or `.docx`), run [manuscript_lint.py](scripts/manuscript_lint.py)
before delivery: fix all lint errors introduced by the current edit or inside
the authorized scope, and list pre-existing out-of-scope errors or unresolved
`TODO`s separately for the author rather than silently rewriting unrelated
sections or refusing a bounded edit.

## 1. Recover basis and route dynamically

Read the supplied manuscript, relevant figures, methods, notes, and inspected
sources before asking the author to restate them. Use the **Two-Tier Dynamic
Routing** below: pick the lightest start route from the task, then **expand
dynamically whenever the actual manuscript text or notes reveal a signal**—never
lock yourself into a rigid bundle that ignores problems discovered while reading.
Expanding reading allows reporting adjacent scientific defects, while actual
edits remain bounded by the authorized scope.

Read each active reference **individually** (never concatenate many files in
one command) so tool-output truncation never hides rules. Do **not** impose an
arbitrary `2–4` file cap across multi-section or full-manuscript tasks; load
every reference triggered by the current scope and discovered signals.

**Shared substantive baseline** (applies to every substantive drafting,
restructuring, or argument-changing revision—even 1–2 paragraphs, and across
every body section of a full manuscript): load
[manuscript-reasoning.md](references/manuscript-reasoning.md),
[reasoning-trace.md](references/reasoning-trace.md) (internal check always
active; omit from output only when `只给修改稿` is requested),
[academic-naturalness.md](references/academic-naturalness.md), and
[academic-protection.md](references/academic-protection.md) (plus
[scientific-review-axes.md](references/scientific-review-axes.md) when
mechanism/causality, Title–Abstract–Conclusion, cross-section, or submission
scope is involved).

### Tier 1 · Start route (by task scope)

| Task / Scope | Start action & initial references |
|---|---|
| **Local edit** (isolated grammar, phrasing, terminology, citation-key, or display-ref fix that does not alter evidence or reasoning) | Edit directly using surrounding context; expand only if a Tier 2 signal appears. |
| **Substantive passage or single section** (1–2 paragraphs changing evidence/argument, or drafting/restructuring/deep-revising one section) | Apply the **Shared substantive baseline** + the active section playbook from the map below. |
| **Full-manuscript drafting or multi-section substantive revision** (起整篇初稿 / 全篇实质改写) | **Do not skip section playbooks or replace them with Continuity + Synthesis alone.** 1) Lock global evidence, terminology, and author state via [scientific-integrity.md](references/scientific-integrity.md), [continuity-and-consistency.md](references/continuity-and-consistency.md), and [manuscript-context.md](references/manuscript-context.md) (when maintaining `MANUSCRIPT-CONTEXT.md`); 2) Apply the **Shared substantive baseline** and execute sequentially by section in the same context by default, **loading each section's playbook individually right before drafting or revising that section** (`introduction` → `methods` → `results` → `discussion` → `synthesis` / `supplementary`); 3) Finish with [continuity-and-consistency.md](references/continuity-and-consistency.md), [scientific-review-axes.md](references/scientific-review-axes.md), and post-edit checks. |
| **AI-style / repetition scan only** (`只检查 AI 味儿` / `扫描 AI 腔`) | Load [academic-protection.md](references/academic-protection.md) and [academic-naturalness.md](references/academic-naturalness.md); inspect local function and report findings without rewriting or inferring authorship. |
| **Defensive-writing cleanup** (`去防御性写作` / `消除防御性` / “写得太怂、老找补”) | Load [academic-naturalness.md](references/academic-naturalness.md), [academic-protection.md](references/academic-protection.md), and [scientific-integrity.md](references/scientific-integrity.md); test each qualifier by reader function, apply `KEEP` / `TIGHTEN` / `RELOCATE` / `QUERY` / `CUT`, preserve calibrated scientific boundaries, and propose a positive `QUERY` phrasing when recasting a retreat requires an author scientific choice. |
| **Logic, evidence, terminology, or claim-strength audit only** | Load [scientific-integrity.md](references/scientific-integrity.md) and [reasoning-trace.md](references/reasoning-trace.md) (plus the matching section playbook for section-specific audits like Methods reproducibility or Results caption checks); preserve unrelated expression. |
| **Academic C↔E translation or de-translationese** (`中英翻译` / `译成投稿英文` / `去翻译腔`) | Distinguish cross-language translation from same-language naturalness cleanup: load [academic-protection.md](references/academic-protection.md) and [academic-naturalness.md](references/academic-naturalness.md); for multi-section translation also load [continuity-and-consistency.md](references/continuity-and-consistency.md) to align terms/numbers/negations/modality, and load [synthesis.md](references/synthesis.md) when Title, Abstract, or Conclusion is included. |
| **Reference learning, style benchmarks, or venue profiling** (`参考范文学习` / `提取期刊规范`) | Load [reference-learning.md](references/reference-learning.md) and [style-source-contract.md](references/style-source-contract.md) (separate Track A prose tendencies from Track B venue format/submission rules). |
| **Pre-submission hygiene, double-blind, Highlights, or supplementary check** (`投稿前检查` / `投稿前体检` / `双盲检查`) | Load [continuity-and-consistency.md](references/continuity-and-consistency.md), [supplementary.md](references/supplementary.md) (when SI/appendices exist), and [scientific-review-axes.md](references/scientific-review-axes.md); verify author/affiliation lines, headers/footers, comments/revisions, and file metadata across main and supplementary files (report exact verified scope rather than treating `--double-blind` as blanket clearance). |
| **Two-axis review** (`双轴审查`) | Load [scientific-review-axes.md](references/scientific-review-axes.md), [scientific-integrity.md](references/scientific-integrity.md), and [reasoning-trace.md](references/reasoning-trace.md); report *Scientific fidelity* and *Argument and genre quality* separately, then disposition and gaps. |

**Section playbook map** (load the matching guide whenever its section is drafted, restructured, substantively revised, or audited for section-specific completeness/quality; for merged *Results and Discussion*, load both `results.md` and `discussion.md` and select by paragraph function):
- Introduction → [introduction.md](references/introduction.md)
- Methods → [methods.md](references/methods.md)
- Results, figure/table captions, or table footnotes → [results.md](references/results.md)
- Discussion → [discussion.md](references/discussion.md)
- Title, Abstract, Conclusion, or contribution compression → [synthesis.md](references/synthesis.md)
- Supplementary materials, appendices, or accompanying datasets → [supplementary.md](references/supplementary.md)

### Tier 2 · Dynamic expansion (on signals found while reading or editing)

Even when the user's prompt sounded narrow (e.g., "polish this Discussion"), **immediately load the corresponding reference before proceeding** if inspecting the manuscript, notes, or revision reveals any of these signals:

| Signal observed in draft, notes, or workflow | Load immediately & action boundary |
|---|---|
| Redundant caveats, trailing disclaimer paragraphs, chained scope-brakes, AI-style clustering, or translationese | [academic-naturalness.md](references/academic-naturalness.md) + [academic-protection.md](references/academic-protection.md) (+ [scientific-integrity.md](references/scientific-integrity.md) for boundary calibration) |
| Causal/mechanism leaps, cross-scale/cross-method comparisons, citation-support doubts, or missing load-bearing data/methods | [scientific-integrity.md](references/scientific-integrity.md) + [reasoning-trace.md](references/reasoning-trace.md) (polish wording without changing settled claims directly; flag exact sentences and missing evidence before altering author scientific claims) |
| Weak paragraph progression, missing sentence bridges, or structural reorganization | [manuscript-reasoning.md](references/manuscript-reasoning.md) + [academic-naturalness.md](references/academic-naturalness.md) |
| Companion notes (`study_notes`, older drafts), cross-section number/term conflicts, or deletions affecting displays/references | [continuity-and-consistency.md](references/continuity-and-consistency.md) |
| Unsettled draft voice (rough/AI draft vs. approved anchor), style consistency across sections, or an explicit style-sample/venue request | [style-source-contract.md](references/style-source-contract.md) (+ [reference-learning.md](references/reference-learning.md) when external papers/guides are used for style or venue rules; citation-fact checks stay on [scientific-integrity.md](references/scientific-integrity.md)) |
| Mechanism/causality sensitivity, Title–Abstract–Conclusion alignment, or deletion with scientific dependencies | [scientific-review-axes.md](references/scientific-review-axes.md) |
| Unresolved choice in operation, scope, scientific position, or `content-only` vs. `approved-anchor` that changes the result | [author-intent-interview.md](references/author-intent-interview.md) |
| Cross-section shared terms/decisions (`MANUSCRIPT-CONTEXT.md`), saving next-session handoff (`MANUSCRIPT-SESSION-HANDOFF.md`), or splitting planner–writer–reviewer | [manuscript-context.md](references/manuscript-context.md), [manuscript-session-handoff.md](references/manuscript-session-handoff.md), or [handoff-drafting.md](references/handoff-drafting.md) |

When the user asks what the skill can do or cannot frame a deliverable, offer
up to three relevant routes, their outputs, and one copyable next request; when
orienting a new project, briefly mention optional fast checks (mechanical lint,
`--style-audit`, `compare`, `profile`, `--write-config`, `--write-baseline`).
If the route is clear, state it briefly (omit for manuscript-only or bounded
local edits) and proceed. Run a full adversarial Grill only on explicit request.

## 2. Scientific boundaries, evidence weighting, and author control

- **Strict factual & causal discipline:** Use only supplied or inspected facts,
  data, methods, and sources. Preserve numbers, units, identifiers, formulas,
  citation keys, display references, terminology meaning, scope, modality, and
  causal force. Keep observation, interpretation, and implication distinct;
  association, co-location, temporal order, model fit, and proxies never
  independently establish causation or mechanism. For cross-scale or cross-method
  comparisons, match population, denominator, and measurement conditions first.
- **Author control & provenance:** Current manuscript propositions are the
  working baseline unless marked exploratory, contradicted by evidence, or
  reopened by the author. Keep observations, interpretations, and author
  decisions separate with recoverable origins; an AI proposal stays a proposal
  until accepted. Primary artifacts/sources govern facts; the author's latest
  explicit accepted decision governs interpretation, terminology, and direction
  within that evidence boundary. Keep superseded mechanisms and process history
  outside the manuscript.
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
- **Single-context default:** Draft in one context by default (even full sections
  or manuscripts). Split into planner–writer–reviewer via
  [handoff-drafting.md](references/handoff-drafting.md) only when planning
  residue interferes, interdependent cross-section evidence requires isolated
  review, or the author requests it.

## 4. Delivery and verification checks

Return the requested form cleanly: substantive drafts/rewrites include the
compact reasoning trace unless manuscript-only (`只给修改稿`) is requested; in
user-facing Chinese, mark uninspected citation support as **“支持尚未核实”**.
Show missing bridges/gaps in the reasoning summary rather than smoothing them
over in prose, and keep editing notes outside the manuscript.

Perform a proportional final check before delivery:
- **Local edit:** verify source, terms, numbers, citations, modality, and grammar.
- **Argument-changing passage or single-section revision:** check
  evidence-to-claim links, progression, and register; for `>=3` connected
  paragraphs, also run the section-scale pattern audit and `--style-audit` on
  local files. Keep a `<before>` copy before substantially rewriting an existing
  local file and run `compare <before> <after>` when two versions exist.
- **Manuscript-wide / cross-section work:** verify identity, numbers, claims,
  displays, scientific arc, section-appropriate expression, and non-body zones
  (captions, table footnotes, equations, SI) together; run `manuscript_lint.py`
  with `--style-audit`, plus `compare <before> <after>` when revising an
  existing manuscript with a preserved baseline (verify from-scratch drafts
  against supplied source materials; report findings for read-only reviews).
  Because `compare` checks occurrence counts of numbers, citations, and display
  calls, always manually confirm which subject or group each value belongs to.

For any local manuscript file edit, run [manuscript_lint.py](scripts/manuscript_lint.py)
before delivery, resolving errors introduced by the edit or within authorized
scope while surfacing pre-existing out-of-scope errors separately:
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
