# Academic naturalness and AI-style review

Use with [academic-protection.md](academic-protection.md) for AI-style diagnosis
or integrated naturalness revision. The guidance applies both while drafting
and in the post-draft audit: use it to choose structure and wording, then use
the completed scope to detect recurrence that only appears across paragraphs.
Review only the supplied editable scope; a paragraph supports local
observations about expression. These are editorial heuristics for writing
decisions, not authorship features or detector scores.

## Identify a defect before editing

A finding identifies a specific span and explains the writing problem. Evaluate
words, punctuation, sentence length, and parallel forms through their local
function. A phrase is actionable when it supplies empty framing or an
unsupported rhetorical relation; a repeated form is actionable when recurrence
adds no needed function. Preserve purposeful repetition identified by academic
protection.

Inspect structure before vocabulary. Within the authorized scope, read paragraph
roles, sentence relationships, and local phrasing in that order. Use the
manuscript-reasoning reference for substantive restructuring; keep the scientific
argument within the author's supplied material.

## When feedback prompts a revision

An implicit rebuttal can survive after every mention of the reviewer has
gone. Look for a paragraph organized around denying an interpretation the
paper never raised, defending unused alternatives or reproducing the
commenter's reasoning in sequence. Recover the scientific question from the
surrounding text. Ask what a reader would misunderstand if the explanation
were absent. Write that missing information where it first matters. If the
claim itself was too broad, narrow it within the authorized scope. Stop
when the revised claim already conveys the relevant boundary.

These constructed cases illustrate how the same concern can lead to
different edits depending on the record.

- **“Why this interval?”** The protocol specifies a 24-hour average to cover
  a full daily cycle. Methods can say “We averaged measurements over 24 hours
  to cover one complete daily cycle.” Discuss shorter intervals only if the
  comparison matters, for example when sensitivity to window length affects
  the finding. If only the interval is documented, report it directly.
  Use the [Methods guide](methods.md) to distinguish the effect of a
  setting from the reason it was selected and any evidence of optimality.
- **“Could the difference just reflect age?”** A question alone cannot
  establish an age effect. If the groups differed in age and the analysis
  was unadjusted, those facts bear on interpretation. Preserve them and
  explain the consequence where the group difference is interpreted. If
  age was tested, use the actual analysis. Keep speculation prompted solely
  by the exchange out of the paper.
- **“Explain why the percentages differ.”** If one counts visits and the
  other counts patients, identify each denominator beside its percentage.
  If needed, explain that a patient can contribute multiple visits. Telling
  the author that the denominators have been clarified cannot do this work
  for a reader.

## Candidate patterns and their boundaries

