# Changelog

Notable user-facing changes, newest first. Entries summarize what a skill user
would notice; full scope, behavior detail, and reasoning live in the commit
log.

## Unreleased

- 2026-12-30 — 正文默认禁用括号报数，作者明确指定或学科、期刊要求的格式除外。仅比较排序和趋势时引用图表，必要数值写入句子，并逐组复算倍数与阈值，减少结果复述和比较错误。
- 2026-12-30 — 改稿时检查原文已带的防御句，删去对未提出的更强命题的反驳。保留独立观察、影响解释的限定和原有推断力度。
- 2026-12-30 — 引言和讨论中，举例时合并引证共同发现，逐项核对来源。特定数值、解释和例外单独归属，避免把单篇研究的认识写成共识。
- 2026-12-30 — 讨论段落收束时，写清哪项证据支持哪部分解释。删去重复辩解时保留有依据的可能性，避免只剩现象描述或凭空增添机制。
- 2026-12-30 — Prefer the optional local Reference Atlas when available before repeatedly opening raw benchmark PDFs, falling back transparently when absent or scanned.
- 2026-12-30 — Add universal --submission-pack pre-submission gate for folders and .zip/.tar.gz bundles across Word, LaTeX, PDF, figures, spreadsheets, archives, and ODT/RTF, calibrated against real arXiv/CTAN/PLOS corpora.
- 2026-12-29 — For projects with automatic learning enabled, carry explicit corrections into subsequent edits and use retained phrasing as tentative style guidance. Check actual examples before and after rewrites to prevent voice drift without treating silence as scientific approval.
- 2026-12-28 — Use dated official links and local summaries in the journal guide, keeping sample-only conventions separate.
- 2026-12-28 — Record the target journal format at project setup for the Viewer's separate guide tab. No draft or export required.
- 2026-12-28 — Use a project-local VENUE-FORMAT.md to compare journal clauses and examples with the actual export, preserving scope and edition.
- 2026-12-28 — Add optional local author feedback handoff (author_feedback.py) to read Viewer-confirmed project/personal rules and submit opt-in candidates.
- 2026-12-27 — Repair PDF abstract, discussion and conclusion boundaries, flag joined words, separate combined sections and check cached sources before reuse.
- 2026-12-27 — Locate page and figure details in PDFs, compare Word templates with exports, and keep verified layout decisions through section updates. Exclude garbled PDF fragments from table-note conventions.
- 2026-12-27 — Check inline and separate figure keys, bilingual titles, simple TeX floats and PDF line breaks to catch missed panel citations and flag ambiguous coverage.
- 2026-12-26 — 日常写作默认在内部核对论据，按需解释，减少逐段预设和重复辩解。保留必要限定与整节盲写，允许引言按实际关系衔接。改进中文断句及中英文引文识别，减少姓名和并列引文误报。
- 2026-12-21 — 写作、翻译和术语核查时复用同领域参考文献中的术语与搭配，回查原文定义和本文测量对象，避免照搬同名异义的词或把关系压进难懂的名词串。
- 2026-12-21 — 方法写作区分参数的实际作用、选取依据与验证范围，按读者需要解释关键选择，避免把尺度换算、方法引文或局部敏感性检验写成最优性证明。
- 2026-12-21 — 起草或精简结果时，按趋势、差异大小和分类依据取舍数值，核对图表能否承接省去的细节，避免按数量删减时丢失转折、分母和不确定性。
- 2026-12-21 — 改写与删减时对照原稿的科学判断和引文作用，避免修正过度推断时误删关键证据。compare 新增 --citation-section 章节引文对照，并利用题录识别复姓。
- 2026-12-21 — 提炼研究贡献时，对照已有认识和关键证据，写清新增的判断依据与适用条件，避免用方法清单、未来计划或未经验证的应用效果代替本研究的贡献。
- 2026-12-21 — 实质性写作与逻辑审查先从成稿核对句间推理、段落作用和全节问题，再对照写作意图与证据，区分读者缺少的解释和材料无法支持的推断。
- 2026-12-19 — 聊天指令、文档批注和审稿意见都按指定范围改稿。交稿前从未看过讨论的读者角度回读，补足必要依据，避免把答辩和修改过程写进正文。
- 2026-12-18 — 实质性起草和论证审查遇到承重文献缺口时默认聚焦检索，并支持明确关闭联网或新增文献。
- 2026-12-17 — For ongoing papers, summaries now specify which instructions to reload before drafting or delegation. Read-only assignments preserve access to section guidance so a request for prose alone does not block those checks.
- 2026-12-17 — Manuscript edits now use the target section and compare each requested change with its evidence. Routine phrasing skips unrelated guides, while even a single changed verb or lost condition prompts a scientific check.
- 2026-12-17 — Follow-up manuscript requests now retain the active section and load its guide. Delegated writers receive explicit, independent skill instructions.
- 2026-12-14 — Removed the mechanical five-way defensive-writing disposition (KEEP/TIGHTEN/RELOCATE/QUERY/CUT) and blanket missing-measurement retention cue in SKILL.md and references/academic-naturalness.md, restoring direct removal of prebuttals and unsolicited caveats while preserving load-bearing boundaries and anti-trailing-brake checks
- 2026-12-14 — Fixed manuscript_lint.py compare unit/swap/polarity/negation/scope detection, isolated optional/negative guide rules and venue transfers in profile, and surfaced missing-baseline check statuses in text/JSON.
- 2026-12-11 — Every prose edit now checks naturalness and scientific qualifiers, with explicit reviewer-response routing and lightweight local checks that guide follow-up review.
- 2026-12-11 — Isolated out-of-scope lint/TODO findings from authorized edits, unified shared substantive baseline across single-section and full-manuscript routes, clarified compare preconditions and section-audit triggers, fixed scientific phrasing examples, and improved double-blind affiliation/XLSX/DOCX checks.
- 2026-12-11 — Refactored SKILL.md into a thin two-tier dynamic router exposing all 19 references, removing the global 2-4 file cap, and requiring section-by-section playbook loading for full-manuscript drafting and revision.
- 2026-12-10 — Fixed manuscript_lint.py false positives on Markdown link URLs (unbalanced-parens) and --require-section Markdown headings, and generalized trailing-brake rule examples.
- 2026-12-10 — SKILL.md now carries the once-bounded anti-trailing-brake invariant directly and instructs loading only 2-4 active references individually to avoid tool-output truncation.
- 2026-12-10 — Discussion drafting and naturalness audits now explicitly stop qualifying once a proposition is already bounded, curbing per-subsection trailing caveat paragraphs and chained braking sentences.
- 2026-12-10 — Add explicit trigger keywords and narrow-request routing in SKILL.md for academic translation, logic/claim-strength audits, table footnotes, reference style/venue profiling, and pre-submission/double-blind checks
- 2026-12-10 — Add explicit defensive-writing trigger keywords, direct three-reference routing (naturalness + protection + integrity), and concise five-way disposition (KEEP/TIGHTEN/RELOCATE/QUERY/CUT) in SKILL.md and references/academic-naturalness.md
- 2026-12-09 — Add top-level Evidence weighting and need-to-know discipline (with reporting-standard screening exceptions and Introduction forward-code/roadmap guardrails), remove bespoke parameter-table section from methods.md, and generalize/deduplicate project-specific examples and cross-scale/decoding rules across SKILL.md and references
- 2026-12-08 — Rebalance non-body explanation guidance across SKILL.md and references so AI keeps concise decoding aids (symbols, direction/normalization, detection codes, anomalies) while omitting replay/padding, and guard decimal quantities in Chinese compound supplementary callouts
- 2026-12-08 — Enforce default restraint against unsolicited explanation and cross-zone replay across prose, captions, footnotes, and supplementary materials; separate benchmark-observed conventions from agent-added extras; extend AUTHOR-VOICE.md scope; and parse Chinese compound supplementary callouts in manuscript_lint.py
- 2026-12-08 — Add --highlights bullet/char validation, --require-section back-matter declaration checks (auto-populated from profile --guide), --double-blind identity-leak scanning across main and --supplement files (including DOCX metadata), and automatic .tex label/ref/quote checks
- 2026-12-08 — Expand default manuscript_lint.py hygiene checks with section order/cross-refs, heading/keywords punctuation, table footnote pairing, equation order/orphans, numeric ref gaps/order, Abstract citations, Latin abbrev typos, range overlaps, unit-spacing/minus mixes, acronym lifecycle checks, unbalanced parens, duplicate words, and CJK ASCII punctuation mixes
- 2026-12-08 — Detect uncited figure subpanels (display-panel-uncited), main-text Table order/caption mismatches, Eq. (N) vs Eq. N mixes, and default python-docx metadata in manuscript_lint.py, plus export-verification guidance in references/supplementary.md
- 2026-12-08 — Add references/supplementary.md for supplementary materials and appendices, extract supplementary/appendix venue conventions into VENUE-PROFILE.md, and check supplementary display order, prefix mixes, and --supplement cross-file coverage (including .xlsx) in manuscript_lint.py
- 2026-12-08 — Extended compare citation fidelity checks to cover numeric [1,2]/[2-4] ranges, Chinese author-year, ampersand (&) two-author, and 2023a, b letter-suffix citations within body prose only.
- 2026-12-08 — Modularized manuscript_lint.py into scripts/lint_lib/ with isolated import validation, deduplicated overlapping reference rules, made .manuscript_lint.json merging non-destructive, added Markdown/Word numeric citation checks, and fixed real-paper CJK/PDF/DOCX/compare/ignore edge cases.
- 2026-12-07 — Separated venue contracts and per-section baselines into non-destructive VENUE-PROFILE.md (with optional AUTHOR-VOICE.md and cached baseline JSON), linked venue profiles across all section/handoff references, fixed section-scoped ref-excess, CJK abstract limits, approved-anchor defaults, and removed hedging-rate drift warnings.
- 2026-12-07 — Add IEEE Roman/lettered headings, Nature/ACS post-ref Methods & limits, and Chinese journal format extraction.
- 2026-12-07 — Fixed case-sensitive superscript table-note matching and stripped leading Keywords lines from extracted abstracts.
- 2026-12-07 — Fixed multi-bullet --guide abstract/highlights/spelling parsing, spaced A B S T R A C T and PDF caption extraction, count_dashes default, skipped-paper format inclusion, and --ref-section target alignment.
- 2026-12-07 — Added dual-track venue format/structure extraction (section layout, captions, table notes, citations, declarations, --guide parsing, and --write-config) to profile and reference-learning.

