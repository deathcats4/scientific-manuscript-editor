# Supplementary materials and appendices

Use for drafting, restructuring, splitting, or auditing supplementary materials,
supporting information, extended data, appendices, supplementary figures and
tables, and accompanying datasets. For a local language edit of a single
supplementary caption or note, preserve sound organization and apply only the
active component rules.

## Scientific function and main-vs.-supplement boundary

Supplementary material makes the study verifiable and inspectable without
crowding the main argument. Keep the boundary scientifically disciplined:

- **The main text must stand on its own.** Never hide a load-bearing premise,
  essential control, decisive methodological condition, or qualification needed
  to evaluate a main claim inside supplementary material without stating its
  substance and boundary in the body.
- **Offload inspectable depth, not core logic.** Appropriate supplementary
  content includes extended protocols, instrument calibration and QC standards,
  full sample-by-sample raw tables, mathematical derivations, robustness and
  sensitivity checks, additional representative spectra/micrographs/cases, and
  parameter, prompt, or code inventories.
- **Confirm consequential moves.** When proposing to move substantive results,
  controls, or methodological conditions between the main text and supplementary
  material, state what changes in the main argument and wait for author
  acceptance before removing load-bearing evidence from the body.

## Align with venue conventions before labeling

Check an active `VENUE-PROFILE.md` or the target journal's Guide for Authors
before assigning labels or file layout. Venues differ sharply in:

- **Tiering and caps:** e.g., `Extended Data` (online peer-reviewed display
  items with item caps) vs. `Supplementary Information` vs. inline `Appendix`;
- **Callout and numbering prefixes:** e.g., `Fig. S1` / `Table S1`,
  `Supplementary Fig. 1` / `Supplementary Table 1`, `fig. S1` / `table S1` /
  `data S1`, `Appendix A` (`Table A.1`, `Fig. A.1`), or Chinese
  `附图1` / `附表1` / `附录A`;
- **Delivery carrier:** a single compiled PDF/Word file for text and figures,
  separate `.xlsx`/`.csv` files for large tabular datasets, or archives for
  code;
- **Review blinding and bibliography rules:** whether double-blind anonymization
  applies to supplementary files and whether supplementary citations use an
  independent reference list or continue main-text numbering.

When no venue convention is supplied, preserve the manuscript's existing prefix
consistently. Never mix competing prefixes (such as `Fig. S1` alongside
`Supplementary Figure 2`) within the same manuscript.

## Genre guidance by supplementary unit

### Supplementary text, methods, and notes (`Text S` / `Methods S` / `Note S`)

- Anchor each unit at the outset to the exact main-text section, equation, or
  display it extends (for example, the calibration workflow in Section 2.2 or
  the sensitivity test for Fig. 3).
- Provide the omitted procedural, analytical, or validation detail directly. Do
  not replay the main Introduction, copy main-text Methods verbatim, or smuggle
  new headline conclusions into supplementary prose.
- Keep terminology, symbols, units, and sample identifiers identical to the
  main text.

### Supplementary figures (`Fig. S` / `Extended Data Fig.` / `附图`)

- Follow the descriptive caption principles in [Results](results.md): state what
  is depicted, define every panel, symbol, scale bar, `n` with unit, and
  statistical convention without narrating Results or asserting conclusions.
- Include one brief anchoring phrase linking the display to its main-text
  counterpart or purpose (e.g., additional specimens from the same core, or
  parameter sweep corresponding to Fig. 4) so the figure is interpretable on its
  own.

### Supplementary tables and datasets (`Table S` / `Data S` / `附表` / `.xlsx`)

- Main tables prioritize concise comparison; supplementary tables prioritize
  **auditability and machine readability**.
- Supply explicit column headers with units, exact sample or group identifiers
  matching the body and figures, and one consistent convention for missing
  values and below-detection entries (such as `<DL`, `n.d.`, or `—`) defined
  where the table would otherwise be ambiguous.
- Keep supplementary table footnotes focused on decoding—non-obvious symbols,
  normalization or direction rules, detection-limit codes, or real analytical
  anomalies (such as an unclosed major-oxide total)—rather than replaying
  main-text Methods or Results; omit footnotes when column headers already make
  the table self-explanatory.
- Avoid merged decorative cells, stacked multi-meaning headers, or embedded
  prose paragraphs inside data columns when the table will be shared as a
  spreadsheet.
- For multi-sheet Excel workbooks (`.xlsx`) or multi-file datasets, include a
  compact leading `README` / overview sheet (or companion caption block) listing
  each sheet or file name, scope, column definitions, units, detection limits,
  and missing-value codes.

### Mathematical, algorithmic, and code appendices (`Appendix A/B`)

- State assumptions, boundary conditions, any notation not defined in the main
  text, and the intermediate steps needed to verify the derivation or procedure.
- Reference the exact main-text equation, theorem, or model parameter that the
  appendix supports, and keep notation synchronized after any main-text edit.

## Standalone package hygiene and cross-file checks

When supplementary material is delivered as one or more separate files:

- Include the manuscript title (and author/affiliation block unless
  double-blind) at the top of a standalone document. Add a compact `Contents`
  list or brief framing line when multiple units or venue norms make navigation
  helpful, without duplicating a full prose summary of every item.
- If the target venue uses double-blind review, apply the same anonymization to
  the supplementary document and spreadsheet metadata (remove author names,
  affiliations, grant numbers, local paths, and identifying acknowledgements).
- For "published as received" venues (where the publisher posts supplementary
  files without copyediting), clear template or script generator metadata
  (e.g., `python-docx` author/description fields), verify any numerical closure
  or rounding tolerances claimed in table footnotes programmatically against the
  actual cells, and inspect every rendered PDF page (headers, page numbers,
  table boundaries, and captions) rather than assuming export scripts rendered
  cleanly. Fix actual discrepancies directly rather than turning internal audit
  checks into defensive footnotes.
- If supplementary prose cites works absent from the main References, add a
  dedicated `Supplementary References` section (or follow the venue's specified
  reference-numbering rule) instead of leaving unresolved citations.
- Number supplementary items independently in order of their first mention in
  the main text. Every callout in the main text must resolve to a defined item,
  and every defined supplementary item should be cited in the main text.
- When separate supplementary file(s) exist locally, run
  `python scripts/manuscript_lint.py <main> --supplement <supp>` before delivery
  to verify sequential order, prefix consistency, bidirectional coverage, and
  absence of local paths or unresolved placeholders.

## Completion check

The main text remains scientifically self-contained; each supplementary unit is
clearly anchored to the body, follows one consistent venue or manuscript naming
scheme, agrees with body identifiers, units, and numbers, and resolves cleanly
in bidirectional cross-file checks.
