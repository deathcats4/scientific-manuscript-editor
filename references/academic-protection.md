# Academic expression protection

Use for AI-style review, academic naturalness revision, or an edit that risks
losing scientific content or a meaningful scholarly form. Judge each expression
by its function. This applies across disciplines in Chinese and English
without requiring a training corpus or a user-built list.

## Protect meaning before changing form

The entrypoint's integrity boundary and author control govern every edit.
Within them, distinguish three kinds of protection:

| Kind | What to protect | Editing consequence |
|---|---|---|
| Exact content | Numbers, units, identifiers, formulas, statistical notation, citation keys, quotations, and text explicitly requested verbatim | Preserve during naturalness work. Raise suspected errors separately; correct only within an authorized correction task. |
| Scholarly function | Uncertainty, scope, attribution, comparison, negation, sequence, methodological focus, reasoning links, and passage-level moves: the research gap or question this study addresses, the study move, claim boundaries, and evidence-to-inference bridges | Wording may change when the same function and strength survive within the affected scope, not only within the sentence. |
| Local convention | Defined terms, declared aliases, established notation, and intentional rhetorical choices | Use the current manuscript and supplied context. Retain distinctions; treat similar terms as interchangeable only when the context establishes that equivalence. |

These protections preserve expression while claim and citation verification
remains a separate task. Missing context calls for calibrated handling of the
available evidence.

## When the draft already contains a rebuttal

In a revision that preserves meaning, protect what the passage establishes
and what limits that finding. Compare the scope of the claim with the
scope of the objection. An existing negative clause may introduce a
stronger proposition that nobody advanced. Remove that clause when its
only job is to deny the stronger proposition. Keep the observation or
comparison in the same sentence if it contributes independent evidence.

For example, if the paper has raised no general claim, revise
“部分站点的短时峰值可能与降雨有关，但不能证明所有峰值都由降雨引起”
to “部分站点的短时峰值可能与降雨有关”. Keep both “部分” and “可能”.
In contrast, “只有暴雨期间采样，无法比较晴雨天的峰值频率” identifies a
missing comparison. “可能” would not tell readers about the sampling
design. Retain that constraint where it matters. If universal coverage
is itself the research question, the failure to establish it matters too.

## Functional protections, not word exemptions

| Form encountered | Preserve when | Repair when |
|---|---|---|
| Modals and qualifiers, such as `may`, `suggests`, `可能`, `与……一致` | They express the actual distance between evidence and interpretation or a necessary scope limit | Qualifiers repeat the same uncertainty without adding meaning. Distinct uncertainties can legitimately coexist. |
| Assertive wording, such as `demonstrates`, `establishes`, `表明` | Its strength matches the supplied basis and accepted author position | A material mismatch exists; handle under scientific integrity, not a banned-verb rule. |
| Passive voice and nominalization | They keep attention on a procedure, object, defined construct, or relationship | They hide a needed actor or relation, or add avoidable abstraction. Choose voice by function; active voice has no quota. |
| Connectives and contrasts | They express a real addition, consequence, concession, distinction, or comparison | They imply a relation the content does not establish, or repeatedly announce a relation already clear. Preserve both claims when recasting. |
| Repetition and parallel structure | Stable terminology, comparable results, parallel evidence, or ordered steps need it | Several sentences repeat the same proposition without additional evidence, inference, boundary, or navigational need. |
| First person, impersonal prose, and rhetorical emphasis | They fit the manuscript's section, discipline, and authorized style basis | They conflict with that context. Let the section and style basis determine the academic voice. |
| Chinese scholarly forms, such as `性`, `化`, `进行`, `基于` | They name a concept or express a useful scholarly relation | The particular phrase adds empty packaging; a suffix or verb alone is not a defect. |

Examples in this table identify functions rather than supply phrases. During
revision, preserve the function already present. During new drafting or
translation, choose forms warranted by the supplied claims and target language.
Review added qualifiers, connectors, and passive constructions for a concrete
academic function.

Evidence may be numerical, formal, textual, archival, qualitative, or another
discipline-appropriate form. Match each theoretical, empirical, and interpretive
claim to the evidence it has.

## Compare scientific content before and after revision

Use the author's chosen baseline and the authorized scope. For a substantial
rewrite, identify the specific comparisons, explanations, contrary findings
and boundaries that support the argument before drafting. Include uncited
evidence from the study itself. For a local edit, follow only the affected
claim and its dependencies. Without a baseline, state what can be checked
from the supplied text and leave any claim of preservation open.

After revision, locate where the reader can recover each essential point.
Compare by meaning when paragraphs move, split or merge. Ask what a reader
could explain, distinguish or rule out before the edit that they now cannot.
Check in both directions. A retained conclusion can lose its reason, and
retained evidence can acquire a stronger interpretation.