## 1.15.0 — 2026-12-07

- Isolated body prose from citation clusters, display calls, equations and tables so these items do not change the style denominator or split sentences.
- Reconstructed wrapped PDF prose, tightened section recognition, and added per-source extraction and exclusion records. Missing sections block profile deltas and uncertain paragraph boundaries suppress paragraph averages.
- Added function-paired passage comparisons, revision provenance, and cross-scale evidence checks to keep sentence choices, author preferences, and conceptual figures grounded in their sources.

- 2026-12-07 — Fixed single-block PDF KeyError, excluded reference-dir README/meta files and table footnotes from style scans, stripped soft hyphens/control chars, and listed skipped refs in profile.
- 2026-12-07 — Added layout-aware native .pdf reading (two-column order, header/page-number removal, paragraph reconstruction, section detection) for --ref/profile/compare, and fixed caption/keyword/citation semicolon inflation.
- 2026-12-07 — Added an explicit author choice (content-only vs. approved style anchor) for current drafts, plus --target-role in manuscript_lint.py profile.
- 2026-12-07 — Added manuscript_lint.py profile subcommand, --ref-section multi-dimensional style drift checks, controlled STYLE-PROFILE.md workflow, and revision-diff preference extraction in compare.
- 2026-12-05 — Broadened style-audit reporting-verb clustering to match all 'consistent with' variants without requiring 'is'.

