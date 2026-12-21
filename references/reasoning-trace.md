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

For a whole subsection or three or more connected paragraphs, build the
**section role map** from the finished text. Record each paragraph's
contribution, how it relates to the others and what its ending does, if
anything. Fold this into the compact summary. For manuscript-only
output keep the checks internal. A read-only review locates the break and
explains its effect without revising the prose.

## Reader check

Read the passage in order, setting aside the outline, chat and earlier
explanations. Use what the intended audience can know from the manuscript
at this point, its referenced displays and ordinary disciplinary knowledge.
For an excerpt, distinguish context unavailable for inspection from a
demonstrable omission. Check only the levels the requested work reaches.

1. **Sentences.** State each proposition plainly. Where one depends on
   another, locate the words, prior definition or display that licenses
   the step. Look beyond the adjacent sentence when a premise occurs
   earlier. If a cause is offered, trace how it would produce the particular
   observation, including the direction of the effect where relevant.
   Mentally remove “therefore” or its equivalent. Can the relationship
   still be explained? Keep useful connectors in the prose.
2. **Paragraphs.** Summarize in one plain sentence what the reader can
   now understand, distinguish or ask. Point to the passage that makes
   this possible. A topic label such as “discusses sampling” leaves the
   contribution unclear. If the point is ambiguous, locate where the
   competing readings diverge. Check why each major comparison, citation
   or condition belongs. Keep the diagnostic summary outside the prose.
3. **Sections.** Read the recovered summaries together. What question do
   they collectively address? Locate where a reader must
   guess a premise, the subject changes without a reason, or the section
   stops advancing. Check dependent steps in reading order and parallel
   contributions against their shared question. A clear section can leave
   a genuine uncertainty open.

Compare that reading with the intended argument and recheck the evidence.
For a gap, identify the exact transition or passage and what the reader
would have to assume. Apply the relevant response within scope.

- **Recoverable and supported.** Keep it concise. Specialist knowledge or
  a clear earlier explanation may already supply the link.
- **Supported but missing from the passage.** Supply the smallest needed
  explanation where the inference is made. A premise found only in notes,
  a draft plan or the reply still needs to reach the reader.
- **Unsupported.** Separate observations, narrow the claim within scope or
  flag the unresolved inference. Adding “may” cannot establish a mechanism.
  If evidence is unavailable, identify the missing material and follow the
  entrypoint's evidence rules before judging support.

After a repair, repeat the affected check against the revised text. If the
summary still needs a premise only the editor knows, the gap remains.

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

## Worked examples

These examples use invented situations to illustrate decisions.

**A missing explanation.** A report says “The system samples once per hour.
Short events were undercounted.” The protocol records only instantaneous
readings. An event that begins and ends between readings leaves no record.
That step explains how events can be missed. It cannot establish that an
undercount occurred or how large it was. Use a measured deficit only if a
comparison supports it. If Methods already makes the sampling consequence
clear, a brief reference to that limitation can suffice.

**An unsupported explanation.**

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
