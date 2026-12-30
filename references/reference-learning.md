# Reference learning

Use this reference when learning from, citing or comparing papers, or when
the wording of a technical concept needs checking during writing or review.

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

## Learn and reuse technical language in context

When learning how comparable papers express the science, pick out the terms
and recurring word combinations the manuscript will need. Apply the same
check when a term is questioned or a new combination is hard to interpret.
A terminology check alone needs no venue profile or change of style anchor.

1. **Recover the concept.** Start with the author's current usage, relevant
   project decisions and the definition, method, equation or table behind the
   passage. Treat wording offered for checking in a comment as a candidate.
   State in ordinary words what the term must denote. For a class,
   identify what is grouped and by which criterion. For a fraction, identify
   the numerator and denominator.
2. **Inspect usage.** Reuse relevant entries from the manuscript context.
   For an unsettled choice, return to comparable papers already studied for
   the project or supplied for this task. Inspect the definition or method
   alongside a sentence using the term. Keep a pointer to the passage. Prefer
   a match in object, method and scale over a journal match. Notice which
   words form the stable term, which modifiers belong to this study, and
   which verbs or prepositions express the relation. For translation, look
   for the same concept in the target language. Check the full combination
   even when each component is familiar.
3. **Decide what transfers.** Preserve established names and author-defined
   constructs. Identify new study-specific labels as such and define them
   where needed. Rebuild the sentence around the present study's facts.
   When the words are sound but their relationship is obscure, express the
   relationship with a verb or clause. Keep distinct definitions separate
   even when papers use the same label. Flag conflicts with an author decision
   before changing its meaning.
4. **Use the result again.** For recurring choices follow the canonical
   terminology guidance in [manuscript-context.md](manuscript-context.md).
   Reuse the term where the definition still matches. In a terminology audit,
   check first use and later occurrences across the requested scope, including
   captions, tables and supplements when supplied. Report material exceptions
   with locations, the basis for the judgment and any limits on coverage.

For example, suppose a reference groups **particles by size** and calls the
groups “size classes.” For the same operation, “particles in the smallest
size class” can name a group directly. If the manuscript groups **samples by
median particle size**, “samples were grouped by median particle size” makes
both the unit and the criterion clear. Calling them “particle size classes”
could lead readers to think individual particles were classified.

One occurrence establishes usage in that passage. Frequency, search snippets
and style profiles cannot establish equivalence or field consensus. If usage
is unverified, retain clear supported wording or describe the concept directly.
Flag the gap when verification was requested or the choice affects meaning.
Keep local polishing local. Follow the existing retrieval rules in
[SKILL.md](../SKILL.md) for requested searches or consequential literature gaps.
Ordinary terminology alone needs no new citation. Borrowing a definition,
method or classification requires a separate check of attribution and support.

## Prioritize the style source explicitly

Never silently assume an AI-generated or rough draft is an approved style
anchor. For the `content-only` vs. `approved-anchor` choice, task-by-task style
priority matrix, older-draft defaults, disclosure wording, and final acceptance
gate, follow [style-source-contract.md](style-source-contract.md).

## Separate lifecycles so long-term memory does not lock writing

Do not combine venue mandates, paper-specific state, and personal cross-paper
voice into one monolithic file:

| Artifact | Lifecycle | What belongs here | What stays out |
|---|---|---|---|
| `VENUE-PROFILE.md` | **Target venue** (reuse across papers for the same journal; replace as one file on resubmission; compatible with `scientific-peer-reviewer` venue profiles) | Hard venue contract, venue evidence threshold, and independent per-section writing baselines (`Introduction`, `Methods`, `Results`, `Discussion`, `Abstract`) with per-paper dispersion and function-paired notes | Paper-specific facts/terms, citation authorization, and cross-paper personal voice rules |
| `MANUSCRIPT-CONTEXT.md` | **Single manuscript** | Working/accepted science state, `draft-style-role`, canonical terminology & preferred units (including terms harvested from domain benchmarks), and optional verified source ledger | Reusable venue rules and unrelated papers' phrasing |
| `.manuscript_lint.json` (+ optional `.manuscript_lint.baseline.json`) | **Fast machine checks** | Deterministic mechanical rules (`max_abstract_words` for EN words or ZH chars, `no_em_dash`, `ignore` whitelist, `unit_variants`, `forbid`) and optional cached `ref_baseline` JSON | Raw PDF paths that would re-parse on every edit, or a single hardcoded `ref_section` |
| `AUTHOR-VOICE.md` (optional) | **Cross-paper author** (create only if the author confirms durable habits; keep <= ~10 rules) | Scoped personal preferences tagged by language and genre (e.g., `[EN/Research]`, `[ZH/Thesis]`), covering prose rhythm, explanation/footnote restraint, presentation minimalism, and non-defensive framing, each with provenance and per-paper override/retirement | Unconfirmed AI-edit diffs, collaborator-only edits, or venue-specific formatting |

