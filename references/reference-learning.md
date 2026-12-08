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
   `scripts/manuscript_lint.py --style-audit --ref <papers-or-baseline.json> --ref-section <Section>`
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
3. **Fill qualitative tendencies and venue evidence threshold at an abstract
   level**: record opening altitude, evidence-to-claim stride, literature timing,
   what orthogonal evidence licenses causal/mechanistic verbs in this venue, and
   paragraph closure. Also harvest domain-standard terminology and preferred
   units into `MANUSCRIPT-CONTEXT.md` (and mirror protected terms/units into
   `.manuscript_lint.json` `ignore` / `unit_variants` to reduce false-positive
   recurrence warnings). Keep source-specific facts, mechanisms, limitations,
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
2. **Use 1–3 recent target-venue benchmark papers for text-level micro-conventions**
   where the guide is silent (e.g., whether Results and Discussion merge,
   post-References Methods, caption opening style, inline abbreviation keys,
   table-note markers, `Fig.` vs. `Figure`, or supplementary/appendix callout
   prefixes such as `Table S1` vs. `Supplementary Table 1` vs. `Extended Data`
   vs. `Appendix A` vs. `附表1`). Keep Track B format extraction
   limited to target-venue papers—do not pool peer-venue PDFs into Track B
   conventions, or label cross-venue benchmarks as Track A prose-only. Separate
   benchmark-observed conventions strictly from agent-added extras: default to
   what the guide and exemplars actually contain, and never bundle extra
   structural, explanatory, or decorative elements (such as standalone cover
   pages, prose overviews, running headers, shading, or extended footnotes)
   under the label of venue convention—omit them by default or present them
   explicitly as optional additions for the author.
3. **Retrieve an official guide online only with author authorization**: check
   local files first; when asked to look up a journal's official guide online,
   save a dated local snapshot with its exact source URL and mark unverified
   items explicitly. If publisher pages are gated by anti-bot checks or login
   walls, stop and report the block rather than bypassing it; ask the author to
   save the guide locally or rely on confirmed benchmark conventions while
   marking unretrieved rules open.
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
