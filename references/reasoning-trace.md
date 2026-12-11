# Reasoning trace and bridge audit

Use this reference for substantive paragraph or section drafting, rewriting,
logic review, evidence-dependent interpretation, and any task in which the
author asks why the prose reaches a conclusion. The trace is an inspectable
summary of the argument, not a transcript of private chain-of-thought. It
records only the premises, evidence roles, relations, boundaries, and gaps that
the author can verify against the supplied material.

## Output contract

Unless the author requests `只给修改稿` or another manuscript-only form,
return the reasoning trace before or beside the revised prose. Keep it compact:
one row per load-bearing claim or non-obvious sentence bridge, not a narration
of every drafting choice.

Use these fields when they apply:

1. **Reader endpoint** — what the reader should understand, accept, compare,
   or be able to ask next after the passage.
2. **Paragraph function** — the work this unit performs in the section:
   observation, comparison, interpretation, qualification, synthesis, or
   handoff.
3. **Evidence ledger** — label each supplied observation, analysis, display, or
   inspected source (`E1`, `E2`...) and state what it can establish and what it
   cannot establish.
4. **Claim chain** — show the shortest supported path as
   `evidence → intermediate inference → claim`. Mark the inference as
   `supported`, `provisional`, or `missing`.
5. **Bridge audit** — for each non-obvious adjacent sentence pair, state
   `previous proposition → current proposition`, the real relation, and the
   content that makes the relation valid. Use relations such as evidence,
   elaboration, comparison, contrast, qualification, scale change, temporal
   sequence, consequence, or synthesis. “There is a connector” is not a
   relation.
6. **Boundary and unresolved gap** — record the condition, uncertainty, scope,
   competing explanation, or missing evidence that changes how strongly the
   claim may be written.
7. **Repair decision** — say whether to keep, reorder, split, add a bridge,
   weaken the claim, or stop the affected span pending material.

For a local language edit, do not generate a full trace unless the edit changes
an evidence relationship, claim strength, or sentence connection. For a logic
review, the trace may be the main deliverable and revised prose is optional.

For a whole subsection or three or more connected paragraphs, add a **section
role map**. For each paragraph, record its scientific job, its reader endpoint,
the relation to the neighboring paragraph, and the new understanding it adds.
Also record whether its ending is an inference, boundary, comparison, synthesis,
or no explicit closing sentence is needed. This map is a diagnostic control,
not a request to make every paragraph visibly follow the same sequence.

## Bridge test

Run this test before accepting a paragraph:

1. State the proposition contributed by each sentence in plain language.
2. For every adjacent pair that is not merely a continuation of the same fact,
   name the relation and the supplied basis for it.
3. If the relation cannot be stated without repeating a connector, the passage
   has an empty transition or a missing bridge. Add the smallest content-bearing
   inference supported by the material, regroup the sentences, or mark the gap.
4. Check whether the next sentence changes the reader's understanding. A result
   sentence followed by a paraphrase is repetition; a result followed by a
   supported interpretation needs its inferential step visible.
5. Reread the paragraph with all connectors removed. If the scientific relation
   disappears, the prose was relying on surface cohesion rather than argument.

Do not add a bridge merely to make unrelated statements flow. When no
scientifically supported relation exists, separate the claims or state that the
available evidence does not resolve their relation.

## Section rhythm test

After drafting a subsection, compare paragraph roles with their surface forms.
If several paragraphs repeat the same `topic → data → inference → summary`
movement, determine whether the science is genuinely parallel. If it is not,
reassign the paragraph's job, merge duplicated work, or change the order around
the actual scientific relation. Do not disguise an unchanged structure by
rotating synonyms. A repeated phrase such as `is consistent with` is acceptable
only when the paragraph is making the same compatibility claim; support,
indication, contrast, extension, and inability to discriminate require their own
claims and evidence-calibrated wording.

## Anti-jump rules

- A citation may verify a premise or an attributed finding; it cannot substitute
  for the current study's evidence-to-inference bridge.
- A measured difference supports a difference before it supports a process.
  Association, co-location, temporal order, model fit, or a proxy does not by
  itself establish causation or mechanism.
- A result-to-interpretation move must expose the non-obvious condition that
  licenses the interpretation. If that condition is absent, write a bounded
  observation or label the interpretation provisional.
- A conclusion must not be stronger than the weakest necessary link in its chain. One
  weak or missing link limits the whole claim.
- `因此`、`基于此`、`这表明`、`this suggests` and similar markers are useful only
  after the underlying relation is stated or recoverable from the supplied
  evidence. Replacing a missing premise with a stronger connector is a defect.

## Minimal example

This constructed example shows the audit, not reusable manuscript wording.

> 试验组的指标 X 高于对照组。该结果表明过程 Y 驱动了 X 的累积。因此，研究体系的响应受过程 Y 控制。

The first sentence supports `E1: Metric X is higher in the treatment group than in the control`.
The second sentence jumps from elevation to a specific process; the trace
must mark the mechanism inference as `missing` unless the supplied material
also establishes a diagnostic mechanistic relation, such as a comparable spatial,
textural, chemical, temporal, or experimental constraint. The third sentence
then inherits that unsupported jump and broadens it to a system-wide control.
The repair is not to replace `因此` with another connector. It is to either:

- keep the bounded observation (`Metric X is elevated`) and request or inspect the
  missing mechanism evidence;
- state a calibrated interpretation if the supplied relation supports only
  consistency (`the elevation is consistent with...`); or
- show the complete chain when the material contains the necessary bridge:
  `E1 + E2 → diagnostic relation → bounded process interpretation → system-wide
  claim`, with the spatial and evidential scope retained.

## Final audit questions

- Can the reader trace the endpoint back to supplied evidence without guessing
  the missing premise?
- Does each non-obvious sentence pair have a scientific relation rather than a
  decorative connector?
- Are observation, inference, interpretation, and implication visibly distinct?
- Does a citation support the proposition it is attached to, while the current
  study's own reasoning remains explicit?
- Is the final claim bounded by the weakest supported link and its domain?
- If a relation remains unresolved, is that uncertainty shown rather than
  smoothed over in fluent prose?