## 1.14.0 — 2026-12-05

- 2026-12-05 — Tightened default prose hygiene (avoid em-dashes, decorative bold, and unsolicited self-undermining), elevated --style-audit and compare to routine checks, added a newcomer capability guide in README, and fixed manuscript_lint.py Windows encoding, CJK n-gram, CRediT exemption, and compare citation-year bugs.
- 2026-12-04 — Extended manuscript_lint.py and pre-delivery lint rules to cover Word (.docx), LaTeX (.tex), and Quarto/R Markdown (.qmd/.rmd) with carrier-safe extraction and masking.
- 2026-12-04 — Merged universal mechanical hygiene checks, --config/--strict-parens/--forbid/--allow-paren gates, and pre-delivery lint rule into manuscript_lint.py and SKILL.md alongside --style-audit and compare.
- 2026-12-03 — Added --ref baseline comparison to manuscript_lint.py, tightened uncalibrated Tier-2 words to same-paragraph co-occurrence only, and documented AI-assisted, author-decided style-benchmark screening in reference-learning.md.
- 2026-12-03 — Integrated Tier-1/Tier-2 style markers, trailing-participle and scaffold checks, bilingual cross-paragraph N-grams, --watch/--ignore flags, compare fidelity gate, and pre-2022 human/ESL regression tests into manuscript_lint.py.
- 2026-12-03 — Added non-prose masking and --style-audit structural signal scanning (dash clusters, parenthetical overload, symbol chains, repeated openers/connectors, and cross-paragraph recurrence) to manuscript_lint.py.
- 2026-11-30 — Separated surface-format checks from paragraph-level naturalness, calibrated Discussion mechanism links for short articles, and added a read-only manuscript hygiene scanner.
- 2026-11-30 — Routed overview-table, table-footnote, equation, and supplementary checks to their active references with author-state protection.

