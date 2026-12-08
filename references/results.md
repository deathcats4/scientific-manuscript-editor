# Results

Use for Results drafting, evidence organization, diagnosis, or substantive
restructuring. For a local language edit, preserve a sound existing evidence
architecture.

## Scientific function

Results should make the empirical case legible: what was found, under which
conditions, by which evidence, with what strength or uncertainty, and how the
findings answer the study's scientific questions.

Figures and tables are evidence containers, not an automatic outline. The order
of experiments, analyses, or figure numbers is useful only when it also matches
the scientific logic.

## Recover the findings from the supplied evidence

Before drafting from a brief request, recover what the study established
from what is supplied: figures, tables, datasets, captions, result
summaries, and findings the author has already accepted in the
collaboration. Reconstruct what each display shows, with what strength or
uncertainty, and how the displays relate to one another; organize the
section around those evidence relationships rather than figure number. Ask
only when a load-bearing display cannot be read or is missing and the
section's claims depend on it, bundling such questions into one request.

## Determine the evidence relationship

Identify the anchor finding and the role of other results. They may provide a
comparison, control, discriminating test, convergent evidence, validation,
robustness, boundary, null result, scale transition, component analysis, or a
parallel answer to another question.

Then organize around the relationship actually present—for example:

- question → evidence → bounded answer;
- central finding → quantitative support and controls;
- progressive evidence that increases confidence;
- comparison between meaningful conditions;
- convergence of different measurements or scales;
- process or temporal progression;
- robustness, heterogeneity, and domain boundaries;
- several parallel questions that each have their own evidence chain.

These are possible movements, not mandatory templates.

## Evidence and interpretation

Report enough empirical detail for the reader to trace each important finding
to its support. Extract the meaningful comparison or trend instead of
transcribing every visible value. Include controls, negative results,
heterogeneity, or failure cases when they affect evaluation of the claim.

Use limited local interpretation when the reader needs it to understand what a
result establishes. In a conventional separate Results section, reserve broader
mechanism, theory, literature positioning, and field-level implications for
Discussion. In a combined Results and Discussion section, follow the passage's
actual function. When an active `VENUE-PROFILE.md` is present, check whether the
venue merges Results and Discussion and use its `Results` baseline to calibrate
in-text numerical density and permitted local interpretation.

## Figure and table captions

A caption makes a display independently readable: a reader who sees only
the figure or table can identify what is shown, understand the notation,
and decode the quantitative conventions without the Results text. It is
an instruction sheet for the display, not a miniature Results section.

Build the caption in this order:

1. One descriptive sentence stating what the display contains—object,
   setting, comparison, display type—showing what is depicted, not what
   it establishes. Default to a descriptive title unless the journal or
   manuscript consistently uses declarative ones.
2. Definitions in reading order. For figures, define every panel shown,
   usually one clause each: subject, condition or comparison, and the
   quantity or image represented. For tables, state the dataset,
   principal variables or comparisons, and any units or conventions not
   already clear from column headings and footnotes. Define the
   non-obvious symbols, colors, line styles, abbreviations, arrows,
   annotations, and scale bars; do not repeat labels that are already
   unambiguous.
3. Only the methodological or data-source information required to
   interpret the display; procedures stay in Methods.

For quantitative displays, define what the numbers need, following the
journal's or manuscript's convention for placement: the summary measure
and how uncertainty or error is expressed; what n, a replicate, or a
sample count refers to, with its unit—an undefined n = X is not written
when the unit is known; and, where statistical annotations appear, the
test, the comparison each marker refers to, and the P-value convention.
For a representative example (image, trace, spectrum, map, specimen),
state the population of experiments or samples it represents when that
is known.

Keep the caption descriptive rather than argumentative:

- Do not narrate findings or repeat the Results text.
- No conclusions, mechanisms, or claims of importance beyond what a
  definition needs.
- No rhetorical connectives or emphasis (notably, remarkably,
  "consistent with"); definitions need no transitions.

Length follows informational need: the fewest sentences that define the
display completely, often one clause or sentence per panel. A
journal-specified limit overrides. "Independently readable" means decoding what
is depicted and any non-obvious notation—not replaying main-text methods,
results, or defensive explanations. When a caption keeps growing, remove
interpretation and procedural detail first, never the definitions the
display needs to be read.

Keep the title and caption in the manuscript text, not baked into the
artwork, unless the journal specifies otherwise.

Caption details—panel letters, symbols, values, conditions—must match
the supplied display and agree with the Results and Methods records;
never invent display details. When the display or its source is not
supplied, apply the entrypoint's material sufficiency gate before
writing.

Follow the journal's or the manuscript's established caption style when
either is available (including caption samples and callout conventions
extracted into `VENUE-PROFILE.md`); explicit journal requirements take
precedence.

## Table economy and footnotes

- **For parameter or equipment overview tables, follow the function test in
  Methods**: that reference owns the decision about redundancy, lookup value,
  and cross-condition comparison.
- **Keep table footnotes minimal by default and style-consistent**:
  Follow the target journal's or author's established table style first
  (including required prefixes such as `Note:`, `Abbreviations:`, or `注：`,
  its marker scheme such as letters, asterisks, or un-marked lists, and
  footnote depth recorded in `VENUE-PROFILE.md` or `AUTHOR-VOICE.md`). When
  neither venue nor author requires detailed notes, default to the minimum
  necessary—including no footnote at all when headers and the main text already
  make the table clear. Avoid using table footnotes to replay main-text
  Methods, equations, analytical precision, rounding mechanics, or Results
  conclusions, to redefine abbreviations already spelled out in the table, or
  to add unrequested audit columns and preemptive explanations for
  internal-check observations that do not represent an error; spell out row
  labels where space allows and avoid appending unestablished modifiers to
  standard terms.

For equations and supplementary files during manuscript-wide or submission
work, use the non-body hygiene check in [Continuity](continuity-and-consistency.md).

## Guardrails

- For cross-scale contrasts, give the population or denominator, spatial
  resolution, adjacency criterion, and tested direction wherever a difference
  affects interpretation. Describe measured spatial relationships directly.
  Place a proposed history of movement in Discussion with its evidential basis.
- In a conceptual model title or caption, use verbs such as “illustrates” or
  “proposes” for inferred pathways. Attribute observations, simulated behavior,
  and measured transport to their respective panels and methods.

- Give each result the weight its evidence and role require.
- Report only evidence present in the supplied record; when a finding
  depends on figures, tables, or data not supplied, apply the entrypoint's
  material sufficiency gate before writing it.
- Link every important observation to a scientific role.
- Make the subsection's finding and supporting observation or comparison
  recoverable. Their placement follows the evidence relationship and reader's
  needs; a closing claim is optional when the finding is already clear.
- Interpret p-values, model scores, and threshold crossings through the full
  evidence rather than treating them as importance or mechanism by themselves.
- Report null and non-significant results with the sensitivity and uncertainty of
  the analysis; attribute non-detection only when the analysis supports it.
- Keep parallel findings parallel when they answer distinct questions.
- Keep meaningful boundaries visible even when they qualify the headline.

## Completion check

The reader should be able to see what was established, which evidence supports
it, under what conditions it applies, and why the order of findings is
scientifically coherent.