| Candidate | Actual problem to establish | Repair and false-positive boundary |
|---|---|---|
| Generic opening or significance ending | The sentence could attach to unrelated studies without adding a relevant claim | State existing substantive content directly. Keep a supported contribution, scope statement, or section orientation. |
| Forced teleology or purpose announcement | The prose inserts a gap, objective, or “therefore” sentence only to satisfy an editorial plan, repeats information without useful orientation, or jumps from background to study without a content-bearing bridge | Remove or recast the empty announcement and repair a missing scientific relation. Keep an explicit study move when it supplies needed content or navigation; do not infer a defect solely from `因此`、`基于此`、`this study`, or similar wording. |
| Repeated mini-essay structure | Each paragraph restarts the same premise and ends with the same abstract takeaway | Remove duplicated work or reorganize around real relationships. Parallel studies and procedures may legitimately remain parallel. |
| Artificial opposition | A negative half invents a position solely to make the positive claim sound stronger | Retain supported claims and state the real relation. A genuine exclusion, comparison, or additive `not only X but also Y` carries content. |
| Defensive repetition, trailing brakes, or unsolicited self-undermining | Several caveats repeat one already calibrated boundary, rebut an unclaimed stronger proposition, gratuitously downgrade an established published method, volunteer unrequested excuses about measurements outside the study's scope, or—even when the opening claim does not overclaim—end multiple subsections with a trailing scope/disclaimer paragraph or chain consecutive braking sentences after an already-bounded proposition | State the actual conditions, methods, and scope boundary once at their proper location in plain, direct terms. Keep only limitations that materially change interpretation, and cut prebuttals, redundant trailing brakes, and unsolicited self-undermining rather than rewording them into softer disclaimers. |
| Cross-zone replay or defensive padding | Prefaces, glosses, or lengthy notes repeat Methods, equations, or conclusions already settled elsewhere, or add unrequested reviewer-facing excuses | State each method, definition, and boundary once in its proper home; retain concise decoding notes where symbols, conventions, or genuine anomalies need them, and keep internal audit checks outside the manuscript. |
| Workspace-history leakage or auxiliary spotlight steal | Prose volunteers upstream project-internal selection steps absent from displayed data, or pads Methods and Results with supplementary-table recitations, lab-manual trivia, or external parameters that open unaddressed side branches | Weight space strictly toward primary evidence: report only exclusions affecting reported displays, central validity, or required screening standards; compress auxiliary baselines into 1–2 orienting sentences pointing to supplementary tables; and reserve external parameters for the exact Discussion comparison they serve. |
| Formulaic rhythm | Repeated openings, triads, fragments, or sentence shapes add padding or obscure emphasis; or adjacent paragraphs/subsections repeatedly fall into an enumerative scaffold (`Three/Four reasons... First, ... Second, ... Third, ...`, `(1) ... (2) ... (3) ...`, or `第一……第二……第三……`) | Let information and reasoning determine sentence boundaries. Keep parallel or numbered structures when genuine protocol steps, multi-class results, or intentional author organization require them; when adjacent paragraphs or subsections fall mechanically into the same ordinal scaffold without distinct structural need, recast the repeated sequence into causal chains, direct domain contrasts, or grouped synthesis. |
| Empty transitions or restatement | A connective, heading echo, or summary repeats without advancing understanding | Remove the empty part while keeping the logical relation and any needed inferential step. |
| Inflated or vague evaluation | Praise substitutes for a supported result, comparison, or contribution | Use specifics already supplied. When removal would change the author's claim, flag it or follow author-control rules; supporting detail comes from the supplied basis. |
| Dramatic or hyperbolic diction | Essayistic commentary or heightened verbs dramatize an ordinary empirical contrast, trend, or agreement | State the contrast, change, or agreement in plain, restrained scientific wording (`increases`, `decreases`, `contrasts with`, `indicates`). Retain strong quantitative terms only when justified by magnitude or field convention. |
| Unconventional metaphor, coined jargon, or abstract nominal packaging | Literary metaphors, stacked abstract nouns, coined translation-driven tags, or generalized technical terms for ordinary co-occurrence | Name physical objects, measurements, and processes directly in standard field terminology. Keep established technical terms and intentionally defined constructs. |
| Code-like metric or symbol clutter in prose | Repeated inline shorthand formulas or long arrow/slash value chains interrupt sentence flow where natural domain phrasing is clearer | Define symbols once in Methods, equations, table headers, or captions; in narrative prose (especially Discussion, Abstract, and Conclusion), prefer readable domain phrases woven directly into the clause when natural, reserving inline symbols for genuine precision or disambiguation. |
| Parenthetical overload (`(...)`) | Multi-clause caveats, semicolon-delimited parameter strings, comparative values, correlation coefficients, or long explanatory asides stuffed into parentheses break reading cadence | By default, integrate comparative values, conditions, ranges, and explanatory clauses into main clauses, relative clauses, or appositives so prose reads cleanly without needing an explicit lint flag. Keep parentheses for citations, cross-references, first-mention acronyms, chemical valences, sample sizes, and journal-required statistical notation (or obey `--strict-parens` when configured). |
| Report-style formatting and decorative bold | Run-in bold-colon paragraph labels (`**Method A:** ...`), decorative inline bolding (`**key term**`), unmotivated emphasis, informal `~` approximation marks, or loose clause chains interrupt continuous academic prose | Match the target journal's or manuscript's established style. By default, write continuous plain-text prose, convey emphasis and flow through sentence structure, and write approximate quantities in formal words. |
| Vague collective attribution | Citations stand in for content: `it has been widely reported`, `numerous studies have shown`, or a citation cluster attached to a claim that no specific study is cited for | Attribute the actual finding to the specific work, or state it from the supplied basis without the collective frame. Multi-reference support for one concrete claim remains legitimate. |
| Narrative overreach | Dramatized framing—mystery or puzzle vocabulary, storytelling arcs—substitutes for the actual scientific tension | State the real anomaly, contrast, or open question in working terms. A genuine, content-bearing puzzle statement stays. |
| Chat or editing residue | Text speaks to the user about drafting rather than to the manuscript reader about the subject | Remove only the process text. Protect quotations, research data, methodological explanations, and substantive clauses sharing the sentence. |

