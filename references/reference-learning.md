# Reference learning

Use this reference when the author supplies a paper, excerpt, DOI, citation, or
reading note and wants it read, cited, compared, or learned from.

## Identify the requested role

A reference may serve as:

- verified factual or background support;
- support for a manuscript statement;
- terminology or a conceptual definition;
- a reasoning model showing how evidence becomes an interpretation;
- a style sample for information density, rhythm, directness, qualification, or
  paragraph movement;
- an interpretive aid or competing framework;
- an explicit teaching example for structural mapping.

Assign the reference the narrowest role that the request states or clearly
implies. When several roles would materially change the output, ask one focused
question; otherwise keep the analysis to that role.

## Prioritize the style source explicitly

For new drafting and substantive rewriting, do **not** silently assume the
current draft is an approved human-written style anchor—many drafts start as
AI-generated or rough text. Give the author a clear choice when the draft's
style role is unsettled and would change the result:

- **Treat the current draft as content-only** (default recommendation when the
  draft looks AI-generated or the author supplies style benchmarks): preserve the
  draft's facts, numbers, and terminology, but discard its phrasing in favor of
  the selected reference profile (`STYLE-PROFILE.md`) or neutral academic prose.
- **Treat the current draft as an approved style anchor**: preserve its existing
  voice while applying only targeted terminology or reasoning improvements.

For a local edit where surrounding prose is already author-approved, local
continuity remains primary unless the author requests a style shift. When style
provenance is uncertain, follow the author's explicit choice; in its absence,
keep unapproved sources outside the style anchor and describe that choice in
ordinary language.

For the task-specific priority matrix, the older-draft question and defaults,
reference selection, transferable features, author disclosure, and final
acceptance checks, load [style-source-contract.md](style-source-contract.md) and
treat it as an internal decision record rather than user-facing process
terminology.

## Screen a large reference library for style candidates

When the author has a large Zotero or local literature library and asks for help
picking style benchmarks, propose 3–5 candidates rather than selecting silently:

1. **Pre-filter by metadata first** (avoid reading dozens of full PDFs): match
   article type, language, availability of full text for the target section,
   peer/target venue, and methodological paradigm; prefer pre-2022 or
   author-starred papers and rank the author's own published papers first.
2. **Inspect only the matching section** of the 5–10 filtered candidates and
   present 3–5 options with concrete reasons (e.g., transition sparsity, low
   dash/parenthetical clutter, evidence-to-claim pacing) plus any genre caveat.
3. **Let the author decide** which 1–3 benchmarks to adopt (or whether to use
   an approved section of the current manuscript or no external reference), and
   record the choice in `MANUSCRIPT-CONTEXT.md` (or a reusable `STYLE-PROFILE.md`).
4. **Keep content citations and style benchmarks separate**: adopting a paper
   as a style benchmark does not authorize citing it in the manuscript. Run
   `scripts/manuscript_lint.py --style-audit --ref <path> --ref-section <Section>`
   to compare connector, Tier-2 lexical, sentence-length, punctuation-density,
   and hedging rates against the selected section texts rather than diluting the
   signal across unrelated sections.

## Build a controlled style profile and extract contrastively

When the author wants a reusable benchmark across sessions or papers (for a
target journal, section, or their own published voice), create a controlled
`STYLE-PROFILE.md` lazily rather than starting from scratch every session:

1. **Generate the quantitative baseline and format snapshot first** with
   `scripts/manuscript_lint.py profile <refs...> --section <Section> --out STYLE-PROFILE.md`
   (adding `--target <draft>` when the author provides a draft, `--guide <guide>`
   when an official Guide for Authors file is available, and `--write-config
   .manuscript_lint.json` when generating a project lint config). This extracts
   both prose baselines (sentence length, punctuation, hedging, connectors) and
   full-paper format/structure snapshots (section layout, caption and
   table-footnote conventions, display/citation formatting, spelling, and
   declarations) without importing any facts.
2. **Use function-paired comparison.** Locate a draft paragraph and a
   reference paragraph that perform the same task, such as comparing groups
   under a shared condition or moving from observation to interpretation.
   Record the two locations, shared task, evidence each reader needs, and
   the sentence-boundary decision. Split a long sentence when the second
   inference introduces a new scale, premise, or level of certainty that
   needs its own explanation. Keep both sides of a contrast in one sentence
   when separating them would obscure the shared denominator or condition.
   If no matching passage is available, mark the pair as unavailable.
3. **Fill qualitative tendencies at an abstract level** inside the profile:
   paragraph opening behavior, inferential granularity, literature timing,
   hedging calibration, and paragraph closure. Keep source-specific facts,
   mechanisms, limitations, novelty claims, and recognizable sentence skeletons
   strictly outside the profile.
