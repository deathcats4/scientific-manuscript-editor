# Learn and reuse page, figure and table details

Use for initial venue learning, a supplied template, figure and table design,
captions, document formatting and export. A small correction needs only its
own evidence and affected neighbors. Keep this work out of unrelated prose edits.

## Start with the object the author will see

Recover the delivery stage (review copy, initial submission, revision, proofs
or final publication), venue, article type, language and actual carrier.
Read the relevant verified rows in the project’s `VENUE-PROFILE.md` and,
if present, its dedicated `LAYOUT-PROFILE.md`. Check current author decisions,
project instructions, approved examples and applicable `AUTHOR-VOICE.md`
entries. Do this before choosing a default, producing a display or configuring
an exporter. Give the same choices and page references to any delegated
production tool. A new chapter or session is no reason to relearn settled items.

Separate these sources and keep the scope of each visible:

- **Submission requirement.** Check the actual current guide, template or
  upload instructions for this article type and stage. Record section, date
  or version and what is mandatory, optional or conditional. A portal summary
  with an unresolved item leaves it open. Use the retrieval permissions in
  [reference learning](reference-learning.md).
- **Example.** Identify whether each PDF is an author manuscript, accepted
  manuscript, proof or typeset article. Establish what the page actually shows.
  A journal article in the right field may be the wrong example for submission
  layout. An old export shell or a colleague's caption list has narrower use
  than an official template. Inspect the file before assigning authority.
- **Author choice.** Preserve the author's current instruction, object,
  reason and exception. A concern or question triggers inspection. A specific
  correction governs that scope. Retain a chosen feature even if the author
  rejects another feature of the same example. An approved working manuscript
  can differ from publication typography. Surface any real conflict with a
  mandatory requirement and distinguish the affected output versions.

## Project Viewer journal guide

Read the relevant rows of an existing `VENUE-FORMAT.md` before writing or
exporting. Check the source clause and stage. An example of where to put a
note does not require every table to have one. Keep the author’s choice,
an explicit requirement and an inference from a sample distinguishable.
Flag conflicts with older records. A revision checklist alone does not settle
initial submission anonymity or authorize sending files.

At initial venue setup, once the target and source are available and project
records are authorized, create or update `VENUE-FORMAT.md` at project root.
Do this before drafting, even without a manuscript or export. The Viewer’s
top-level **期刊格式** tab (`#venue`) displays this guide. Start with the
front page and abstract, then group requirements in reading order under
short level-three headings. State the journal’s actual instructions, clearly
label examples, and link each row to the most useful page first. Keep draft
problems and recommendations out of these three columns. Preserve existing
verified material. Omit the 指南 line if a local PDF is unavailable and label
the inspected source in 版本. Do not invent missing requirements.

If there is no PDF, use the same guide. When asked to look up a venue
or otherwise authorized to retrieve its guidance, inspect the journal's
or publisher's official author instructions, including linked figure,
table, reference and article-type pages. Verify journal, article type,
stage and section directly. For each web row put the exact public URL,
heading and access date in 出处, e.g.
`https://example.org/authors · Figures · 2026-12-28`. Save a short local
summary in 期刊要求. Do not put session or access tokens in URLs. The
Viewer does not fetch or monitor the site. Recheck before submission.

Free-text sources also work, e.g. `编辑部通知 · 日期` or
`样刊观察 · article, figure or page`. Identify sample-only conventions
as examples in the rule itself. Keep unresolved items open if no guide
can be verified. Never import another journal's limits or panel-order
rules. Use `-` for an unknown source. Only run the PDF cache helper when
a local PDF actually supplies pages.

```md
<!-- VENUE-FORMAT:START -->
- 期刊：Example
- 版本：2025 author guide
- 范围：initial submission
- 指南：guide.pdf <sha256>

### 首页与摘要

| 项目 | 出处 | 期刊要求 |
| --- | --- | --- |
| 作者单位 | 2 · 附例 | 附例按作者序号列出单位。 |
<!-- VENUE-FORMAT:END -->
```