When a technical phrase sounds invented or overpacked, check its use in
context with [reference-learning.md](reference-learning.md). Try stating the
relation in a clause. If this forces a choice between different measurements
or interpretations, resolve it against the source material before polishing.

Paragraph interchangeability, uniform length, and repeated closers are prompts
to inspect function. Introductory framing, topic sentences, conclusions, and
explicit inference can all be necessary; preserve reasoning while improving
observable defects. Similar form is acceptable when it fits the scientific
 content; variation is not a repair goal by itself.

Treat surface conventions as a separate pass from argument rhythm. Preserve
journal- or author-defined run-in labels, emphasis, approximation marks, units,
and semicolons. If no convention is supplied, report mixed unit forms or
ambiguous notation for confirmation when a conversion or scientific choice may
be involved; repair an unambiguous presentational inconsistency directly.

## Section-scale pattern audit

Run this audit when rewriting a whole subsection, three or more connected
paragraphs, or a Discussion passage whose paragraphs are being reorganized.
Sentence-level fluency checks cannot detect a repeated paragraph machine.

Before drafting, assign each paragraph a scientific role and a change in the
reader's understanding. A role may be a result that needs interpretation, a
comparison with prior work, discrimination between explanations, convergence
of evidence streams, a boundary or limitation, a scale transition, a
mechanistic synthesis, or an unresolved question. Record the relation to the
previous paragraph and whether the paragraph actually needs a closing
inference. Do not assign every paragraph the same four moves by default.

After drafting, inspect the subsection at three levels:

1. **Lexical recurrence** — list repeated connectors, reporting verbs, stance
   phrases, and closers. `is consistent with`, `suggests`, `this finding`, and
   `these results indicate` are not interchangeable decorations. Keep a phrase
   when it expresses the exact supported relation; change the sentence
   architecture or paragraph job when the phrase is carrying several different
   relations.
2. **Sentence architecture** — mark recurring molds such as
   `topic sentence → data summary → interpretation → abstract takeaway`,
   subsection-ending brake tails (`bounded claim → trailing scope/disclaimer paragraph`
   or chained scope-limiting closers across adjacent paragraphs), or
   repeated enumerative scaffolds (`N factors/reasons... First, ... Second, ... Third, ...`).
   If the same mold occurs across adjacent paragraphs or subsections without
   genuinely parallel structure, ask whether the paragraphs can be merged,
   whether one should follow a causal chain, direct domain/condition contrast,
   grouped synthesis, or open from an anomaly or limitation.
   Do not solve the problem by replacing every repeated phrase with a random
   synonym while preserving the same mold.
3. **Paragraph movement** — apply the cumulative-progress test. If a paragraph
   only repeats the preceding premise, reports another block of data in the
   same rhetorical position, and ends with the same kind of summary, it needs a
   new scientific job, a different relation to the section question, a merge,
   or removal of duplicated framing.

Use semantic alternatives only when the evidence relation changes. For example,
compatibility, support, indication, contrast, extension, and failure to
distinguish are different claims and require different wording. Choose among
them from the evidence and modality, not from a desire to make the prose look
varied. Preserve a repeated technical term when replacing it would blur the
scientific relation; vary the surrounding syntax or paragraph movement instead.

The final reread must compare the revised subsection with the original and ask
whether the edit installed a new uniform rhythm—such as identical topic
sentences, repeated `is consistent with` clauses, or a summary sentence at
every paragraph end. A section may retain parallel structure when the science
is genuinely parallel, but the trace must identify the parallel function rather
than treating template recurrence as acceptable by default.