## Screen a large reference library for style candidates

### Prefer the local Reference Atlas before re-opening raw PDFs (optional)

When `~/.scientific-project-viewer/references-v1/` (or `scientific-reference-atlas`)
is available on this machine and the author asks how published papers draw a
figure type or whether a target journal writes a section a certain way:

1. **Query the atlas first** instead of repeatedly opening 10+ raw PDFs page by
   page: run `query-venue`, `query-text --venue ... --section ...`, or
   `query-figures --family ... --sheet ...` via `scientific-reference-atlas`.
2. **Ingest new references once**: if the supplied public reference/benchmark
   PDFs are not yet in `references-v1`, run `ingest` once (pass `--local-only`
   for any unpublished or confidential PDF) and reuse the extracted section text
   and figure PNGs in all subsequent turns.
3. **Write back verified findings**: after inspecting a figure closely or
   confirming a journal convention, persist concise observations via
   `annotate-figure` or `save-venue-note` while keeping project-specific
   manuscript choices in `MANUSCRIPT-CONTEXT.md` / `VENUE-PROFILE.md`.
4. **Stay optional and honest**: if the atlas is absent or a paper has
   `low_text_pages` (scanned PDF), fall back to reading the specific original
   pages directly and report coverage limits transparently.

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
   record the active choice in `MANUSCRIPT-CONTEXT.md` (and venue/section
   baselines in `VENUE-PROFILE.md`).
4. **Keep content citations and style benchmarks separate**: adopting a paper
   as a style benchmark does not authorize citing it in the manuscript. Run
   `scripts/manuscript_lint.py <target-manuscript> --style-audit --ref <papers-or-baseline.json> --ref-section <Section>`
   to inspect connector, Tier-2 lexical, sentence-length, and punctuation-density
   drift strictly within the matching section (never pass `VENUE-PROFILE.md` or
   `STYLE-PROFILE.md` to `--ref`).

## Build a controlled venue profile and extract contrastively

When the author wants a reusable venue and section benchmark across sessions or
papers, create or incrementally update `VENUE-PROFILE.md` lazily:

1. **Generate or update the target section baseline non-destructively** with
   `scripts/manuscript_lint.py profile <refs...> --section <Section> --out VENUE-PROFILE.md`
   (adding `--venue`, `--article-type`, `--target <draft> --target-role <content-only|approved-anchor>`,
   `--write-config .manuscript_lint.json`, and optionally `--write-baseline .manuscript_lint.baseline.json`).
   Re-running `profile` for a new section updates only that section's block and
   the venue format snapshot while preserving other sections and manual notes
   (use `--force` only for a clean reset). Inspect **per-paper dispersion** (each
   benchmark paper and min–max range) rather than treating a pooled mean as a
   quota; treat hedging and assertive verb rates as informational evidence-strength
   indicators, never as style targets.
2. **Use function-paired comparison** inside that section's notes block. Locate
   a draft paragraph and a reference paragraph that perform the same task, such
   as comparing groups under a shared condition or moving from observation to
   interpretation. Record locations, shared task, evidence each reader needs,
   and the sentence-boundary decision (split when a second inference introduces
   a new scale, premise, or certainty level; keep together when separating sides
   obscures a shared denominator or condition). Mark unavailable when no match
   exists.
   Check each source's actual first and last passage against the original.
   Chinese 摘要 and English Abstract are distinct. Inspect keyword boundaries,
   page turns, missing subheadings, joined words, bibliography spill and figure
   interruptions before trusting counts. Profile joint Results and Discussion
   by the joint heading. Do not use it twice as separate evidence. Compare
   per-paper contributions and state when only one usable source remains.
   Rebuild stale cache sections from their original sources. Offline snapshots
   cannot establish source freshness. Never use a frequency as a quota.

3. **Fill qualitative tendencies and venue evidence threshold at an abstract
   level**: record opening altitude, evidence-to-claim stride, literature timing,
   what orthogonal evidence licenses causal/mechanistic verbs in this venue, and
   paragraph closure. Apply the terminology check above to relevant terms and
   units. Keep source-specific facts, mechanisms, limitations,
   novelty claims, and distinctive wording strictly outside `VENUE-PROFILE.md`.
