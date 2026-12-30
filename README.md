<p align="right">
  <strong>简体中文</strong> · <a href="./README.en.md">English</a>
</p>

[![GitHub Stars](https://img.shields.io/github/stars/deathcats4/scientific-manuscript-editor?style=flat-square&color=292e2b&label=Stars)](https://github.com/deathcats4/scientific-manuscript-editor/stargazers) [![License: MIT](https://img.shields.io/badge/license-MIT-60675f?style=flat-square)](./LICENSE)

# scientific-manuscript-editor

一个面向中英文科研论文全流程的 **Agent Skill**（适用于 Codex、Claude Code、Cursor、Antigravity、ZCode 等支持 `SKILL.md` 的客户端）。

它不是一条“论文润色提示词”，而是一套覆盖**分章节起草、补充材料与附录、论证审查、文献学习、中英互译、多轮跨会话返修、去 AI 味到投稿前跨格式核验**的完整写作协作系统（内置 19 份分场景学术写作规范与本地检查脚本）。

---

## 核心设计思路

这套 Skill 的设计围绕 4 条原则展开：

1. **作者拍板科学判断，AI 只在证据范围内写作与核查**
   明确区分“稿件现有说法”“作者正式确认的立场”和“AI 还没被确认的建议”。缺少关键实验结果、图表或文献支撑时会直接停下来报缺口，绝不为了行文通顺替作者编造机制或放大结论。
2. **写作形式服从科学功能，不套八股模板，也不搞禁用词一刀切**
   每个章节按它真正的科学任务来组织（比如图注当读图说明书而不是小作文，Discussion 用来界定理解边界而不是复述 Results）；去 AI 味时先保护有作用的限定词、转折、主题句和过渡，只修真正妨碍阅读的毛病。
3. **把长论文当成有依赖关系的工程，而不是孤立的几段文字**
   小改一句不动整段结构；大段删改或合并后，自动回查图表、公式、补充材料的首次引入、指代关系与标题—摘要—结论一致性；支持直接在 Word（`.docx`）、LaTeX（`.tex`）和 Markdown 原载体里修改，并能跨天、跨会话保留项目状态。
4. **规范负责逻辑与表达，本地脚本负责核对人眼容易漏掉的细节**
   19 份分场景规范处理论证、章节结构、补充材料与自然度；附带 1 秒内跑完的只读脚本 [manuscript_lint.py](./scripts/manuscript_lint.py)，跨 `.md` / `.tex` / `.docx`（及 `.pdf` 范文、`.xlsx` 附表）核对数字、引文、图表与补充材料编号、表注/公式、符号聚集与跨段重复。

---

## 它能帮你完成哪些论文工作

直接说想改哪里、希望读者理解什么。比如在引言末尾写一个已经明确的研究目标，Skill 会沿用引言规范，保留研究条件。哪怕只改一个动词，如果可能把相关性变成因果关系，它也会核对证据。提供本地稿件时，还可以用只读脚本辅助检查。

聊天里随口提的修改、文档批注和审稿意见都按同一原则处理。正文写给没看过讨论的读者，给作者的修改说明和给审稿人的回复单独写。

问“这个窗口为什么选这么宽，要写进方法吗？”时，Skill 会区分窗口覆盖的范围、研究者选择它的依据和实际做过的验证。常规设置可以直接报值。关键选择在读者需要的位置简要说明，引用方法来源时也会核对文献是否支持具体取值。

觉得结果部分数字太多时，可以说“突出趋势，保留判断差异大小所需的数字”。Skill 会核对图表能否承接省去的细节，保留影响判断的转折、例外、分母和不确定性。只要求润色或忠实翻译时，原有数值照常保留。

觉得“讨论太浅”时，可以直接问“这项研究让我们多看清了什么？”Skill 会对照已有认识和本研究的关键结果，说明哪些判断可以改变、哪些结论仍受研究条件限制。涉及应用时，会区分已经展示的能力、可能的用途和仍需验证的效果。

客户端决定是否自动调用。有些客户端只把技能名称和路径交给模型，短句润色或“按第二种写”可能直接收到答案。想让一篇论文的后续写作和派工都用这套规范，可以在开始时从技能菜单选用，或在 Codex 里这样说。

> 请使用 `$scientific-manuscript-editor` 处理接下来的论文写作。我们在写引言末句，先讨论两种写法，暂时不写正文。

再接着说“按第二种写”或“派两个子 Agent 各写一版”即可。只要上下文还在，已有的完整规范可以复用。如果长对话压缩后遗漏了要求，在下一次任务里重新点名技能和目标章节即可，无需修改个人或项目配置。

| 论文阶段 / 任务 | 实际能做什么 | 可直接复制的开头 |
| --- | --- | --- |
| **1. 分章节起草与结构重组** | 覆盖 Title、Abstract、Introduction、Methods、Results（含图表题注）、Discussion、Conclusion 及补充材料/附录；先从你给的数据、图表、笔记和提纲里恢复论证基础再动笔，不机械照抄提纲顺序 | `根据这些实验结果和图表，帮我起草 Results 和对应的图注，先别替我脑补未测过的机制。` |
| **2. 论证与证据强度审查** | 独立检查证据到结论的跳步、因果/机制越界和适用边界遗漏；支持只查逻辑不改正文，也支持按“科学忠实度”与“表达质量”分开审查 | `先检查这段 Discussion 的机制解释是否被结果支持，指出跨度过大的地方，确认后再决定要不要改写。` |
| **3. 参考文献学习与按需检索** | 按用途区分事实、术语、推理、风格与对比。学习同领域论文中的术语、搭配和适用条件，起草、翻译和改稿时按本文定义复用。实质起草或论证审查遇到关键文献缺口时，默认做聚焦检索，查找相反结果和替代解释，核对撤稿及预印本状态。 | `参考这两篇论文，核对我的分级术语和英文搭配。定义不同的地方请指出，正文里把分级对象和依据写清楚。` |
| **4. 局部润色、全文翻译与去 AI 味** | 改句子时不乱动段落骨架；多章节或全文翻译自动对齐术语、情态、标题—摘要—结论与交叉引用；可只扫 AI 味与跨段重复而不改正文 | `只做一次 AI 味与句式重复扫描，标出破折号/括号扎堆和重复套话的位置，先别改写我的正文。` |
| **5. 长论文返修与跨会话续写** | 删改合并后自动回查图/表/公式/补充材料引用与悬空指代；遇到重复表述冲突时按作者最新确认立场和证据排序；跨会话维护项目状态文件与交接包 | `这是二修稿，请把第 3 节合并精简，并检查删改后全文图表号、交叉引用和摘要结论是否仍然一致。` |
| **6. 按审稿意见改稿与逐条回复** | 将每条意见与具体改法和稿件位置对应，说明已完成的改动和仍需证据支持的请求 | `根据审稿意见逐条提出改法，同时起草给审稿人的逐点回复，标出每处改动对应的章节。` |
| **7. 投稿前全稿检查与改后保真** | 跨 `.md` / `.tex` / `.docx` 核对改前改后有没有漏掉数字、参考文献或图号；支持提取目标期刊规范，并校验独立补充材料（含 `.xlsx`）、Highlights 字符上限、必备声明与双盲匿名 | `对比修改前后的两份文件，检查有没有改丢任何数字、参考文献或图表引用。` |

如果你手头有一段稿子，不确定该先查逻辑、重组结构还是直接润色，可以直接发这句：

```text
我不知道这段适合怎么处理。请给我三种相关路线、各自会交付什么，再给出下一条最有效的请求。
```

需求已经明确时技能会直接执行；只有存在会改变结果的科学分歧、或你只描述了处境却没定交付目标时，才会提出澄清选项。

---

## 长论文协作里最关键的 3 个机制

- **从成稿检查读者能理解什么**
  实质性改写后，先放下提纲和聊天记录，沿正文检查关键推理能否跟上、每段讲清了什么、几段合起来回答了什么问题，再对照原意和证据。读者需要且有依据的解释会补进正文，证据不足的推断会单独指出。默认随稿附上简短的论证摘要。说**“只给修改稿”**即可省去摘要，内部检查照常进行。
- **把“长期科学状态”和“下次接着干什么”分开保存**
  一篇论文往往跨几周、几十轮对话甚至换不同 Agent 协作：项目内可按需维护轻量的 `MANUSCRIPT-CONTEXT.md`（记录术语、已确认立场、证据边界）和 `MANUSCRIPT-SESSION-HANDOFF.md`（记录下一次会话的具体待办与已跑检查），避免旧草稿里的废止想法悄悄混回正文。
- **在原载体里改稿，尽量不折腾你的排版工具链**
  修改 LaTeX 时保留公式、宏和引用命令；处理 Word（`.docx`）时只读提取正文、表格、脚注与尾注，自动跳过修订删除 `<w:del>`、域代码、审阅批注和 `~$` 锁文件，不会把原始批注和修订痕迹破坏掉。

---

## 边界说明

- **不编数据、不编引文**：缺少支撑当前论断的关键结果或未核实文献时，会停下来标明缺口，提供补充材料或临时标记草稿等选项。
- **实质写作默认按需联网检索**：起草、论证审查和引文核验遇到承重文献缺口时，Agent 可自行做有边界的检索，核对原文、可比性和可能的反面证据；局部润色不会因此扩展任务。你可以明确要求“只用已提供材料”“不要联网”或“不要新增参考文献”来关闭这一路径。
- **本地脚本只读不改文件**：[manuscript_lint.py](./scripts/manuscript_lint.py) 只负责报告机械缺陷、文风线索和改前后差异，不会自动改动原稿，也不替代作者的科学判断。

---

## 安装

克隆到对应 Agent 的 skills 目录，重启或重新加载即可：

**Codex**

```powershell
# Windows PowerShell
git clone https://github.com/deathcats4/scientific-manuscript-editor.git "$env:USERPROFILE\.codex\skills\scientific-manuscript-editor"
```

```bash
# macOS / Linux
git clone https://github.com/deathcats4/scientific-manuscript-editor.git ~/.codex/skills/scientific-manuscript-editor
```

**其他支持 `SKILL.md` 的 Agent**

```bash
# Antigravity / 通用 .agents 目录
git clone https://github.com/deathcats4/scientific-manuscript-editor.git ~/.agents/skills/scientific-manuscript-editor

# Claude Code
git clone https://github.com/deathcats4/scientific-manuscript-editor.git ~/.claude/skills/scientific-manuscript-editor

# ZCode
git clone https://github.com/deathcats4/scientific-manuscript-editor.git ~/.zcode/skills/scientific-manuscript-editor
```

---

## 本地检查脚本单独用法（可选）

除了在对话中由 Agent 自动调用，你也可以直接运行 [scripts/manuscript_lint.py](./scripts/manuscript_lint.py) 检查 `.md`、`.qmd`、`.rmd`、`.txt`、`.rst`、`.tex` 与 `.docx`（通常 1 秒内完成）：

```powershell
# 1) 基础机械检查（章节/图表/公式/子图/表注/引文/单位/括号/占位符）
python scripts/manuscript_lint.py manuscript.docx

# 默认检查正文中的括号报数，含单个百分数、样本量和常见统计量。
# 仅在作者明确指定或学科、期刊要求该格式时，按括号内的原文精确放行。
python scripts/manuscript_lint.py manuscript.md --allow-paren "n = 24"
# --strict-parens 还会检查其他非标准括注。脚本不能代替逐项核对比较关系和分母。

# 2) 按当前论文项目配置检查，或叠加补充材料、Highlights、必备声明与双盲门禁
python scripts/manuscript_lint.py manuscript.md --config .manuscript_lint.json
python scripts/manuscript_lint.py manuscript.docx --supplement SI.docx --supplement Raw_Data.xlsx --highlights Highlights.md --require-section "Data availability"
python scripts/manuscript_lint.py manuscript.docx --supplement SI.docx --double-blind

# 3) 只扫 AI 味与跨段重复（可加 --ref 传入 1–3 篇目标期刊原文或缓存基线 JSON）
python scripts/manuscript_lint.py manuscript.md --count-dashes --style-audit --ref references_selected/ --ref-section Discussion

# 4) 从目标期刊范文与投稿指南提取 VENUE-PROFILE.md 与项目配置
python scripts/manuscript_lint.py profile references_selected/ --section Discussion --guide GUIDE.md --out VENUE-PROFILE.md --write-config .manuscript_lint.json --write-baseline .manuscript_lint.baseline.json

# 仅学习版面，或只读对照投稿模板和导出稿的 Word 设置
python scripts/manuscript_lint.py profile --layout-only example.pdf --template form.dotx --venue "Journal" --out LAYOUT-PROFILE.md
python scripts/manuscript_lint.py profile --layout-only --template form.dotx --target submission.docx --json

# 中英文摘要及合章分别提取。旧版或样本内容已变化的缓存需从原文重建对应章节
python scripts/manuscript_lint.py profile examples/ --section 摘要 --write-baseline .manuscript_lint.baseline.json
python scripts/manuscript_lint.py profile examples/ --section "Results and discussion" --write-baseline .manuscript_lint.baseline.json

# 5) 改前后跨格式保真比对（硬核对数字、引文和图表号，支持 .docx 与 .md/.tex 互比）
python scripts/manuscript_lint.py compare before.docx after.docx

# 6) 同时检查讨论中的引文变化，可加 --json
python scripts/manuscript_lint.py compare before.md after.md --citation-section Discussion

# 7) 多格式投稿包终检（支持目录或 .zip/.tar.gz，覆盖 Word/LaTeX/PDF/图件/Excel/ODT/RTF）
python scripts/manuscript_lint.py --submission-pack submission_dir/ --fail-on-placeholders --double-blind

# 查看 Viewer 的项目开关、生效要求和暂用文风参考
python scripts/author_feedback.py --root "<项目目录>" --check
```

在 Viewer「写作经验」启用自动沿用后，写作 Agent 将本项目明确纠正直接记为默认要求，审阅后沿用的表达另记为可调整的文风参考。大改前读取相关原段和决定，改后对照段首段尾。仅记录写法及位置，不收录正文或推定作者接受某个科学结论。详见[反馈流程](references/author-feedback.md)。

[版面学习](references/layout-learning.md)从第一次读样刊开始。常规 `profile` 会定位 PDF 与 Word 中的图表题、注释候选和页面设置。已有期刊档案可另用 `--layout-only` 逐个传入 PDF、DOCX 或 DOTX。核过原页后，将对象、位置、数值、适用条件和作者修正写入一处档案的 `LAYOUT-NOTES` 区。同刊增量扫描保留该区。行文基线 JSON 不保存这些决定。交付前仍需看渲染页，核对表注、分页、图中文字和上下标。

章节对照按去重后的引文标记列出本节新增、本节消失但别处仍有、全文均已找不到的引文。请核对两版命中的标题和范围。任一版未匹配或匹配多个章节时会提示无法比较。该选项不改变全文检查的退出码。编号变化、同名作者或复姓可能影响匹配。即使数量不变，仍须回看原句，确认重要对照、反例和适用条件是否保留，引文是否仍支持对应判断。

<details>
<summary>展开查看：19 份完整内置规范目录、各格式读取边界与仓库维护说明</summary>

### 19 份内置规范（`references/`）

- **意图与论证**：[作者意图访谈](./references/author-intent-interview.md) · [科学推理](./references/manuscript-reasoning.md) · [推理摘要与逐句桥接](./references/reasoning-trace.md) · [科学完整性](./references/scientific-integrity.md) · [双轴审查](./references/scientific-review-axes.md)
- **全章节写作**：[Introduction](./references/introduction.md) · [Methods](./references/methods.md) · [Results 与图表题注](./references/results.md) · [Discussion](./references/discussion.md) · [Title / Abstract / Conclusion 综合](./references/synthesis.md) · [补充材料与附录](./references/supplementary.md)
- **自然度与风格**：[自然度与 AI 风格检查](./references/academic-naturalness.md) · [学术表达保护](./references/academic-protection.md) · [风格来源契约](./references/style-source-contract.md) · [参考文献学习](./references/reference-learning.md)
- **长论文协作与连续性**：[全稿连续性与一致性](./references/continuity-and-consistency.md) · [规划—起草—审查交接](./references/handoff-drafting.md) · [持久化论文上下文](./references/manuscript-context.md) · [跨会话交接包](./references/manuscript-session-handoff.md)

### 格式读取与告警说明

- **`.docx`**：只读 XML 提取正文段落、表格、脚注与尾注，跳过 `<w:del>` 删除修订、域指令代码、批注、公式占位与文末 CRediT 贡献括号，并检查默认生成器元数据与双盲作者属性。
- **`.tex`**：屏蔽 `\begin{document}` 前导言区、`%` 注释、公式环境与引用命令；检查 `\label`/`\ref` 配对、直引号与内嵌 `\bibitem`（外部 `.bib` 由 TeX 工具链核对）。
- **`.pdf` / `.xlsx` / 图件 / 压缩包 / 兼容格式**：`--ref`、`profile` 与 `compare` 支持版面感知只读 `.pdf` 提取；`--supplement` 支持 `.pdf` 与 `.xlsx`；`--submission-pack` 支持投稿目录或 `.zip`/`.tar.gz` 整体终检，覆盖 Word（锁保护/修订/批注/断链图/双盲元数据）、LaTeX（跨子文件 `\label`/`\ref`、缺图与大小写错配、本地路径、编译残留）、PDF（加密/未嵌入字体/空白页/本地链接）、独立图件（DPI/像素/TIFF Alpha/SVG/EPS/图号闭环）、Excel（公式报错/隐藏表/外链/双盲元数据）以及 `.odt`/`.rtf`/`.qmd`/`.rmd`/`.typ` 兼容检查。
- **告警分级**：默认区分 `error` 与 `warn`；`--style-audit` 仅输出位置与频率线索不阻塞，投稿严格检查可加 `--strict` 或 `--fail-on-placeholders`。

### 仓库结构说明

`SKILL.md`、`references/`、`agents/` 与 `scripts/manuscript_lint.py` 为技能本体；`AGENTS.md`、`scripts/save.sh`、`scripts/validate.py` 与 `.githooks/` 为仓库自身维护脚本。需要对某个写作方案做尖锐压力测试时，可明确说“请像 Grill Me 一样挑战这个方案”（普通改稿不会自动触发）。

</details>

---

## 属于「阿杜与猫」科研工作流体系

- 精读文献与防幻觉核验 → [notebooklm-research-workflow](https://github.com/deathcats4/notebooklm-research-workflow)
- 论文起草、审改、翻译与投稿前核验 → **scientific-manuscript-editor**（当前仓库）
- 旧科研图件忠实重建为可编辑 SVG → [reconstruct-editable-figure](https://github.com/deathcats4/reconstruct-editable-figure)
- 论文转为可编辑中文学术 PPT → [scholar-ppt-cn](https://github.com/deathcats4/scholar-ppt-cn)

[查看全部 9 个科研工作流 Skill →](https://github.com/deathcats4) · [B站「阿杜与猫」→](https://space.bilibili.com/13878648)

---

## 许可证

[MIT License](./LICENSE)