- **Separate a weak inference from its support.** When correcting an
  overclaim, preserve the defensible observation, comparison or explanatory
  step and its attribution wherever it still matters. Calibrate the claim to
  the evidence. Do not revive rejected interpretations or keep an irrelevant
  detour to preserve length.
- **Trace sources to their claims.** For each affected claim or group of
  sources, identify the original role and its revised location. Check the
  object, conditions, direction, attribution and strength of the surviving
  wording. A citation retained in the Introduction does not by itself preserve
  a comparison removed from Discussion. A citation still
  in the same paragraph can also become attached to the wrong proposition.
- **Allow justified cuts.** Remove redundant support within the requested
  scope if the remaining sources cover the actual claim. Preserve independent
  replication, conflicting evidence or distinct conditions when they change
  the interpretation. If a claim is legitimately retired, its sole citation
  may leave with it. Check all remaining uses before adjusting the bibliography.
  Verify new or changed source uses under [scientific integrity](scientific-integrity.md).

Repair unintended losses within scope, then recheck the affected argument.
When a cut would change the scientific position without authorization, retain
the supported version and flag the choice. For a read-only review, identify
the old and new locations, the missing function and its consequence. Group
related changes and leave routine bookkeeping out of the manuscript.

The optional `compare --citation-section` report distinguishes labels lost in
one section from labels missing throughout the revised text. Verify matched
headings, renamed or renumbered references and ambiguous author–year labels
against the drafts. An unavailable comparison needs manual review. Counts
alone cannot verify source identity, relevance or support. Never restore
citations to meet a quota.

## Resolve a suspected false positive

Ask what would be lost if the expression disappeared. Preserve its factual or
logical contribution before deciding whether its surface form needs repair.

Apply the same question before executing a confirmed pattern finding, not
only a suspected one. Before a deletion or compression, first judge whether the
intended reader actually needs this information to understand or evaluate the
study's claim—do not protect unsolicited defenses, irrelevant missing-measurement
excuses, or redundant restatements of a boundary already stated elsewhere. For
content the reader does need (such as a real claim boundary, evidence link,
contrast, qualifier, number, citation, or gap statement), locate where that
function survives after the edit; when no remaining text absorbs a needed
function, repair the surface form instead of deleting the content. When removing
a needed span would change what the manuscript presents as unresolved or
claimed, treat the removal as a structural or scientific choice under author
control, not as a naturalness repair.

Run this function check at both levels a sentence operates on. At paragraph
level, name its role in the paragraph's movement—premise, evidence,
inference, boundary, or handoff to the next paragraph—and confirm the
paragraph still completes that movement without it. At manuscript level,
check for functions that live in this one sentence and are consumed
elsewhere: the gap that the Discussion answers and the Conclusion restates,
a claim boundary later relied on, a term defined once and used throughout,
the first mention of a sample or display, and the sentence that introduces
a figure, table, equation, or supplementary item as its only route into
the manuscript. The requested scope authorizes
changing this passage, not cutting a manuscript-level link: when the
paragraph-level check passes but the sentence carries such a function, read
the far end before deleting, and surface the removal to the author when the
far end still depends on it. Widen the read only for a concrete dependency
of this kind—a display, equation, supplement, label or caption element, or
a cross-section consumer; a deletion or merge with no such dependency stays
a local check.

Check the local section and style basis using the existing style-source rules.
Routine edits use the supplied manuscript context directly. When a convention is
unfamiliar and the defect remains uncertain, retain it or flag the uncertainty
outside the manuscript; apply a correction as a local manuscript decision.

## Boundary examples

These are constructed editing examples, not findings to reuse in a manuscript.

- **Calibrated inference:** `These observations may indicate a change in X.`
  Preserve `may indicate`; changing it to `prove` changes the claim.
- **Supported certainty:** `Theorem 1 establishes uniqueness under assumption A.`
  Preserve the asserted result and its assumption when supported; retain its
  direct strength rather than adding `may` merely because the sentence is
  assertive.
- **Method focus:** `Responses were coded independently by two reviewers.`
  The passive is functional; preserve the independence and reviewer count.
- **Real contrast:** `X increased, whereas Y remained unchanged.` Preserve both
  outcomes and their contrast, even when other results use the same structure.
- **Terminology:** Repeated `social capital` or `社会资本` may maintain one
  defined construct. Decorative synonyms can change that construct.
- **Translation:** Translating `结果可能反映 X` may require `may reflect X`.
  Translate the functional meaning and scholarly register rather than a literal
  word sequence.
- **Quoted material:** A study may quote `I hope this helps` as its data.
  Preserve the quotation; its surface resemblance to chatbot residue is irrelevant.