4. **Distill preferences from author revision diffs**: when the author edits an
   AI-assisted draft into an accepted final version (or supplies `before` and
   `after` files), run `scripts/manuscript_lint.py compare <before> <after>` to
   inspect the `Style & Preference Deltas` summary (removed connectors/markers,
   unpacked parentheticals, dash cuts, modality shifts, and sentence-length
   direction). Record who made the edit and whether the author approved this
   instance or explicitly wants the choice reused. AI-assisted and unattributed
   diffs support observations about this revision. Promote a tendency into a
   durable profile or configuration only after the author confirms its scope
   for future work.

## Extract venue format, structure, and guide rules

Reference learning runs on two tracks: **Track A (prose & reasoning)** governs
body expression, while **Track B (venue format & structure)** governs how the
manuscript's non-body containers are built—macro section architecture (merged
`Results and discussion` vs. separate sections, standalone `Conclusions`,
post-References `Methods` / `Online Methods`, Arabic vs. IEEE Roman/lettered
headings, and Chinese spaced/numeral headings), abstract and main-text length
limits (word count for English, CJK char count for Chinese), figure/table/equation
callouts (`Fig.` / `Figure` / `图 N`, `(a)` / `(A)`, `Eq.` / `式 (N)`), caption
phrasing and abbreviation placement, table-footnote markers (`^{a}`, `*`,
`Note:`, `注：`), citation format, US/UK spelling, and required declarations or
deliverables (`CRediT`, competing interests, data availability, ethics, `TOC
graphic` / graphical abstract).

Apply this priority order when learning format rules:

1. **Official Guide for Authors or author/advisor submission template controls
   delivery layout and hard limits** (single vs. double column, line spacing,
   where figures and tables sit, blind review, abstract/Highlights limits, and
   mandatory declarations). Never copy published PDF typesetting layout over a
   submission guide's manuscript-delivery rules.
2. **1–3 recent target-venue benchmark papers supply text-level micro-conventions**
   where the guide is silent (e.g., whether Results and Discussion merge,
   caption opening style, inline abbreviation keys, or `Fig.` vs. `Figure`).
3. **Retrieve an official guide only with author request/authorization**: check
   local files first; when asked to look up a journal's official Guide for
   Authors online, save a dated local snapshot with its exact source URL and
   mark unverified items explicitly. If publisher pages are gated by anti-bot
   checks or login walls, stop and report the block rather than bypassing it;
   ask the author to copy/save the guide locally or rely on confirmed benchmark
   conventions while marking unretrieved rules open.

## Separate access from manuscript use

Supplying a reference authorizes inspection. Citation, comparison, analogy,
contrast, rebuttal, qualification, or contextualization enters the manuscript
when the request assigns that role or the author accepts the proposed
relationship.

The editor may identify a potentially useful relationship. Before adding a new
relationship to manuscript-ready prose, tell the author what the proposed
relationship is, why the objects and conditions are scientifically comparable,
and how it would change the framing or interpretation. Commit it after the
author accepts it. If the author has explicitly requested literature
integration or comparison, select valid relationships within that scope without
seeking approval for every citation. Direct support for an already settled
manuscript statement may likewise be added when citation work is authorized.

## Keep source and author science separate

The reference's observations, mechanisms, limitations, and conclusions remain
the reference authors' content. The manuscript author's facts, evidence,
interpretation, scope, and terminology remain controlling.

Transfer only what the requested role permits. A style or reasoning model may
inform:

- how quickly a paragraph reaches its scientific point;
- how much inference is made explicit;
- how evidence types are combined;
- when literature enters;
- how claim strength matches support;
- how a paragraph closes or moves to the next question.

Keep source-specific facts, mechanisms, conditions, limitations, novelty claims,
distinctive wording, sentence count, connector placement, cadence, and
recognizable structural skeletons with the source. Transfer only the abstract
tendency authorized by the requested role.

## Use the source faithfully

For factual or citation use, inspect enough of the source to verify the exact
claim and its scope. For reasoning or style learning, first identify the
transferable tendency, then rebuild the author's own material around its own
scientific relationships. If the author's existing organization is more
scientifically natural, preserve it.

Several references need not be averaged into one generic voice. Give each only
the function it genuinely serves—for example, one for Results compression and
another for Discussion reasoning.

## Structural mapping is exceptional

Use sentence- or clause-level mapping for a side-by-side analysis, teaching
exercise, or structure-mapped draft. Keep the map separate from manuscript-ready
prose; retain the useful reasoning features in original language and an
author-appropriate organization.

## Scientific choices remain visible

A reference can suggest a mechanism or framework without authorizing its
adoption. A choice that would change the manuscript's mechanism, causal claim,
evidence role, research gap, novelty, scope, or conclusion follows the
entrypoint's author-control rules: propose it with its consequences and commit
it only after the author accepts.
