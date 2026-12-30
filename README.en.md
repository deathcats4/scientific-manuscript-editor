<p align="right">
  <a href="./README.md">简体中文</a> · <strong>English</strong>
</p>

[![GitHub Stars](https://img.shields.io/github/stars/deathcats4/scientific-manuscript-editor?style=flat-square&color=292e2b&label=Stars)](https://github.com/deathcats4/scientific-manuscript-editor/stargazers) [![License: MIT](https://img.shields.io/badge/license-MIT-60675f?style=flat-square)](./LICENSE)

# scientific-manuscript-editor

A full-lifecycle **Agent Skill** for Chinese and English scientific manuscript writing, revision, and review—built for Codex, Claude Code, Cursor, Antigravity, ZCode, and any `SKILL.md`-compatible agent.

Rather than a single polishing prompt, it packages **19 modular writing & review references** plus a sub-second local verification script covering section drafting, supplementary materials and appendices, evidence-to-claim review, reference learning, bilingual translation, multi-session revision, AI-style cleanup, and pre-submission fidelity checks.

---

## Core Design Principles

Four principles govern the entire skill:

1. **The author owns scientific judgment; the AI works strictly within supplied evidence**
   The skill separates what the current draft states, what the author explicitly approved, and what remains an unconfirmed AI suggestion. When key data, figures, or citations are missing, it stops and surfaces the gap instead of filling it with fluent prose.
2. **Structure follows scientific function—not rigid templates or blanket word bans**
   Each section serves its real scientific job (figure captions work as reading instructions rather than mini-essays; Discussions define bounded understanding rather than repeating Results). Naturalness edits protect meaningful qualifiers, contrasts, topic sentences, and transitions before removing real prose defects.
3. **Long manuscripts are treated as dependency graphs, not isolated snippets**
   Small language edits leave sound paragraph architecture untouched. After deletions or merges, the skill checks whether a display, equation, or supplement lost its only introduction, whether demonstratives still resolve, and whether Title–Abstract–Conclusion stay aligned. Edits preserve `.docx`, `.tex`, and `.md` carriers and can span multi-day sessions without losing context.
4. **Editorial rules handle reasoning and prose; a deterministic script catches mechanical slips**
   Nineteen focused references guide logic, genre, supplementary materials, and register, while the bundled read-only [manuscript_lint.py](./scripts/manuscript_lint.py) checks numbers, citations, figure/table/equation/supplement labels, subpanels, footnotes, punctuation clusters, and cross-paragraph repetition across `.md`, `.tex`, and `.docx` (plus `.pdf` benchmarks and `.xlsx` supplementary tables) in under a second.

---

## What It Handles Across a Manuscript

Describe the passage and what you want the reader to understand. For a settled study objective, the skill uses the Introduction guide and keeps the study conditions intact. Even a one-word edit calls for an evidence check if it could turn association into causation. A read-only checker can help with local manuscript files.

Whether a revision starts in chat, a margin note or a peer review, the paper should make sense to readers who never saw that exchange. Editorial explanations and replies to reviewers stay separate from the manuscript.

Ask “Does Methods need to explain this window width?” The skill distinguishes the coverage of the window, the documented reason for choosing it and any validation performed. It reports routine settings directly, explains consequential choices where readers need the rationale and checks whether a method citation supports the specific value.

If the Results read like a list of numbers, ask the skill to emphasize trends while keeping the values needed to judge their magnitude. It checks whether the displays support the shorter account and preserves material reversals, exceptions, denominators and uncertainty. Language polishing and faithful translation keep the original values.

If the Discussion feels shallow, ask “What can we tell from these findings that we couldn't tell before?” The skill compares the decisive results with prior understanding, identifies which judgments change and checks where the conclusions apply. For practical implications, it distinguishes demonstrated capabilities, proposed uses and outcomes that still need testing.

Your client controls automatic invocation. Some clients show the model only skill names and paths, so a short edit or a request to “write the second version” can skip the skill. To use it throughout a paper, including delegated drafts, select it from the skill menu or start in Codex with a request like this.

> Use `$scientific-manuscript-editor` for the upcoming work on this paper. Let's compare two ways to close the Introduction. Hold off on drafting for now.

Then ask for the second version or ask two agents to draft one version each. Complete guides still in context can be reused. If a conversation summary drops the instructions, name the skill and target section again in the next request. No personal or project rules are required.

| Manuscript task | What it actually does | Example prompt |
| --- | --- | --- |
| **1. Section drafting & restructuring** | Covers Title, Abstract, Introduction, Methods, Results (plus captions), Discussion, and Conclusion; recovers your argument basis from supplied data, figures, and notes first | `Draft the Results and figure captions from these tables and notes without speculating beyond the measurements.` |
| **2. Evidence & reasoning review** | Audits evidence-to-claim jumps, causal overreach, and missing boundaries; supports diagnosis-only or separate Scientific Fidelity vs. Prose Quality review | `Check whether this Discussion mechanism is actually supported by the Results before rewriting anything.` |
| **3. Reference learning & authorized search** | Distinguishes evidence, terminology, reasoning, style and comparison. Learns terms and collocations from comparable passages and checks definitions before reuse in drafting, translation or revision. Authorized searches include contrary evidence and retraction or preprint checks. | `Check my classification terms and phrasing against these two papers. Flag differences in definition and make clear what was grouped and on what basis.` |
| **4. Local polishing, translation & AI-style audit** | Keeps structure intact on sentence edits; full/multi-section translations check terminology, modality, Title–Abstract–Conclusion agreement, and cross-references; supports read-only AI-style scans | `Run a read-only AI-style and repetition audit listing dash/parenthesis clusters and repeated phrases without editing my text.` |
| **5. Multi-round & cross-session revision** | Checks post-deletion reference chains and resolves repeated claims by latest accepted author state and evidence; maintains project context and session handoff packets | `Condense Section 3 for major revision and verify all figure numbers, cross-references, and abstract claims stay consistent.` |
| **6. Reviewer-requested revision & point-by-point replies** | Links each reviewer comment to the relevant edit and manuscript location, distinguishes completed changes from proposals, and flags requests that need more evidence | `Suggest edits for each reviewer comment and draft a point-by-point response that identifies the affected sections.` |
| **7. Pre-submission checks & post-edit fidelity** | Compares `.md` / `.tex` / `.docx` versions for dropped numbers, citations, or display labels and checks supplementary files, Highlights, and required declarations | `Compare the before and after files to verify no numbers, citations, or figure references were lost.` |

Not sure where to start with a rough draft? Ask directly:

```text
I'm not sure how to handle this passage. Give me three relevant routes, what each delivers, and the best next prompt to send.
```

---

## 3 Practical Mechanisms for Long Manuscripts

- **Check what readers can follow in the finished text.** After substantive revisions, the skill sets aside the outline and chat, traces key inferences, identifies each paragraph's contribution and checks what the paragraphs explain together. It compares that reading with the intended argument and evidence, restores needed explanations and flags unsupported inferences. A compact summary accompanies the revision unless you request **manuscript-only output**.
- **Persistent project state vs. next-session handoff**: For multi-week manuscripts, the skill separates durable scientific state (`MANUSCRIPT-CONTEXT.md`) from next-session continuation tasks (`MANUSCRIPT-SESSION-HANDOFF.md`) so rejected ideas never drift back into the draft.
- **Carrier-safe editing**: Preserves LaTeX math, macros, and citation commands, and inspects Word `.docx` XML read-only (skipping `<w:del>` tracked deletions, field codes, comments, and `~$` lock files).

---

## Boundaries

- Never fabricates data, mechanisms, or citations; surfaces missing load-bearing material explicitly.
- Does not search external literature unless explicitly authorized.
- `manuscript_lint.py` is strictly read-only and never replaces the author's scientific judgment.

---

## Install

Clone into your agent's skills directory and reload:

```bash
# Codex
git clone https://github.com/deathcats4/scientific-manuscript-editor.git ~/.codex/skills/scientific-manuscript-editor

# Antigravity / general .agents
git clone https://github.com/deathcats4/scientific-manuscript-editor.git ~/.agents/skills/scientific-manuscript-editor

# Claude Code
git clone https://github.com/deathcats4/scientific-manuscript-editor.git ~/.claude/skills/scientific-manuscript-editor

# ZCode
git clone https://github.com/deathcats4/scientific-manuscript-editor.git ~/.zcode/skills/scientific-manuscript-editor
```

---

## Standalone Local Script (Optional)

Run [scripts/manuscript_lint.py](./scripts/manuscript_lint.py) directly across `.md`, `.qmd`, `.rmd`, `.txt`, `.rst`, `.tex`, and `.docx`:

```bash
# 1) Basic mechanical checks (sections, displays, subpanels, table notes, citations, units, parens)
python scripts/manuscript_lint.py manuscript.docx

# 2) Project config rules & submission gates (supplements, Highlights, required sections, double-blind)
python scripts/manuscript_lint.py manuscript.md --config .manuscript_lint.json
python scripts/manuscript_lint.py manuscript.docx --supplement SI.docx --supplement Raw_Data.xlsx --highlights Highlights.md --require-section "Data availability"
python scripts/manuscript_lint.py manuscript.docx --supplement SI.docx --double-blind

# 3) Read-only AI-style & repetition scan (optional --ref target-journal papers or cached baseline JSON)
python scripts/manuscript_lint.py manuscript.md --count-dashes --style-audit --ref references_selected/ --ref-section Discussion

# 4) Build/update reusable VENUE-PROFILE.md and project lint config from target-venue papers & guide
python scripts/manuscript_lint.py profile references_selected/ --section Discussion --guide GUIDE.md --out VENUE-PROFILE.md --write-config .manuscript_lint.json --write-baseline .manuscript_lint.baseline.json

# 5) Cross-format post-edit fidelity comparison (numbers, citations, figure refs)
python scripts/manuscript_lint.py compare before.docx after.docx

# 6) Include a section citation comparison, optionally with --json
python scripts/manuscript_lint.py compare before.md after.md --citation-section Discussion

# 7) Multi-format pre-submission pack audit (folder or .zip/.tar.gz: Word/LaTeX/PDF/figures/XLSX/ODT/RTF)
python scripts/manuscript_lint.py --submission-pack submission_dir/ --fail-on-placeholders --double-blind
```

The advisory groups distinct citation labels by additions to the section, removals still cited elsewhere and removals absent from the revised text. Verify the matched headings and scope. Missing or ambiguous headings produce an unavailable result. The full-text exit code is unchanged. Check renumbering, name collisions and compound surnames manually. Even with unchanged counts, compare the passages for lost contrasts, contrary evidence, qualifying conditions and changes in attribution.

See the [Chinese README](./README.md) or [references/](./references/) for the full 19-module index and carrier details.

---

## Part of the Research Workflow Suite

- Literature deep-reading & anti-hallucination QA → [notebooklm-research-workflow](https://github.com/deathcats4/notebooklm-research-workflow)
- Manuscript drafting, review & revision → **scientific-manuscript-editor** (this repo)
- Editable SVG figure reconstruction → [reconstruct-editable-figure](https://github.com/deathcats4/reconstruct-editable-figure)
- Paper to editable Chinese academic PPTX → [scholar-ppt-cn](https://github.com/deathcats4/scholar-ppt-cn)

[Browse all 9 Research Workflow Skills →](https://github.com/deathcats4) · [Bilibili (阿杜与猫) →](https://space.bilibili.com/13878648)

---

## License

[MIT License](./LICENSE)