### Optional manuscript comparison

Only when comparing a specific draft, extend the same block with the
edition, file references and four extra columns. Keep headings and row
order. The resulting observations appear separately in **稿件对照**
(`#venue-compare`). Replace placeholders.

```md
<!-- VENUE-FORMAT:START -->
- 期刊：Example
- 版本：2025 author guide
- 范围：revision
- 核对稿：v03
- 指南：guide.pdf <sha256>
- 主稿：draft_v03.md <sha256>
- 排版稿：draft_v03.docx <sha256>
- 成品：proof.pdf <sha256>

| 核对项 | 出处 | 期刊要求 | 执行口径 | 成品记录 | 状态 | 成品页 |
| --- | --- | --- | --- | --- | --- | --- |
| 图题 | 2@20-35,3 · 附例 | 附例图题在下 | 保持题图同页 | 仅核图1位置 | 已核对 | 4 |
<!-- VENUE-FORMAT:END -->
```

Use project-relative paths with forward slashes and each file's actual
lowercase SHA-256. Omit absent file lines and mark unavailable checks
待核对. Omit 排版稿 unless a separate Word export was checked. Keep one
item per row. Use 1-based PDF pages separated by commas, or a dash when
unavailable. Optionally specify a vertical band in percent from the top
as shown, after visual inspection. Use 有差异 for a located mismatch,
已核对 only within a named verified scope, 按条件 for conditional rules,
and 待核对 for missing or ambiguous evidence. Flag example-only differences
explicitly. Preserve exact units and uncertain source values.

On an authorized export compare the affected objects again. Reset unverified
rows before changing the edition and hashes. Never refresh fingerprints
alone to carry forward a pass. With the Viewer available, trusted PDFs and
Poppler, generate local previews using the Viewer repository’s
`python scripts/venue_format.py --root "<project>"`. This caches selected
pages in the user's home outside the manuscript project. Confirm the live
display when available. Without the Viewer the Markdown comparison still
works. Keep this separate from personal preferences and sample statistics.

## Inspect while the materials are already open

When `~/.scientific-project-viewer/references-v1/` (built by
`scientific-reference-atlas`) already holds the target venue's ingested
benchmark papers, query `query-figures --family ... --sheet ...` and
`query-venue` first rather than re-opening every raw PDF from scratch. Inspect
the 3x3 contact sheet to select 1–3 comparable figures, open only those full
PNGs (or the exact original PDF page when print-layout context is needed), and
write durable visual design observations back with `annotate-figure` /
`save-venue-note`.

At the first venue study, inventory the supplied examples and upcoming objects.
Inspect comparable instances of each needed kind, including less prominent
material such as equations, a continued table, map credits and supplementary
notes when present. Read full original pages and neighbors at a usable zoom.
Check actual figure pixels, not just a caption. For Word, inspect paragraph
and character styles, section settings, table properties and direct overrides,
then render representative pages. For LaTeX, inspect the class, example,
caption settings, floats, bibliography style and compiled pages when available.
Do not run untrusted document macros. Use the applicable document or PDF tool.

The normal `scripts/manuscript_lint.py profile` run locates candidate pages in
supplied PDF and Word sources. Pass a real template separately with
`--template`. Exclude it from example directories. When a library mixes venues
or stages, select the matching files explicitly and keep practice papers separate.
Use these examples from the skill directory with actual project paths:

```text
python scripts/manuscript_lint.py profile article.pdf --template form.dotx --venue "Journal" --out VENUE-PROFILE.md
python scripts/manuscript_lint.py profile --layout-only article.pdf --venue "Journal" --out LAYOUT-PROFILE.md
python scripts/manuscript_lint.py profile --layout-only --template form.docx --target delivery.docx --json
python scripts/manuscript_lint.py profile --layout-only delivery.pdf --json
```