4. **Distill revision diffs conservatively**: when comparing author-edited
   versions with `scripts/manuscript_lint.py compare <before> <after>`, treat
   `Style & Preference Deltas` as local observations first and record editor
   provenance (author vs. collaborator vs. AI-assisted). Never auto-promote
   AI-assisted or single-reviewer-driven diffs. Promote a preference into
   optional `AUTHOR-VOICE.md` (with language/genre tag such as `[EN/Research]`)
   or `.manuscript_lint.json` only after explicit author confirmation of future
   scope; any single manuscript may override or retire an entry.

## Extract venue format, structure, and guide rules

When a venue is first studied from web instructions or PDFs, a submission template is supplied,
or an actual display or layout is being prepared, use
[layout-learning.md](layout-learning.md) now. Capture visual decisions during
initial learning, before any complaint about the output. A text-only excerpt
or prose baseline cannot answer a question about the printed page.

Reference learning feeds multiple modules across two tracks: **Track A (prose,
argument, and evidence threshold)** informs section drafting and claim
calibration (`introduction.md`, `methods.md`, `results.md`, `discussion.md`,
`synthesis.md`, `scientific-integrity.md`), while **Track B (venue format &
submission contract)** governs non-body containers (`results.md` captions/table
notes, `supplementary.md` supplementary/appendix tiering, callout prefixes, and
carriers, `synthesis.md` limits/Highlights, `continuity-and-consistency.md`
blinding/declarations/callouts, and `.manuscript_lint.json` hard checks).

Apply this priority order when learning format rules:

1. **Read official Guides for Authors directly with the author first**: an
   official Guide or submission template controls delivery layout and hard limits
   (columns, line numbers, figure placement, blinding, abstract/main-text/
   Highlights limits, required declarations). Have the agent read the local guide
   directly and summarize structured rules into `VENUE-PROFILE.md` for author
   confirmation; treat `manuscript_lint.py profile --guide` only as a quick
   pre-scan for common numeric/declaration markers, never as a complete parser.
   Never copy published PDF typesetting layout over a submission guide's
   manuscript-delivery rules.
2. **Select comparable target-venue examples by the object and question**
   where the guide is silent (e.g., whether Results and Discussion merge,
   post-References Methods, caption opening style, inline abbreviation keys,
   table-note markers, `Fig.` vs. `Figure`, or supplementary/appendix callout
   prefixes such as `Table S1` vs. `Supplementary Table 1` vs. `Extended Data`
   vs. `Appendix A` vs. `附表1`). Keep Track B format extraction
   limited to target-venue papers—do not pool peer-venue PDFs into Track B
   conventions, or label cross-venue benchmarks as Track A prose-only. Keep
   observed venue requirements distinct from optional editorial additions (such
   as cover pages, `Contents` lists, running headers, or extra formatting):
   record what the guide and exemplars actually require, and present optional
   additions transparently rather than labeling them as venue rules.
3. **Retrieve an official guide online only with author authorization**: check
   local files first; when asked to look up a journal's official guide online,
   save a dated local snapshot with its exact source URL and mark unverified
   items explicitly. If publisher pages are gated by anti-bot checks or login
   walls, stop and report the block rather than bypassing it; ask the author to
   save the guide locally or rely on confirmed benchmark conventions while
   marking unretrieved rules open. Record inspected website sections in the
   [journal guide](layout-learning.md#project-viewer-journal-guide) with their
   direct links and access dates. No PDF conversion is needed.
4. **Resubmission venue switch (3 steps)**: when moving a manuscript to a new
   journal, (a) replace `VENUE-PROFILE.md` with the new target venue's contract
   and section baselines, (b) update venue-specific keys (`max_abstract_words`,
   `no_em_dash`, `ref_baseline`) in `.manuscript_lint.json` while keeping
   paper-specific `forbid` and `ignore` lists intact, and (c) rebuild
   `.manuscript_lint.baseline.json` with `--force` so no stale venue baseline
   carries over. `MANUSCRIPT-CONTEXT.md` and `AUTHOR-VOICE.md` stay intact.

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
- how much inference is made explicit and the stride from observation to claim;
- how evidence types are combined and what evidence licenses causal verbs;
- when literature enters and how competing explanations or limits are placed;
- abstract disciplinary argumentative moves and paragraph rhythm;
- how a paragraph closes or moves to the next question.

Keep source-specific facts, mechanisms, conditions, limitations, novelty claims,
distinctive wording, verbatim phrasings, and recognizable whole-paragraph
skeletons with the source. Do not over-restrict conventional disciplinary moves
or standard scholarly transitions into sterile statistical mimicry—learn the
abstract argumentative pattern, then rebuild the author's own material around
its own scientific relationships.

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

A reference can suggest a mechanism, framework, gap, or scope shift without
authorizing its adoption. Any such change follows `SKILL.md`'s author-control
rules: propose it with consequences and commit only after author acceptance.
