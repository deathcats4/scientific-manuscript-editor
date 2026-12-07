# Style-source contract

Use this reference for new drafting, substantive rewriting, manuscript-wide
style coordination, or a task where the author selects a paper or older draft
as a style source. A local edit needs it when the author requests style beyond
the surrounding manuscript.

Keep the contract as an internal decision record. Persist durable artifacts by
lifecycle rather than mixing them in one file: venue submission rules, evidence
thresholds, and per-section baselines live in `VENUE-PROFILE.md` (created/merged
via `scripts/manuscript_lint.py profile`, never storing source facts or citation
authorization); paper-specific terms and `draft-style-role` live in
`MANUSCRIPT-CONTEXT.md`; optional cross-paper personal voice habits live in
`AUTHOR-VOICE.md` (scoped by language/genre). Legacy `STYLE-PROFILE.md` files
remain readable when present in existing projects. Explain the active style
basis when it materially affects the result or the author asks for an audit; do
not append that explanation to manuscript-only output.

## Build the contract before writing

Establish these fields internally:

1. **Task type** — local edit, new drafting, substantive rewriting, or
   manuscript-wide coordination.
2. **Section and venue** — Introduction, Methods, Results, Discussion, abstract,
   rebuttal, or another stated genre; target journal or audience when known.
3. **Style basis** — the surrounding approved manuscript by default; an
   author-designated reference set or explicitly authorized older draft when
   the author asks to learn from it; neutral field-appropriate prose when no
   manuscript context is available.
4. **Reference roles** — style benchmark, verified fact source, terminology
   source, reasoning model, or comparison source. A paper may have more than
   one role only when the author has authorized each role.
5. **Transferable tendencies** — information density, inferential granularity,
   paragraph movement, evidence and citation placement, claim calibration,
   sentence rhythm, connective density, and terminology repetition.
6. **Locked content** — facts, numbers, units, samples, formulas, citations,
   mechanisms, causal direction, uncertainty, scope, and the author's accepted
   scientific position.
7. **Disclosure** — the plain-language sentence that tells the author what
   shaped the prose and what an older draft was used for.
8. **Acceptance checks** — semantic fidelity, manuscript continuity, genre fit,
   source contamination, and whether each paragraph advances the reader's
   understanding of the section's scientific question.

## Style-source priority by task

| Task | Primary style basis | Role of selected references | Role of older drafts |
|---|---|---|---|
| Local edit | Approved prose immediately around the target | Calibrate a term or expression when needed | Context and continuity; expression only after explicit request |
| New paragraph or section | Surrounding approved manuscript; an author-designated reference set when requested | Benchmark for the requested section and venue | Continuity and content; expression only after explicit request |
| Substantive rewrite | Current manuscript's organization and surrounding voice; selected references when requested | Benchmark for the requested section and venue | Continuity and content; expression only after explicit request |
| Manuscript-wide coordination | Current manuscript continuity, with section-specific reference sets | Reconcile section-appropriate tendencies; keep each section's rhetorical work distinct | Current accepted wording and terminology; expression only after explicit request |
| No style source supplied | Neutral, direct, field-appropriate prose | Use no reference corpus | Treat an untrusted draft as content and context, not a voice sample |

The surrounding manuscript is the default style basis **only when its prose is
already author-approved**. Because many working drafts start as AI-generated or
uncalibrated rough text, distinguish two draft roles explicitly:

- **Content-only / cleanup draft (`content-only`)**: keep the draft's facts,
  numbers, citations, and accepted terminology, but do **not** inherit its
  sentence molds, connector density, or voice; write/rewrite using the active
  section baseline in `VENUE-PROFILE.md` (plus any matching scoped rules in
  `AUTHOR-VOICE.md`) or neutral field-appropriate academic prose.
- **Approved style anchor (`approved-anchor`)**: preserve the draft's existing
  voice and local cadence while improving clarity and reasoning.

When the current draft's style status is unrecorded and would materially change
substantive drafting or rewriting (for instance, when the draft shows AI-style
clustering or the author supplies external style benchmarks), ask once using a
compact choice (see [author-intent-interview.md](author-intent-interview.md))
and record the answer in `MANUSCRIPT-CONTEXT.md`. When the author chooses
`content-only`, the active `VENUE-PROFILE.md` section baseline (and matching
`AUTHOR-VOICE.md` preferences) outranks the draft's phrasing; if `AUTHOR-VOICE.md`
conflicts with a target venue's hard contract, the venue hard contract controls
unless the author explicitly overrides it. Otherwise, external reference
tendencies supplement an approved local voice rather than replacing it unless a
style transformation is requested.

