<p align="right">
  <a href="./README.md">简体中文</a> · <strong>English</strong>
</p>

[![GitHub Stars](https://img.shields.io/github/stars/deathcats4/scientific-manuscript-editor?style=flat-square&color=1b2a4a&label=Stars)](https://github.com/deathcats4/scientific-manuscript-editor/stargazers) [![Version](https://img.shields.io/badge/version-1.14.0-525c64?style=flat-square)](./CHANGELOG.md) [![Workflow Stage](https://img.shields.io/badge/Research_Workflow-04_Manuscript_Editing-b83b32?style=flat-square)](https://github.com/deathcats4) [![License: MIT](https://img.shields.io/badge/license-MIT-60675f?style=flat-square)](./LICENSE)

<p align="center">
  <img src="./assets/readme/hero.webp" width="100%" alt="Scientific Manuscript Editor: keep scientific judgment with the author, delegate structured editing and verification to the workflow. Shows overclaim calibration, auditable reasoning brief, and sub-second manuscript_lint.py post-edit comparison.">
</p>

**`scientific-manuscript-editor`** is an author-centered **AI Agent Skill** for drafting, revising, translating, de-AI-ifying, and reviewing Chinese and English scientific manuscripts. It addresses prose naturalness, evidence-to-claim reasoning, and cross-manuscript consistency while keeping causal judgment and claim strength firmly under the author's control.

**Compatibility:** Ships a standard `SKILL.md` package for **Claude Code, Codex, Cursor, Antigravity, ZCode**, and other skill-enabled agents, plus a local sub-second read-only linter ([scripts/manuscript_lint.py](./scripts/manuscript_lint.py)) covering `.md`, `.tex`, and `.docx`.

---

## 5 Ready-to-Use Capabilities Beyond Basic Polishing

Describe your goal in plain language—no internal terminology required:

| What you need | Prompt you can paste directly | Underlying capability |
| --- | --- | --- |
| **1. Polish / translate without AI flourishes** | `Polish this passage without em-dashes, decorative bolding, or parenthetical stat dumps; keep my scientific claims and citations intact.` | Built-in naturalness baseline keeps data in main clauses and avoids inflated verbs |
| **2. Audit AI-style patterns without editing prose** | `Run a read-only AI-style and cross-paragraph repetition audit; list locations and reasons before rewriting anything.` | `manuscript_lint.py --style-audit` (dash/parenthesis clusters, trailing participles, N-gram repeats) |
| **3. Verify no numbers or citations were dropped** | `Compare the before and after drafts to verify no numbers, citations, or figure references were lost.` | `manuscript_lint.py compare` (cross-format `.md` / `.tex` / `.docx` fidelity gate) |
| **4. Calibrate prose against 1–2 journal papers** | `Analyze connector density and argument pacing in these reference papers, then polish my Discussion to match.` | `--ref` journal baseline calibration (transfers rhythm only, never copies source facts) |
| **5. Set per-manuscript lint rules** | `Generate a project-local .manuscript_lint.json config matching my target journal's constraints.` | Configurable abstract word limit, `--no-em-dash`, `--no-tilde`, strict parens, forbidden terms |

---

## Proportional Depth & Deterministic Guardrails

<p align="center">
  <img src="./assets/readme/workflow-proof.webp" width="100%" alt="Three proportional editing depths (Local edit, Substantive revision, Manuscript-wide synthesis) paired with four deterministic manuscript_lint.py guardrails across Markdown, LaTeX, and Word.">
</p>

- **Auditable Reasoning Brief before substantive rewrites**: Exposes reader takeaway, evidence roles, necessary inferences, and sentence-to-sentence bridges grounded in your supplied material—never hidden model chain-of-thought. Request "manuscript-only" to omit the brief while keeping the same internal checks.
- **Explicit Author Control (`MANUSCRIPT-CONTEXT.md`)**: Separates current draft stance (`working`), author-approved judgments (`accepted`), and unconfirmed proposals (`provisional`). Stops and reports missing load-bearing evidence instead of inventing mechanisms or data.
- **Two-stage naturalness checks**: Guides paragraph function during drafting without stripping useful topic sentences, then audits section-scale repetitions after drafting.

---

## Installation & Quick Start

Clone into your agent's skills directory and reload:

```bash
# Codex
git clone https://github.com/deathcats4/scientific-manuscript-editor.git ~/.codex/skills/scientific-manuscript-editor

# General .agents (Antigravity, etc.)
git clone https://github.com/deathcats4/scientific-manuscript-editor.git ~/.agents/skills/scientific-manuscript-editor

# Claude Code
git clone https://github.com/deathcats4/scientific-manuscript-editor.git ~/.claude/skills/scientific-manuscript-editor
```

Example prompts:

```text
Make this Discussion clearer while keeping my scientific conclusions and citations unchanged.
```

```text
Check whether this mechanistic interpretation is supported by the Results before rewriting.
```

---

## Local Mechanical & Fidelity Checks (`manuscript_lint.py`)

Run [scripts/manuscript_lint.py](./scripts/manuscript_lint.py) directly for sub-second read-only checks on `.md`, `.qmd`, `.rmd`, `.txt`, `.rst`, `.tex`, and `.docx`:

```bash
# 1) Default mechanical hygiene check
python scripts/manuscript_lint.py manuscript.docx

# 2) Project config or custom journal flags
python scripts/manuscript_lint.py manuscript.md --config .manuscript_lint.json

# 3) Style & journal-reference baseline audit
python scripts/manuscript_lint.py manuscript.md --count-dashes --style-audit --ref references_selected/

# 4) Cross-format post-edit fidelity comparison
python scripts/manuscript_lint.py compare before.docx after.docx
```

See the [Chinese README](./README.md) or [references/](./references/) for the full 18-document editorial reference index and carrier boundaries.

---

## Position in the Research Workflow

| Stage | Repository | Handoff |
| --- | --- | --- |
| **Upstream · Reading QA** | [notebooklm-research-workflow](https://github.com/deathcats4/notebooklm-research-workflow) | Audit literature tables & primary evidence before drafting |
| **This Repo · Writing** | **scientific-manuscript-editor** | Author-centered drafting, reasoning audit, and post-edit verification |
| **Sibling · Figures** | [reconstruct-editable-figure](https://github.com/deathcats4/reconstruct-editable-figure) | Reconstruct legacy figures into faithful editable SVGs during revision |
| **Downstream · Slides** | [scholar-ppt-cn](https://github.com/deathcats4/scholar-ppt-cn) | Turn finished papers into editable Chinese academic PPTX decks |

[Browse all 9 Research Workflow Skills →](https://github.com/deathcats4) · [Bilibili Channel (阿杜与猫) →](https://space.bilibili.com/13878648)

---

## License

Released under the [MIT License](./LICENSE).
