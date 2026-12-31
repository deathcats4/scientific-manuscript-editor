---
name: scientific-manuscript-editor
description: >-
  Use for scientific manuscript writing, editing and review, even one sentence.
  Identify the paper and section from the passage, prior turns or a handoff.
  This includes choosing a draft after planning (“按第二种写”), polishing
  (“改顺一点”), resuming after a summary and assigning or receiving drafts
  (“派两个人各写一版”). Load the skill before drafting or dispatching.
  Covers 中英文论文写作、按口头意见或批注改稿、专业术语核查、参考文献学习、提炼研究贡献与应用意义、润色、翻译、去AI味、去防御性写作、审稿回复、投稿前检查,
  Introduction, Methods, Results, Discussion, abstracts, conclusions,
  supplements, journal style, evidence, citations, figures, tables,
  期刊排版、投稿模板、图注表注、Word 导出与 PDF 版面核对.
  Follow the current deliverable when the topic changes.
metadata:
  short-description: "Author-controlled scientific manuscript editing"
  version: "1.15.0"
---

# Scientific Manuscript Editor

Read this entry in full, including when only a preview was supplied. Reuse
complete text still in context.

**After compaction or handoff**, check which instructions are still present.
A summary of past reads cannot supply the rules. When preparing a summary
for continuing manuscript work, preserve the options, author decision and
evidence limits. Put the following first under next steps, using the actual
paths and section: “On the next manuscript request, even a one-line reply,
first read `$scientific-manuscript-editor` (SKILL.md) and the target section
guide unless their full text is present. Then draft or delegate.” Update
the target if it changes. Keep this out of routine replies.

## 1. Decide what the author needs

Recover the requested output, editable span, language, current author decision
and supporting material from this turn, the passage, earlier choices and any
handoff. When comparing approaches, tie each option to its target and actual
difference in meaning or organization. On a short follow-up recover the
selected option and its limits. Respect planning-only and read-only requests.
Reassess on each turn and leave this workflow for unrelated work.

**Revise for a reader who has never seen the conversation.** Use the same
approach for a one-line chat request, a margin note or reviewer feedback.

1. Separate the problem from the proposed fix. A question may call for an
   explanation in chat alone. Treat a suggested cause as a possibility
   until the evidence and the author's position warrant using it.
2. When asked to revise, fix the problem where it arises. Preserve sound
   surrounding prose and argument. Apply a paper-wide request to the issue
   it names. Flag any needed change outside the authorized scope.
3. Start from what the paper has established so far. Supply the evidence,
   rationale or intermediate step readers need at that point. Let the science
   determine the order, even when comments arrive in a different sequence.
   Keep editorial decisions and replies to commenters separate from the paper.

**Check each requested change before writing.** For mixed tasks, separate the
outputs by target and operation. Keep shared facts and decisions consistent.
Examine what the source says, what the request would make it say and what the
supplied evidence permits. For new text, use the approved aim, observations or
outline as the basis. Ask internally:

- Who or what is being compared, under which conditions and with what result?
- Would a reader infer a different direction, scope, degree of certainty,
  attribution, sequence, cause or explanation? Would a necessary condition
  disappear? Check the supplied text itself for conflicts with the evidence.
- Does the author want a change of expression, a judgment about support, or
  a new argument? Preserve the requested scope. Use existing materials before
  asking a question. Clarify only a remaining choice that changes the outcome.

**For every target**, apply the core rules below. Read the matching guide
before working on an identifiable section, even if only an earlier turn
names it. Use the destination (e.g. Discussion when interpreting Results).
Switch guides with the target. Do not infer a section from a topic word.

**When meaning is fixed**, these rules cover local wording, faithful
translation and expressing a supplied objective or observation with all
its conditions intact. An unlabelled sentence can use this entry alone
if no specialist task applies.

**Recover the author's writing preferences before drafting or delegation.**
For an identified local project with the Viewer library, run
`python -B -X utf8 <skill-dir>/scripts/author_feedback.py --root <project> --check`
before the first edit, on resumption, before substantial rewrites and after
feedback changes. Read the actual output. Apply relevant `active` rules in
scope. Use `style_hints` only as revisable examples of expression. If
`adaptive` is true, follow [the feedback handoff](references/author-feedback.md)
on corrections or when the author carries forward reviewed prose, without
asking for item-by-item approval. With capture alone, suggest candidates.
Respect read-only and isolation limits. Never mine prior chats.