Use the dedicated file for a layout-only project or an established profile
that should stay intact. Use one primary home for verified decisions. Keep
layout-only inputs to individual PDF, DOCX or DOTX files. The Word comparison
flags direct differences in declared properties. Check inheritance, theme
fonts and visible output before concluding they matter. PDF coordinates,
possible margin numbers, font runs, raster placement and effective resolution
are leads. A figure may have multiple image tiles or only vector paths.
One label may be both a text reference and a caption. Inspect each candidate
before counting. Extracted font dimensions are approximate, especially in OCR
layers. A scanned page, garbled text, missing marker or failed extraction means
unknown until the page is seen. Do not count a note without locating its table.

## What to record

Choose the relevant details below. When the author points out an unlisted
detail, add it at the same specificity. Capture values and relationships the
next editor can use. “Standard”, “consistent” and “like the journal” do not
tell another editor where to put anything.

| Object | Observe and check at the intended output size |
| --- | --- |
| Page and running text | Paper size, orientation and section changes, margins and gutter, columns and gap, header and footer offsets, running head, page number position and start, line-number continuity and exclusions, font by script, line spacing mode, first-line and hanging indents, paragraph spacing, alignment and page-break behavior. |
| Front matter | Order, location, typography and separators of title, translations, author marks, affiliations, correspondence, footnotes, author biographies, funding, article identifiers, abstracts, keyword label and delimiters. Check hidden vs separate identity information and which items belong only to production. |
| Headings and notation | Actual heading depth, unnumbered opening, numbering and punctuation, case, weight, indentation, space before/after and run-in headings. Inspect symbols, sub/superscripts, italics, minus vs range, significant digits, unit separators, equation alignment, numbering and cross-references. |
| All figures | Width and height in the final column, panel arrangement and reading order, gutters, figure-letter case, brackets, position and contrast. Record line weights, marker size, font family and minimum legible type, color mapping, background, legend position, frame, shared keys and unit labels. Check at final size, separately from source dimensions. |
| Graphs and profiles | Separate scatterplots, profiles, maps and schematics. Inspect frame sides, tick direction and end ticks, axis side and shared limits, grids, raw series, uncertainty, fit and reference lines, labels, coefficients and the evidence each encodes. Check whether a boundary applies to all panels. Retain a line needed to interpret a result. Do not add a fit because a sample shows one. |
| Images and maps | Object and condition per panel, exposure and scale-bar readability, arrow and label conventions, inset and legend order, orientation, symbol definitions and source attribution. Distinguish a feature requiring identification from one evident without overlay. Check cross-panel color and symbol meaning. |
| Captions | Distinguish on-image lettering, prose callouts and legend keys. Record exact stack order of image, key, panel descriptions, title in each language, source and notes. Check label punctuation and spacing, hanging indent, case, translation scope and how other panels are grouped. Test a short and a wrapping caption. |
| Tables | Title and translation above/below, number and punctuation, rule placement and thickness, vertical lines, column spans, repeated header tiers, row units and precision, alignment, range vs mean, sample count location, note markers and explanatory content. Check continuation labels, repeated headings, row splitting, landscape sections and how supplementary tables differ. |
| End matter and submission files | Acknowledgements, funding, declarations, author roles, data availability, appendices and references in actual order. Check bibliography hanging indent, author truncation, year and DOI punctuation, dual-language records, supplement numbering, separate captions, highlights and other upload files. |

## Preserve the decision, then use it

During authorized project work write the findings inside `LAYOUT-NOTES`
or the existing equivalent. Keep machine locator lines separate. For each
useful choice capture the object and context, evidence location (file, PDF
page and label or template style), observation with units, chosen action,
exception and a concrete output check. Track eligible objects **and** papers
contributing them. Report absences only on inspected pages where the feature
could have appeared. Separate conflicting patterns by kind, era or stage.
If there is no example of a continued table, do not guess its convention.
Preserve multiple reasonable choices when they perform different functions.
Keep notes local, omit manuscript content and source-specific results.