## 1.13.0 — 2026-11-29

- 2026-11-29 — Calibrated prose punctuation, non-body hygiene (tables, footnotes, equations, supplements), and Discussion citation/extrapolation checks to catch AI/drafting artifacts while respecting journal styles and author intent.

## 1.12.0 — 2026-11-24

- 2026-11-24 — Enforced plain, restrained scientific register across prose and Discussion: discouraged hyperbolic diction, unconventional metaphors, ad-hoc table-dumping, and repeated inline formula-symbol clutter in favor of readable domain phrasing.

## 1.11.0 — 2026-11-10

- 2026-11-10 — Whole Discussion subsections now audit recurring phrases, sentence molds, paragraph roles, and closers; wording varies only when the evidence relation changes.

## 1.10.0 — 2026-11-09

- 2026-11-09 — Substantive paragraph and section work now returns a compact reasoning trace and audits sentence bridges, while manuscript-only requests remain prose-only.
- 2026-10-08 — 恢复原版图注规范和研究理由、核心发现、逐段推进及内部规划检查；取消正文机械套用的段落位置要求，保留有作用的过渡和总结。
- 2026-10-08 — 取消固定开头、展开链、逐段交接、摘要收尾和图注顺序，允许有作用的总结与过渡；精简入口、统一重复内容取舍、区分观察与作者状态、按实际依赖决定访谈和交接，并在保存前校验技能包，避免模板干扰科学表达及规则失配。
- 2026-10-05 — Added a manuscript-specific cross-session handoff with explicit evidence, decision, and context-to-prose boundaries.
- 2026-10-03 — Introduction now maps common scientific problems to candidate movements before drafting while keeping the structure flexible.
- 2026-10-02 — Added a linked evidence-gate, scientific-fidelity, and argument-and-genre review mode for higher-risk manuscript work.
- 2026-10-02 — Added a lightweight project-local MANUSCRIPT-CONTEXT.md for multi-section and cross-session work.

## 1.9.0 — 2026-09-30

- Routing narrowed to run directly when the task is clear; when the user is unsure how to frame a request, the skill proposes relevant routes with what each delivers and a copyable next request.
- README rewritten as a concise user guide synced with current routing and review behavior.

## 1.8.0 — 2026-09-30

- Conditional author-intent routing with Grill-style clarification: when a request is ambiguous between manuscript tasks, the skill asks one focused question or presents route choices instead of guessing, while direct local edits still run without any interview. Adds `references/author-intent-interview.md`.

## 1.7.0 — 2026-09-30

- Translation split rule scaled by scope: sentence, paragraph, and local translation stay single-context; multi-section or full-manuscript translation may draft unsplit but must pass continuity checks (terminology and modality, Title–Abstract–Conclusion agreement, cross-references) before delivery. Author-requested passage-by-passage confirmation runs as progressive review.