Resolve recurrence at the function level, not the string level. A repeated
form is actionable only when the function it performs is duplicated across
instances; the same closer can be load-bearing in one paragraph and empty in
another. Rank same-function instances in this order: the author's latest
explicit accepted scientific decision, or the current manuscript's working
position when no such decision is recovered; correctness of evidence,
conditions, scope, and modality; terminology and cross-section continuity;
and only when those
tie, the instance that names the more specific processes, objects, systems,
or conditions. Never select an instance for deletion because its surface
form is the most pattern-visible, and never let specificity overrule state
or evidence—the most concrete wording of a superseded or weaker-supported
claim is still the one to retire. When two instances cannot be ranked on
current state or evidence, keep both and report the conflict to the author
instead of deleting by specificity. Before deleting or compressing any span
identified by a
pattern finding, state the function it performs and locate where that
function survives after the edit; when nothing absorbs it, repair the form
(reword, merge, relocate) instead of deleting the content. When instances
are folded or merged, leave the surviving instance self-contained in its
position: its references, demonstratives, and unstated presuppositions must
not depend on a deleted neighbor. A sentence that
names the specific unresolved object of the study is content, not a template
instance: if it is the only statement of that gap, removing it is a
structural change outside a naturalness edit.

A deletion or merge verdict stays provisional until the edited passage is reread
under [academic-protection.md](academic-protection.md)'s two-level deletion gate
(paragraph movement + manuscript-level links and apparatus dependencies—displays,
equations, supplements, footnotes, appendices, citations, labels, and captions).
In the same reread, check local cohesion (stranded demonstratives or
connectives, presupposed deleted facts), verify that a merged sentence keeps the
conditions, scope, modality, and evidence role its sources carried (not just
their gist), and surface the reference-list consequence when a deleted span held
the sole citation of a source; if a needed function or link breaks, restore the
content and repair the form instead. Expand reading beyond the edited passage
only when a concrete cross-section or apparatus dependency is triggered.

## English checks

- Inspect ornamental framing such as `It is important to note that`, vague
  significance claims, and trailing participial clauses that merely announce
  importance. A participial clause expressing a real process or consequence
  remains content.
- Review repeated sentence-initial connectors in context. Change placement or
  combine sentences only when the underlying addition or contrast survives.
- Prefer a precise ordinary verb when a longer phrase adds nothing; retain
  technical senses and calibrated verbs. `significant` may carry statistical
  meaning; `robust` may name a method or a demonstrated property.
- By default, prefer commas, colons, or full clauses over parenthetical em-dashes (`—` / `——`) when drafting or rewriting prose; preserve dashes, semicolons, long sentences, passive voice, and nominalization only where their function genuinely improves clarity or matches an established manuscript/journal convention, and obey explicit zero-em-dash constraints whenever requested.

## Chinese checks

- Inspect generic setups and endings such as `随着……的不断发展` or
  `具有重要意义` for a concrete role in the current argument. Repair empty
  framing, not every occurrence of these strings.
- Check long modifier chains, unclear subjects, and translation-driven word
  order. Reorder to clarify who or what does what while retaining conditions,
  scope, and reference attachment.
- Review repeated `此外`、`然而`、`因此` against the actual logical relation.
  A necessary connection remains valid even if the same word appears nearby.
- In introductions, inspect purpose and gap markers such as `因此，有必要……`,
  `这为本研究提供了依据`, and `基于此，本研究……` for actual content. Do not
  add or remove them by rule: retain a marker that expresses a necessary
  inference or useful orientation, but remove or fold in one that merely
  exposes the drafting plan.
- Keep established scholarly terms and morphology. Shorten `进行分析` to `分析`
  when it improves the sentence; retain `形成`, `构建`, `性`, and `化` when
  they carry the intended scholarly relation and keep formal prose formal.

For mixed-language prose, apply each check to its local language and protect
embedded terminology, formulas, and citations. These language notes remain
subordinate to the manuscript's terminology and the authorized style source.

For an Introduction, test suspected redundant framing from the intended
reader's position. Consider removing it only when the remaining prose preserves
the scientific relationship, emphasis, and useful orientation it supplies.
Recoverability of a fact from adjacent prose alone is not enough: a topic
sentence or recap may still help a reader who does not yet know the study.
Repair established redundancy without automatically deleting purpose, gap,
significance, or summary sentences. Keep the needed relation, object,
condition, or operation explicit when the reader could not recover it. Do not
require every Introduction to state a gap or every paragraph to announce one.

