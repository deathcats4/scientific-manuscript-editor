# Manuscript continuity and consistency

Use for long revision histories, superseded positions, terminology continuity,
full-manuscript review, submission preparation, or coordinated changes across
sections. Let the requested deliverable and manuscript dependencies determine
the scope.

## Recover the current manuscript state

Classify relevant history internally:

- **Current author state:** the current manuscript's working position, explicit
  accepted decisions, and clearly marked provisional interpretations,
  terminology, scope, claim strength, and writing direction.
- **Evidence:** primary data, figures, tables, source text, and verified
  literature that can support the current state.
- **Open scientific choice:** an unresolved decision that could change the
  mechanism, evidence role, causal claim, scope, or conclusion.
- **Superseded state:** an older interpretation, term, or draft direction that
  has been replaced.
- **Process record:** what an editor or agent inspected, attempted, questioned,
  or reported during collaboration.

Write from the current state as if it had been the starting point. Superseded
states prevent regression; they are not manuscript content. Process records
support continuity; they are not scientific evidence.

Follow the precedence and status definitions (`working`, `accepted`,
`provisional`, `rejected`) in [manuscript-context.md](manuscript-context.md):
primary artifacts and inspected sources control facts, numbers, and source
reports; the author's latest explicit accepted decision controls interpretation,
terminology preference, and writing direction; recency never overrides evidence.

## Terminology continuity

Maintain only the distinctions the manuscript actually needs:

- preferred term and allowed variant;
- abbreviation and where it is defined;
- symbol, unit, capitalization, hyphenation, and naming convention;
- scientifically distinct terms that must not be normalized into one another;
- prohibited or superseded wording when it could re-enter the draft.

Repeat the correct scientific term when it preserves a needed distinction;
decorative synonym variety is secondary to meaning.

For a terminology audit, follow [reference-learning.md](reference-learning.md).
Trace each disputed term from its definition to its uses. Check both directions:
does one name hide different measurements, and do several names unintentionally
suggest different objects? Include translated labels and short display headings
within scope. Expand a short label in prose when its meaning depends on a table
heading or footnote. Avoid global replacements based on spelling alone.

## Cross-manuscript consistency

For the supplied manuscript scope, check in focused passes:

1. **Identity:** samples, sites, groups, models, variables, abbreviations, and
   labels refer to the same objects.
2. **Numbers:** values, units, signs, precision, sample sizes, ranges, and
   uncertainty agree with their source and repeated appearances.
3. **Claims:** Abstract, Results, Discussion, Conclusion, and Title use
   compatible scope, modality, and causal strength.
4. **Displays:** figure, table, equation, section, and supplementary references
   resolve and match their descriptions.
5. **Scientific arc:** the question, test, or capability promised by the
   Introduction is implemented in Methods and answered by Results; Results
   support the Discussion; the Conclusion and Title stay within the body's scope.
6. **Functional distribution:** a proposition, evidence chain, boundary, or
   caveat is repeated only when another component needs it for its own
   scientific function. Restate only what that component needs for correct
   interpretation; give each component its own necessary level of argument and
   qualification rather than copying the same wording across the manuscript.

Use a known source of truth to correct an editorial inconsistency. Surface a
factual conflict or scientific choice when the source of truth remains open.

## Scope of continuity

Use this reference for manuscript evolution and cross-section state. Reconstruct
the current state from the available manuscript, data, and source materials, and
surface only decisions or conflicts that affect the requested text.

## Non-body submission hygiene

Before export, apply [layout learning](layout-learning.md) to the selected
delivery type. Compare the actual rendered pages with the relevant decisions.
Correct source order alone cannot establish pagination, panel readability,
caption attachment or table continuation.

During manuscript-wide or explicit submission work, inspect captions, table
footnotes, equations, and supplementary tables, figures, and notes alongside the
body (for supplementary structure, dataset metadata, standalone packaging, and
`--supplement` cross-file checks, load [Supplementary](supplementary.md)). Check
label, unit, numbering, reference, and formatting consistency
(and, when an active `VENUE-PROFILE.md` is present, verify double-blinding /
anonymization, required back-matter declarations, citation/callout conventions,
and US/UK spelling against the venue contract), and
remove confirmed carrier residue such as local file paths, drafting headers,
stray blockquote markers, literal `> Eq. (1):` prefixes, and broken table
formatting. A suspected unit error, required conversion, encoding ambiguity, or
draft marker whose purpose is unclear is a finding to surface, not a silent edit
during ordinary polishing. Directly repair it only when the author has requested
submission cleanup or the correction is unambiguous and purely presentational.

## Completion check

No superseded mechanism or term has silently returned; repeated findings and
identifiers agree across the supplied scope without unnecessary argumentative
replay; every unresolved discrepancy is clearly located; and the current
manuscript reflects the reconciled current scientific position rather than the
history of reaching it.