For example, an author accepts an unboxed legend but declines a closed frame
on the same plot. Record both choices independently. For a new chart of the
same kind, reuse the legend treatment and the approved axis sides, then check
the rendered chart. A map frame is a separate decision. If a caption repeats
numbers, retain those needed to decode symbols, scale or conditions and leave
the others with the evidence. If headings define all cells unambiguously, an
optional note may be unnecessary. A coded exception still needs a definition.

On feedback update the affected entry in place, including which older
choice it supersedes. Leave unrelated entries intact. Distinguish the
author's own choice from an agent's suggestion, silence or a one-off
workaround. Keep project choices local. Reuse across projects only within
confirmed scope. Do not write records during read-only work. When a venue,
template or delivery stage changes, revalidate affected entries against the
new source and exclude obsolete ones from active instructions.

Before handoff, reopen the exported file. Inspect representative rendered
pages plus every affected boundary, including first and last rows, floats,
long captions, section transitions and end matter. Compare against the
selected rows. Verify that notes remain attached, references resolve, digits
and labels remain legible and no required condition or unit was lost. Repair
within scope, render again and recheck. Keep the working record compact.
Report material differences and unavailable visual checks, without a routine
checklist in the author's reply.

## Final submission-package hygiene gate

Before uploading an assembled submission folder or source archive (`.zip`/`.tar.gz`),
run the multi-format gate directly on the final upload files rather than only on
working drafts:

```text
python scripts/manuscript_lint.py --submission-pack <submission_dir_or_archive> --fail-on-placeholders --require-section "generative ai declaration"
```

Verify five concrete boundaries on the actual deliverables:

1. **Word, ODT & RTF deliverables**: remove document protection/read-only locks
   (`w:documentProtection`), unaccepted tracked changes (`<w:ins>`/`<w:del>`),
   enabled Track Changes mode, comments, macro-enabled `.docm` wrappers,
   external unembedded image links, 0-byte media, local `file:///` links,
   default `python-docx` placeholder properties, and author/organization
   metadata under `--double-blind`.
2. **LaTeX source bundles (`.tex`, `.bib`/`.bbl`, `.zip`/`.tar.gz`)**: verify
   `\label`/`\ref` integrity per document tree, no absolute local paths, no
   missing `\input`/`\includegraphics`/`\bibliography` assets, exact filename
   letter-case matching for Linux build servers, no spaces or unsafe characters
   in TeX/asset filenames, no leftover `.aux`/`.log`/`.synctex.gz` build files
   or OS junk (`.DS_Store`, `__MACOSX`), and no `\hypersetup{pdfauthor=...}` or
   `%` comment identity leaks under `--double-blind`. Note whether the target
   portal requires a flat directory instead of subfolders.
3. **PDF, standalone figures & spreadsheets**: ensure PDFs are not encrypted or
   permission-locked, have embedded fonts, no unintended blank pages, no local
   `file://` links, and clean `Author` metadata under `--double-blind`; verify
   standalone figures (`.tif`/`.png`/`.jpg`/`.eps`/`.svg`) meet resolution
   targets (300 DPI for print TIFFs; adequate pixel size for rasters; flattened
   TIFF alpha; valid SVG bounds/links and EPS `%%BoundingBox`) and cover all
   cited main figures; check `.xlsx` supplements for formula errors (`#REF!`,
   `#DIV/0!`, etc.), external workbook links, hidden sheets, comments, and
   double-blind metadata.
4. **Invisible characters & cross-file alignment**: remove unintended invisible
   whitespace (`U+00A0`, zero-width spaces, BOM), intra-compound hyphen/en-dash
   mixes, and inconsistent straight/curly quote styles; confirm identical
   manuscript title, non-duplicated indexed affiliations, and corresponding
   emails across `Manuscript`, `Cover Letter`, and `Supplementary Material`,
   and verify `Highlights` bullet count and character limits.
5. **Live venue recheck**: if `VENUE-FORMAT.md` or `VENUE-PROFILE.md` is older
   than 30 days, recheck the target journal's live Guide for Authors (and
   recent published or in-press articles when needed) for updated generative
   AI disclosure wording/placement, word/figure/reference caps, and upload
   file categories before submission.