**Before a substantial rewrite**, recover the latest author decisions and
rejected directions separately from the voice sample. Read the relevant
project records and one or two actual retained or approved passages in the
same section or genre when available. A version number, a heading or a lint
result cannot stand in for the passages. Changing the argument does not by
itself authorize resetting the voice. Keep unaffected wording. Later
instructions, inspected evidence and applicable hard requirements govern.

**When meaning could change or is unclear**, load the relevant specialist
guidance below before accepting the change, even for a single word. For
example, moving a study condition to the end preserves it. Dropping it can
broaden the study population. Changing “tracked” to “controlled” can turn
co-variation into causation. Judge the relationship in context, including
when the author only asks to polish. If support is missing, keep the
supported wording or leave the affected claim open. Continue independent work.

Apply all matching rows to the affected work. Read each selected guide in
full before the relevant decision.
If a tool truncates a batch, recover the missing passages. Headings, file
names and search hits alone do not suffice. Disclose unavailable guidance.
Reassess during editing and the final check. Keep routine checks internal.

**Section playbooks.** For merged *Results and Discussion*, read both playbooks
and apply them by paragraph function.
- Introduction → [introduction.md](references/introduction.md)
- Methods or questions about a design choice or parameter (“为什么选这个值”“这个参数要解释吗”) → [methods.md](references/methods.md). Distinguish the recorded reason from what the setting does. Keep the destination guide and the requested scope.
- Results, figure/table captions, table footnotes, or choosing which findings to quantify in prose (“数字太多”“突出趋势”) → [results.md](references/results.md). Keep the destination section's guide when reporting results elsewhere.
- Discussion → [discussion.md](references/discussion.md). When drawing on quantitative results, also use [numerical selection](references/results.md#choose-which-numbers-belong-in-the-text).
- Title, Abstract, Conclusion, or contribution compression → [synthesis.md](references/synthesis.md)
- Supplementary materials, appendices, or accompanying datasets → [supplementary.md](references/supplementary.md)

### Add guidance for the decisions each part requires

| Decision or task | Required reading and action |
|---|---|
| Synthesize prior studies (“精简前人研究”“合并引证”), assess citation support or evidence fit, or evaluate or revise a claim, its scope, qualifiers or scientific meaning | Read [scientific-integrity.md](references/scientific-integrity.md). Check the exact wording against the evidence, including cross-scale comparisons, missing methods and contested interpretations. Preserve the supported strength. |
| Draft or substantially revise a paragraph, develop, restructure or audit an argument, explain why, link observations to a conclusion, or repair unclear purpose or missing steps (“这段想说什么”“前后接不上”) | Read [manuscript-reasoning.md](references/manuscript-reasoning.md), [scientific-integrity.md](references/scientific-integrity.md) and [reasoning-trace.md](references/reasoning-trace.md). Check the argument from the finished text even for prose-only delivery. A supplied objective alone requires no new inference. |
| Develop or assess a contribution or implication (“讨论太浅”“格局小了”“比已有方法多看到了什么”) | Apply the argument row and the [Discussion guide](references/discussion.md) alongside the target section guide. Identify what the evidence changes and where it applies. For compression of an established contribution alone, use the synthesis route above. |
| Causal or mechanistic interpretation, including a proposed upgrade from association | Read [scientific-integrity.md](references/scientific-integrity.md) and [scientific-review-axes.md](references/scientific-review-axes.md). Apply the argument row when constructing or auditing the explanation. |
| Naturalness, AI-style or repetition review, defensive-writing cleanup, substantive paragraph drafting or rewriting, recurring style problems, or section-wide prose work | Read [academic-naturalness.md](references/academic-naturalness.md) and [academic-protection.md](references/academic-protection.md). For defensive writing or questionable hedging also read scientific integrity. For scan-only work report functions and defects without rewriting or inferring authorship. |
| Rewriting, compressing, merging, deleting or comparing passages where evidence, interpretation or citation roles may change | Read [academic-protection.md](references/academic-protection.md). Compare the scientific work of both passages, including the role of retained citations. Apply the claim row when support or meaning is at stake. |
| Multiple sections, whole manuscripts, or dependencies across text, displays, labels or references | Read [continuity-and-consistency.md](references/continuity-and-consistency.md). For multi-section work add [scientific-review-axes.md](references/scientific-review-axes.md). Proceed section by section with the matching guide, then reconcile terms, numbers, negation and modality. Check reference presence separately from support. |
| Reviewer revision or reply | Read scientific integrity, reasoning trace, continuity and the affected section guides. Match each response to the location of the actual or proposed change. Distinguish completed work from proposals. Never invent analyses or strengthen claims to appease a reviewer. |
| Learn from papers, check terminology, or resolve a doubtful term, translation, collocation or dense noun phrase (“专业名词核查”“这个说法同行用吗”“这个词看不懂”) | Read [reference-learning.md](references/reference-learning.md). Use relevant project decisions and comparable passages to check meaning and usage, even for one phrase. Apply the claim row if the choice affects the science. |
| Substantial rewrites, style samples, venue profiling, or unsettled voice | Read [style-source-contract.md](references/style-source-contract.md). Add [reference-learning.md](references/reference-learning.md) for external style models. Separate observed tendencies from requirements. |
| Setting up a target journal, learning a venue from PDFs or templates, making or revising figures, tables or captions, page layout, submission formatting, or export | Read [layout-learning.md](references/layout-learning.md). During authorized journal setup, record available requirements in `VENUE-FORMAT.md` before the first draft. Recover applicable rules in that file, `VENUE-PROFILE.md` and `LAYOUT-PROFILE.md` before producing affected items. Check stage and version, inspect missing evidence and verify rendered results. Include this step in figure and export handoffs. Actual manuscript comparisons are optional. |
| Submission, double-blind, Highlights, or supplement checks | Read continuity and scientific review axes, plus supplementary and [layout-learning.md](references/layout-learning.md) when auditing upload files. When local files are available, run `manuscript_lint.py --submission-pack <dir-or-archive>` (add `--double-blind` when required) across Word, LaTeX, PDF, figure, spreadsheet and archive deliverables. Check text, headers, footers, comments, revisions, asset links and metadata. Report coverage. |
| Two-axis review (双轴审查), Title–Abstract–Conclusion alignment, or deletion with scientific dependencies | Read scientific review axes. For two-axis review apply the argument row and report scientific fidelity separately from argument and genre quality, then dispositions and gaps. |
| Assigning manuscript writing or review | Before dispatch read [handoff-drafting.md](references/handoff-drafting.md). Tell each recipient to load `$scientific-manuscript-editor` and applicable guides in its own context. Include the section, source material, author position, evidence limits, scope and assigned approach. |
| Multi-section projects, relevant project records, persistent context or cross-session work | Read [manuscript-context.md](references/manuscript-context.md). For a session handoff add [manuscript-session-handoff.md](references/manuscript-session-handoff.md). A follow-up alone needs no project record. |
| Unresolved author choice that changes the result | Read [author-intent-interview.md](references/author-intent-interview.md). Ask only for what remains material. Run a full adversarial Grill only on request. |

**Optional pre-edit probe for local files.** When Python and the file reader
are available, prefer one quiet, read-only run of
[manuscript_lint.py](scripts/manuscript_lint.py) on the supplied target files
before editing. Use a basic scan or `--style-audit` without benchmark extraction
for a quick prose check. Use applicable project rules and companion files, and
enable `--double-blind` when anonymization is requested or required. Read
reported findings even when lint returns a nonzero status. Pasted text, missing
dependencies, or an unavailable scan use the same reading and manual checks
without a setup prompt. Never represent an unavailable scan as completed.

Treat lint findings as signals for the matching rows, including style
clusters, broken display links and identity leaks. Verify in context.
Use plain language with the author. Keep internal labels, filenames,
commands and routing decisions out of routine replies. Offer up to three
concrete options and a copyable request if the author needs help choosing.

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
- **Choose the evidence first.** When drafting or authorized to condense
  results, give a simple ranking or trend in words with its verified panel
  or table. Omit group-by-group values when only the ordering matters.
  Retain decisive magnitudes, thresholds, denominators, uncertainty and
  required disclosures. Preserve values in language edits and faithful
  translation.
  Treat changes flagged by `compare` as items to verify against the original.
- **No parenthetical data in manuscript prose by default.** Never attach
  measurements or statistics to a noun or claim in parentheses, even a
  single percentage, range, sample size, coefficient, p-value or confidence
  interval. Write necessary values directly into the sentence with their
  subjects and units. A figure reference in the same parentheses does not
  exempt a value. Only an explicit author instruction or a verified
  disciplinary or venue requirement for that notation permits an exception,
  limited to its stated scope. A prior draft or a common example is insufficient.
  Preserve quotations, mathematical grouping and protected text.
- **Material sufficiency gate:** Before substantive drafting or review, check
  load-bearing dependencies. Stop affected spans when a load-bearing deficit
  remains; name the missing material, why it matters, and offer bundled options
  (supplied material, targeted literature retrieval, or an explicitly accepted
  provisional draft with gaps marked). For substantive drafting, argument review,
  and citation-support work, targeted literature retrieval is the default way to
  close a load-bearing literature gap. Keep the search bounded to the current
  claim or decision, inspect the source before relying on it, and report relevant
  contrary evidence and coverage limits. A user request for supplied materials
  only, no network access, or no new references overrides this default. New
  analysis still requires an explicit request.
  When asked to explain a difference, check what distinguishes the proposed
  cause from simple co-variation. If the basis supports only a comparison,
  write that comparison and identify the missing link outside the prose.
  Introduce a new hypothesis only when invited and label it as such. Adding
  a modal verb alone cannot supply evidence.

## 3. Style sources, carrier preservation, and drafting workflow

- **Style-source contract:** Surrounding approved prose is the default style
  anchor, never an uncalibrated/AI rough draft. When unsettled and material to
  rewriting, first use scoped corrections and reviewed text carried forward
  as a provisional style reference. Ask about draft role only if the
  remaining choice materially changes the requested result.
  Keep lifecycles separate: venue contracts & per-section baselines in
  `VENUE-PROFILE.md`, paper-specific state/terms in `MANUSCRIPT-CONTEXT.md`,
  optional scoped personal preferences in `AUTHOR-VOICE.md`. Adopting a paper as
  a style benchmark never authorizes citing its facts.
- **Technical language.** When drafting, translating or revising, reuse terms
  and typical word combinations learned for the same concept in this paper.
  Check the whole expression. Can readers tell what was measured, classified
  or related to what? Keep established terms intact and spell out any hidden
  relationship in the sentence. Recheck unfamiliar combinations using §1.
- **Preserve the carrier:** Edit inside the original carrier—preserve LaTeX
  citation commands, labels, math, and macros; Word fields, comments, and
  tracked changes; Markdown markup; and unresolved TODOs. Format conversion,
  comment cleanup, and accepting tracked changes are separate explicit actions.
- **Protect meaning while improving expression.** Read the paragraph for
  function before changing the wording. Keep sound syntax, disciplinary
  terms, purposeful repetition, passive voice, contrast and uncertainty where
  they do real work. Preserve substantive negation, attribution, comparison
  groups and the mapping of each value to its subject. Prefer precise ordinary verbs.
  Cut empty framing, unsupported connectors and stock significance claims.
  Before compressing, locate where each needed fact, link and qualifier
  survives. Restore any lost function and check the surrounding prose.
- **Naturalness.** Use continuous scholarly prose. Follow author and journal
  requirements. Keep functional parentheses for citations, cross-references,
  acronym definitions and chemical notation. Prefer full
  clauses to decorative dashes. Preserve punctuation that carries meaning.
  State each material boundary once where it governs interpretation. Keep
  independent conditions such as detection limits. Remove repeated disclaimers,
  unsolicited defenses and duplicate detail across text, captions and SI.
- **Substantive work.** Recover evidence and author intent, check the
  inference and its intermediate steps, then refine expression and check
  continuity. Preserve an outline's intended relations without mechanically
  mirroring its order. Resolve duplicates by current author state and
  evidence, then terminology continuity, then specificity. Surface conflicts.
- **Single-context default:** Draft in one context, even for multiple versions.
  Use separate contexts when the author requests independent agents, planning
  residue interferes, or interdependent evidence requires isolated review.

## 4. Delivery and verification checks

**Reread the passage in context with the request, outline and reply set aside.**
For substantive drafting, revision or logic review, use the
[reader check](references/reasoning-trace.md) at the requested scale.
Reconstruct the inferences, paragraph contributions and section purpose
from the text before comparing them with the intended argument.
Restore any necessary, supported explanation left only in the reply. Cut
defenses that serve only to preempt an imagined objection.

**Inspect every parenthesis in the finished prose**, even without lint.
For each reported value apply §2. Remove redundant values when in scope
or integrate necessary evidence into a clause. Do not move a list into
commas or brackets. Keep the display reference. Recalculate each implied
ratio, difference or threshold against **each** named comparator using
the original units and denominators. Keep a confidence level distinct
from a cutoff applied to an interval bound, including in the closing
sentence. If only the ordering is supported, state that ordering.
Check for exceptions and reversals before delivery.

**Check caveats inherited from the draft.** When revising prose, including
“改顺，保持原意”, read the passage once without each rebuttal. What would
readers now wrongly conclude? If the claim already says “some” or “could”
and only the rebuttal introduces “all”, “inevitable” or “the only cause”,
delete that rebuttal, even if present in the original. Keep the supported
explanation and its qualifier. Recheck the exact clause it qualifies.
“May explain the result” must not become “produced the result” when
the caveat goes. Do not move the defense into a note.
Retain any distinct evidence, consequential limitation, live alternative
or required disclosure. Respect faithful translation, protected text and
review-only scope. Check the result against the original request.

**Compare the proposed output with the original basis again.** If a reader
could now infer a different claim or lose a condition or logical step, apply
the matching guidance in §1 and recheck the affected passage before delivery.
A request for brevity never waives this check.

For rewrites, compare the actual before/after openings, conclusions, sentence
structure and paragraph endings against the recovered voice and corrections.
Check for repeated disclaimers, restored rejected claims or formatting, and
changed evidence strength. Repair drift before delivery. A clean lint report
cannot establish that author preferences were followed.

For routine drafting or revision, give the revised prose and, if helpful,
one or two plain sentences on meaningful changes or unresolved evidence gaps;
do not attach a numbered reasoning trace or sentence-bridge ledger by default
unless the author asks for a logic review or explanation. Never expose private
chain-of-thought. Honor manuscript-only requests (`只给修改稿`). Keep editorial
notes outside the manuscript. For read-only reviews return findings only.
In Chinese, mark uninspected citation support **“支持尚未核实”**.

Verify source fidelity, terms, numbers, citations, modality, and grammar for
all edits. Where reasoning changes, check evidence-to-claim links and sentence
progression. For three or more connected paragraphs, audit section-scale
patterns and run `--style-audit` on local files when available. For manuscript-wide
or cross-section work, also check the scientific arc, section-appropriate
expression, and captions, table notes, equations, and SI; use `--style-audit`
on local files when available. Preserve a before version before substantially
rewriting a local file. Run `compare <before> <after>` when both versions and
the tool are available. For substantive changes to a cited section, add
`--citation-section "Discussion"` using the relevant heading. Check the
matched scope and compare manually if coverage is unclear or unavailable.
Even when counts match, check which subject each value describes and which
claim each affected source supports. Report material losses or unresolved
tradeoffs concisely when the requested format allows.

For any edit to or generation/export of a supported local manuscript (`.md`,
`.qmd`, `.rmd`, `.txt`, `.rst`, `.tex`, `.docx`, or compiled `.pdf`), run
[manuscript_lint.py](scripts/manuscript_lint.py) on the actual deliverable
file(s) before delivery when available. When exporting from Markdown/LaTeX to
`.docx`/`.pdf`—or generating `.docx`/`.tex` directly—lint the exported or
generated deliverable itself rather than only the source file, so export- or
carrier-stage issues (such as `U+00A0` non-breaking spaces, template
`custom.xml` metadata, uncleaned comments/track changes, or CJK spacing drift)
are caught before sharing with advisors or journals. Resolve errors introduced
by the edit or within authorized scope. Flag pre-existing out-of-scope errors
or unresolved `TODO`s for the author. Use the same manual verification when the
script is unavailable.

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
