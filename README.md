<p align="right">
  <strong>简体中文</strong> · <a href="./README.en.md">English</a>
</p>

[![GitHub Stars](https://img.shields.io/github/stars/deathcats4/scientific-manuscript-editor?style=flat-square&color=1b2a4a&label=Stars)](https://github.com/deathcats4/scientific-manuscript-editor/stargazers) [![Version](https://img.shields.io/badge/version-1.14.0-525c64?style=flat-square)](./CHANGELOG.md) [![Workflow Stage](https://img.shields.io/badge/科研工作流-04_论文写作与审改-b83b32?style=flat-square)](https://github.com/deathcats4) [![License: MIT](https://img.shields.io/badge/license-MIT-60675f?style=flat-square)](./LICENSE)

<p align="center">
  <img src="./assets/readme/hero.webp" width="100%" alt="Scientific Manuscript Editor：把论证和判断留给作者，把改稿与核验交给流程。右侧展示 Discussion 段落的红笔证据强度拦截、可对照核验的推理摘要，以及 1 秒级 manuscript_lint.py 改后数字与引文保真比对。">
</p>

**`scientific-manuscript-editor`** 是一个面向中英文科研论文起草、修改、翻译、去 AI 味与投稿前审查的 **Agent Skill**。它同时处理语言自然度、证据到结论的推理链和跨章节一致性，并把科学判断、因果归因与论断强度的控制权始终留给作者。

**兼容生态：** 提供标准 `SKILL.md`，适用于 **Claude Code、Codex、Cursor、Antigravity、ZCode** 等支持 Skills 规范的 Agent；内置本地只读校验脚本 [manuscript_lint.py](./scripts/manuscript_lint.py)，支持 `.md`、`.tex` 与 `.docx`。

---

## 除了润色改稿，直接就能用的 5 项能力

不必先背内部术语，下面 5 个高频科研场景都可以**一句话直接触发**（本地校验脚本单次耗时通常在 1 秒以内，实质改稿时也会自动兜底）：

| 你想解决什么问题 | 直接复制这句话发给 Agent | 底层配套能力 |
| --- | --- | --- |
| **1. 普通润色 / 中英互译，防 AI 加花活** | `帮我润色这段话，不要用长破折号、正文加粗和括号堆数据，保留原有科学结论和引用。` | 默认基线自动防浮夸、禁默认 `—` 与装饰性加粗、数据融入主句 |
| **2. 只查 AI 味与跨段套话（先不改正文）** | `只做一次 AI 味与句式重复扫描，列出具体位置和原因，先别改写我的正文。` | `manuscript_lint.py --style-audit`（定位破折号/括号聚集、句尾分词与跨段重复） |
| **3. 大段改完后，核对有没有改丢数字或引文** | `对比修改前后的两份文件，检查有没有漏掉任何数字、参考文献或图表引用。` | `manuscript_lint.py compare`（跨 `.md` / `.tex` / `.docx` 硬核对数字、引文、图号） |
| **4. 拿 1–2 篇目标期刊实刊原文对齐写法** | `先分析这几篇目标期刊范文的连接词密度和论证节奏，再按这个基线润色我的 Discussion。` | `--ref` 实刊基线对照（只学频率与表达习惯，绝不抄范文事实与结论） |
| **5. 给当前论文项目配专属机械体检门槛** | `按目标期刊要求，帮我在当前项目生成一份 .manuscript_lint.json 体检配置。` | 自定义摘要字数上限、禁长破折号、禁 `~`、严格防括号或项目禁词 |

---

## 三档按需深度与确定性脚本护栏

技能会先读你提供的正文、图表、方法、笔记和已确认决定，再按任务需要选用**最轻的处理深度**，避免“只改一句语法却顺手重写整段”：

<p align="center">
  <img src="./assets/readme/workflow-proof.webp" width="100%" alt="三档按需处理深度（01 局部语言编辑、02 实质性论证改写、03 全文投稿级综合）与 manuscript_lint.py 四类确定性脚本护栏（默认硬检查、--style-audit、--ref 实刊对照、compare 改后保真比对）。">
</p>

### 三条核心护栏

- **先交「推理摘要」，再落改写稿**：对实质性段落或章节修改，默认先给出一份简短、可对照原文/图表核对的推理摘要（读者终点、证据角色、必要推论、逐句桥接关系）。它不是模型私密思维链，而是供作者逐项验收的论证记录；若你明确要求“只给修改稿”，则隐藏摘要但内部照常执行同等逻辑检查。
- **作者主权与状态分离**：多章节或跨会话任务可维护轻量 `MANUSCRIPT-CONTEXT.md`，明确区分当前稿件立场（`working`）、作者正式确认（`accepted`）和待确认建议（`provisional`）。缺少关键证据支撑时明确停下，不私自脑补机制或数据。
- **改稿与自然度分两阶段检查**：起草时按科学功能组织段落（不为了“去模板化”强行删掉有用的主题句或过渡），成稿后再从跨句、跨段尺度扫描高频表达与重复骨架；投稿级或因果机制任务可主动要求「双轴审查」（分别核查科学忠实度与表达质量）。

---

## 安装与快速上手

### 1. 克隆到你的 Agent Skills 目录

**Codex（Windows PowerShell / macOS & Linux）：**

```powershell
git clone https://github.com/deathcats4/scientific-manuscript-editor.git "$env:USERPROFILE\.codex\skills\scientific-manuscript-editor"
```

```bash
git clone https://github.com/deathcats4/scientific-manuscript-editor.git ~/.codex/skills/scientific-manuscript-editor
```

**通用 `.agents` 规范（Antigravity / Claude Code / ZCode 等）：**

```bash
# 通用用户级（Antigravity 等）
git clone https://github.com/deathcats4/scientific-manuscript-editor.git ~/.agents/skills/scientific-manuscript-editor

# Claude Code
git clone https://github.com/deathcats4/scientific-manuscript-editor.git ~/.claude/skills/scientific-manuscript-editor

# ZCode
git clone https://github.com/deathcats4/scientific-manuscript-editor.git ~/.zcode/skills/scientific-manuscript-editor
```

安装后重启客户端或重新加载 Skills 即可直接使用。

### 2. 直接用自然语言开始

```text
把这段 Discussion 改得更清楚，保持我的科学判断和引用不变。
```

```text
先检查下面的机制解释是否被结果支持，指出问题后再决定要不要改写。
```

```text
只改语言，不改变数字、引用、论断强度和段落结构。
```

如果不确定该从哪一步下手，可以直接问：

```text
我不知道这段适合怎么处理。请给我三种相关路线、各自会交付什么，再给出下一条最有效的请求。
```

---

## 本地机械体检与保真比对（`manuscript_lint.py`）

需要独立运行只读机械检查、文风扫描或改后保真核验时，可直接执行 [scripts/manuscript_lint.py](./scripts/manuscript_lint.py)（通常 1 秒内完成，支持 `.md`、`.qmd`、`.rmd`、`.txt`、`.rst`、`.tex` 与 `.docx`）：

```powershell
# 1) 默认跨学科通用硬检查（正文装饰性加粗、占位符、引文/图表号检查）
python scripts/manuscript_lint.py manuscript.md
python scripts/manuscript_lint.py manuscript.docx
python scripts/manuscript_lint.py manuscript.tex

# 2) 叠加期刊/项目风格门槛或读取配置文件
python scripts/manuscript_lint.py manuscript.md --config .manuscript_lint.json
python scripts/manuscript_lint.py manuscript.md --strict-parens --no-em-dash --no-tilde --max-abstract-words 250 --forbid "TBD_TERM"

# 3) 文风与实刊基线审计（屏蔽代码块、表格、公式与参考文献列表）
python scripts/manuscript_lint.py manuscript.md --count-dashes --style-audit `
  --unit-variants 'mg/L|mg L−1|mg l-1' `
  --ref references_selected/ `
  --ignore robust

# 4) 改后保真门控（支持 .docx 与 .md 跨格式互比，硬核对数字、引文与图号）
python scripts/manuscript_lint.py compare before.docx after.docx
```

<details>
<summary>展开查看：各载体读取边界、完整 18 份规则索引与仓库维护说明</summary>

### 不同载体的读取边界

- **`.docx`**：只读 XML 提取正文段落、表格、脚注与尾注，自动跳过修订删除 `<w:del>`、域指令代码、审阅批注、Word 临时锁文件 `~$*.docx` 及 CRediT 作者贡献括号；不会修改原文件。
- **`.tex`**：自动屏蔽 `\begin{document}` 前导言区、`%` 注释、公式环境与引用命令；文内含 `\begin{thebibliography}` 时核对 `\cite` 与 `\bibitem` 对应关系（外部 `.bib` 需由 TeX 工具链编译核对）。
- **其他格式**：`.doc`、`.pdf`、`.odt`、`.rtf` 需先导出为 `.docx` / `.md` / `.txt` 再扫描。
- **告警分级**：默认区分 `error` 与 `warn`（占位符默认 `warn`，投稿门禁可加 `--fail-on-placeholders`；`--style-audit` 仅输出线索不阻塞，加 `--strict` 将全部 `warn` 视为失败）。单位变体需显式提供候选组，脚本只报告共存形式，不替代科学逻辑审阅。

### 完整内置规则索引（`references/`）

- 论证与意图：[作者意图访谈](./references/author-intent-interview.md) · [科学推理](./references/manuscript-reasoning.md) · [推理摘要与逐句桥接](./references/reasoning-trace.md) · [科学完整性](./references/scientific-integrity.md) · [科学审查双轴](./references/scientific-review-axes.md)
- 章节指南：[Introduction](./references/introduction.md) · [Methods](./references/methods.md) · [Results](./references/results.md) · [Discussion](./references/discussion.md) · [全文综合](./references/synthesis.md) · [连贯与一致性](./references/continuity-and-consistency.md)
- 风格与协作：[自然度与 AI 风格检查](./references/academic-naturalness.md) · [学术文本保护](./references/academic-protection.md) · [风格来源契约](./references/style-source-contract.md) · [文献学习](./references/reference-learning.md) · [交接式起草](./references/handoff-drafting.md) · [持久化上下文](./references/manuscript-context.md) · [跨会话交接](./references/manuscript-session-handoff.md)

### 仓库结构与维护说明

`SKILL.md`、`references/`、`agents/` 与 `scripts/manuscript_lint.py` 是技能本体；`AGENTS.md`、`scripts/save.sh`、`scripts/validate.py`、`.githooks/` 和 `CHANGELOG.md` 属于仓库自身维护协议。需要针对方案做尖锐压力测试时，可明确说“请像 Grill Me 一样挑战这个方案”（普通改稿不会自动触发）。

</details>

---

## 在科研工作流中的位置

| 环节 | 对应仓库 | 衔接关系 |
| --- | --- | --- |
| **上游 · 精读与核验** | [notebooklm-research-workflow](https://github.com/deathcats4/notebooklm-research-workflow) | 先把跨文献参数表与一手实证过三道审稿门禁，再带入论文写作 |
| **本仓库 · 论文写作** | **scientific-manuscript-editor** | 作者主导的中英文起草、论证审查、去 AI 味与改后保真核验 |
| **同级 · 图件重建** | [reconstruct-editable-figure](https://github.com/deathcats4/reconstruct-editable-figure) | 返修需要改字、换色或拆分旧科研图件时，忠实重建为可编辑 SVG |
| **下游 · 学术汇报** | [scholar-ppt-cn](https://github.com/deathcats4/scholar-ppt-cn) | 定稿论文直接转为保留原科研图的可编辑中文学术 PPTX |

[查看「阿杜与猫」全部 9 个开源科研工作流 Skill →](https://github.com/deathcats4) · [B站实测频道 →](https://space.bilibili.com/13878648)

---

## 许可证

本项目采用 [MIT License](./LICENSE)。