## Select and separate references

- The author designates the style role of a supplied paper. When the role is
  ambiguous, ask one focused question before using it as an anchor.
- Select references according to the active task and source role. Keep local
  expression work focused; add section-level sources only when each contributes
  a relevant tendency from the same field, venue, or section. Quantity is not a
  target or a quality score.
- Keep separate profiles for Introduction, Results, Discussion, Methods, and
  other rhetorical jobs; each section keeps its own voice.
- Within a section, pair passages by argumentative function. Record the two
  passage locations and the reason for splitting or retaining a sentence.
  A new inferential premise can require a split. A contrast whose two sides
  depend on one qualifying condition can require a single sentence. Use
  corpus rates to locate candidates for inspection.
- Learn accepted scholarly conventions from published sources. Publication
  status is not an authorship or detector signal.
- Assign factual, terminological, reasoning, comparison, style, and
  venue-format roles separately, and activate each role only when the request
  supports it. For formatting and structural conventions, let an official Guide
  for Authors or submission template override published PDF typesetting layout,
  and use benchmark papers only for text-level conventions left open by the
  guide.

## Represent tendencies without imitation

Write the internal profile as abstract, corpus-supported tendencies, for
example:

- the paragraph reaches the observation before interpreting it;
- evidence and interpretation are adjacent when the inference is non-obvious;
- the central term is repeated rather than replaced with decorative synonyms;
- transitions are sparse when the relationship is recoverable from the science;
- uncertainty appears at the claim boundary rather than in a repeated disclaimer;
- a Discussion paragraph closes by advancing the next question rather than by
  restating its own conclusion.

Represent tendencies at an abstract level: information density, inferential
granularity, paragraph movement, and claim calibration. Keep distinctive
phrases, exact templates, recognizable skeletons, and source-specific facts
with the source. Treat each tendency as a soft preference supported by
convergence across the selected corpus.
Use these observations as adaptable preferences, not sentence-position rules
or quotas (inspect per-paper ranges rather than matching pooled means, and never
treat hedging frequency as a style quota). The author's scientific relationships
and effective existing prose remain the basis for applying them. When recurring
edits in `compare` diffs show stable author preferences, record editor
provenance (author, collaborator, AI-assisted, or unknown) as a local
observation first; promote a durable preference into optional `AUTHOR-VOICE.md`
(with a language/genre tag such as `[EN/Research]`) or `.manuscript_lint.json`
only after explicit author confirmation of future scope, and allow any paper to
override or retire it.

## Disclosure to the author

Use plain language, not internal labels. Examples:

- "本次新写的 Discussion 段落主要参考你指定的同领域文献，学习其证据展开和论断强度；旧稿只用于术语和研究内容连续性。"
- "这次是局部润色，我保留了目标段落周围原有的语体；参考文献只用于核对术语。"
- "你明确要求参考旧稿的表达方式，因此本次保留了它的句式和节奏；科学内容、论断强度和引用仍以当前稿件为准。"
- "没有指定风格样本，本次使用符合该章节的中性学术写法。"

If the current draft's style status is unsettled and materially affects
substantive rewriting (for example, the draft may be AI-generated or rough),
ask once: "当前初稿只作为科学内容和术语底稿（改用目标期刊范文/中性学术写法），还是同时把当前初稿的语体句式作为风格基准保留？"
If an older draft would materially change the result and its expression role is
unstated, ask once: "旧稿只用于保持术语和内容连续性，还是也参考它的表达方式？"
When the choice would not materially affect the result, proceed directly.

## Final acceptance gate

Before delivery, check in this order:

1. **Meaning** — numbers, terminology, citations, modality, causal force,
   scope, and accepted scientific decisions are preserved.
2. **Continuity** — fit the surrounding manuscript and keep superseded terms or
   mechanisms out of the current text.
3. **Genre** — the result remains appropriate for the section, venue, and
   language; academic prose is not made casual to create "personality".
4. **Source separation** — keep distinctive source wording, source-specific
   facts, mechanisms, limitations, novelty claims, and recognizable structures
   with their source unless the author authorizes transfer.
5. **Scientific progress** — each paragraph develops the section's question
   through needed evidence, inference, comparison, boundaries, or synthesis.
   Orientation and recaps must help the reader follow that argument; a new
   scientific finding or a uniform paragraph pattern is not required.
6. **Naturalness** — repair mechanical repetition, empty framing, and generic
   elevation while preserving fluent academic expression and scientific meaning.

If the checks conflict, semantic fidelity, scientific integrity, and manuscript
continuity outrank style preferences.