## 1.6.8 — 2026-09-30

- Consolidating repeated statements now ranks instances by the author's latest accepted position and evidence before specificity, so the most concrete wording of a superseded claim is retired instead of surviving; unrankable pairs keep both instances and report the conflict.

## 1.6.7 — 2026-09-30

- After a deletion or merge, apparatus dependencies are checked: figure, table, equation, and supplement references still resolve; the deleted span was not the only introduction of a display or supplement; demonstratives keep recoverable antecedents; citation keys, reference list, labels, and captions still agree.

## 1.6.6 — 2026-09-30

- Authorized citation retrieval searches contrary evidence (negative results, alternative mechanisms, applicability boundaries) and reports an explicit not-found; sources pass status checks (retraction, correction, preprint versus published, duplicates) and comparability before supporting a claim.

## 1.6.5 — 2026-09-30

- Planner–writer–reviewer handoffs: the reviewer is a required step receiving the writer's evidence package; the brief checkpoint pauses only on author request, unresolved scientific choices, or unsafe briefs; any post-review modification reruns the proportional final check.
- Handoff briefs require evidence closure: each paragraph claim lists its facts, displays, conditions, and citations; an unprovided dependency is a stop condition returned as a gap.

## 1.6.4 — 2026-09-29

- Revision-artifact checks hardened: consolidation leaves the surviving instance self-contained; the post-deletion reread covers dangling demonstratives, stranded connectives, and reference-list consequences; revisions are compared against the original so no new uniformity is installed. The AI-style catalogue adds vague collective attribution and narrative overreach.

## 1.6.3 — 2026-09-29

- The deletion gate runs at paragraph and manuscript level: a paragraph-scope edit may not cut a manuscript-level link (gap answered later, boundary relied on later, term defined once, first mention) without reading the far end and surfacing the removal.

## 1.6.2 — 2026-09-29

- Recurring patterns are resolved at the function level: the most specific same-function instance survives, each deleted span's function must survive somewhere in scope, and the manuscript's specific gap sentence is protected during AI-style revision.

## 1.6.1 — 2026-09-29

- Handoff splitting tightened to three signals (residue in the planning context, genuinely large task, author request); clean-context section work defaults to one pass; sentence and single-paragraph work never splits.

## 1.6.0 — 2026-09-29

- Planner–writer–reviewer handoff drafting for section-scale and larger tasks: the brief carries a claim-chain argument plan, verbatim locked facts, boundaries, and a return channel, with an author checkpoint at the brief. Local edits stay single-context. Adds `references/handoff-drafting.md`.

## 1.5.0 — 2026-09-29

- Recovery-first defaults extended to Methods, Results, and Discussion: each section reconstructs its basis from supplied materials before asking, and author outlines are executed as working bases by their scientific relations, not item-by-item.

## 1.4.0 — 2026-09-29

- Writing requests recover the author's argument basis from supplied materials before asking questions and draft directly when the basis suffices; authorized citation selection covers foundational, recent, and directly relevant sources with per-sentence verification, and prominence alone is never a citation reason.

## 1.3.0 — 2026-09-29

- Introductions keep their throughlines implicit and content-bearing: checklist-style purpose announcements are prevented while necessary scientific handoffs survive.

## 1.2.0 — 2026-09-29

- Figure and table caption rules for Results: captions work as instruction sheets for displays (descriptive title, per-panel and quantitative definitions, no findings narration), countering AI mini-essay captions.

## 1.1.0 — 2026-09-23

- Material sufficiency gate: substantive writing stops on load-bearing evidence deficits (uninspected literature, memory citations, unsupplied figures, tables, or data) and requests material or a marked provisional draft instead of substituting fluent prose.
- Format-carrier preservation: LaTeX, Word, and Markdown markup, citation commands, tracked changes, and author comments stay intact through prose edits; conversion and cleanup run only when requested.
- ZCode installation documented.

## 1.0.0 — 2026-09-22

- Initial integrated skill: combined naturalness and protection review with the style-source contract, shipping `SKILL.md`, `README.md`, and the first reference set.