## Review and delivery

For a detection-only request, report the exact span, its observable defect, and a
repair direction. Separate clear findings from uncertain context. State when the
supplied scope contains no actionable defect; reserve rewriting for an explicit
author request.

For integrated revision, use the entrypoint's combined workflow and proportional
final check. This is the naturalness component of that check. Repair established
problems, reread the affected passage in context, and check for template
recurrence, preserved claims and reasoning, and qualifiers or connectives whose
only role is academic decoration. Compare the revision with the original, not
only with itself: the repair must not install a uniformity of its own—merged-sentence
sprawl, one house set of connectives, levelled rhythm—and must not leave the
passage more patterned than it was found. Model replacement wording on the
surrounding approved prose under the style-source rules rather than on a default
revision register. Return the requested deliverable and share the
inspection when an audit or explanation is requested.

Use counts as descriptive aids. Let information and reasoning determine
sentence-length variance, connector density, paragraph ratios, and word count.
Finish when the identified defects are repaired and meaning and register are
intact.

## Protect academic fluency

Apply the entrypoint's academic naturalness invariant. Preserve a functional
pattern whenever changing it would reduce fluency, scholarly register, or
scientific fidelity; report it as non-actionable when a finding list is
requested.

## Contrastive examples

These constructed examples illustrate decisions, not reusable manuscript prose.

| Input or situation | Expected decision |
|---|---|
| `It is important to note that the estimate was 0.42 (95% CI 0.31–0.53; Fig. 2).` | Remove the empty preface; preserve the estimate, interval, punctuation within the notation, and figure reference. |
| `The association may possibly reflect X.` | Reduce duplicated modality to `may reflect X` when both qualifiers express the same uncertainty; retain the original causal strength. |
| `X predicts Y. This finding provides important insights into the prediction of Y by X.` | Remove the second sentence's empty restatement and keep the supplied scientific scope. |
| `此外，X 升高。相比之下，Y 降低。` | Keep the contrast. Whether the initial addition marker is useful depends on preceding context. |
| `结果表明 X 升高。这一发现为理解 X 的升高提供了重要参考。` | Keep the result and its original strength; remove the empty second sentence. |
| Three paragraphs report three distinct model comparisons with the same syntax | Retain necessary parallelism; flag only redundant framing, not the comparison structure itself. |
| Three Introduction paragraphs repeat the same gap; their status and support agree, one identifies the relevant processes, outcome, and system, two supply neither distinct content nor useful orientation | Keep the content-bearing gap and remove or fold the redundant announcements. Do not replace them with another uniform closing pattern or delete the specific gap because its form is the most pattern-visible. |
| Two duplicate gap statements: one matches the author's latest accepted position, the other is more specific but reflects a superseded or weaker-supported reading | Keep the current-state, correctly supported instance regardless of specificity; retire the superseded wording, and when the two cannot be ranked keep both and report the conflict. |
| `We surveyed 120 participants. I have made this paragraph more concise.` | Keep the first sentence and its count; remove the editing narration. |
| `Treatment B dramatically collapses to 6.8%, creating a striking tension with prior tests.` | Replace hyperbolic framing with plain scientific contrast: `In contrast to prior tests, Treatment B declines to 6.8%.` |
| A Discussion paragraph recites every table metric with arrow chains and repeats shorthand symbols in every sentence | Keep the complete series in the cited table. Use readable domain phrases and retain the values readers need to judge this interpretation. |
| A prose-only draft supplies no magnitude for `a substantial improvement` | Preserve the magnitude claim and flag the evidential gap outside the draft when the supplied basis cannot resolve it. |
| An already-bounded subsection claim (naming its measurement scope and modal strength) followed by a multi-sentence trailing disclaimer block that repeats the same scope limit | Keep the already-bounded claim and cut redundant trailing brakes or unsolicited missing-measurement excuses; mention an unmeasured parameter only when omitting it would mislead the reader about the specific inference or directly motivates a concrete next test. |
