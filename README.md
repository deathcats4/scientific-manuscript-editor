# 作者主导的学术论文编辑

`scientific-manuscript-editor` 用于中英文科研论文的起草、修改、翻译和审查。
它会同时处理语言、论证和段落组织，并保留作者对科学判断的控制。

## 适合做什么

- 翻译、润色、术语统一和句子修改；
- 检查结果是否支持解释，修复证据到结论之间的推理；
- 起草或重组 Introduction、Methods、Results、Discussion；
- 阅读参考文献，提取事实、术语、推理方式或写作特点；
- 检查全文的术语、数字、论断强度、图表引用和交叉引用；
- 按段落协作，或在投稿前做一次整体检查。

## 新手功能速览：除了润色改稿，直接就能用的 5 项能力

很多新用户只把它当“改英语语法的工具”，其实下面 5 个内置能力都可以**一句话直接触发**（本地校验脚本单次耗时通常在 1 秒以内，改稿时也会自动兜底）：

| 你想解决什么问题 | 对着 AI 直接复制这句就行 | 底层配套能力 |
|---|---|---|
| **1. 普通润色 / 中英互译，同时防 AI 乱加花活** | `帮我润色这段话，不要用长破折号、正文加粗和括号堆数据，保留原有科学结论和引用。` | 默认基线自动防浮夸、禁默认 `—`/装饰性加粗、数据融入主句 |
| **2. 只查 AI 味儿与跨段套话（不改正文）** | `只做一次 AI 味与句式重复扫描，列出具体位置和原因，先别改写我的正文。` | `manuscript_lint.py --style-audit`（查破折号/括号扎堆、句尾分词、跨段重复） |
| **3. 改完长文后，核对有没有顺手改丢数字或引文** | `对比修改前后的两份文件，检查有没有漏掉任何数字、参考文献或图表引用。` | `manuscript_lint.py compare`（跨 `.md`/`.tex`/`.docx` 硬核对数字、引文、图号） |
| **4. 拿 1–3 篇目标期刊实刊原文对齐体例与各节写法** | `先分析这几篇目标期刊范文 Discussion 的句长离散度、连接词基线，以及全篇章节结构、图题表注和引文体例（可附官方投稿指南），生成/更新一份 VENUE-PROFILE.md、快速体检配置和缓存基线；当前初稿是 AI 写的，只保留数据和术语、按目标刊物基线重写。` | `profile`（支持 `--venue`、`--article-type`、`--guide`、`--write-config`、`--write-baseline`、`--target-role`；按章节无损合并，不覆盖已有章节与手写笔记） |
| **5. 给当前论文项目配一套专属机械体检门槛** | `按目标期刊要求，帮我在当前项目生成一份 .manuscript_lint.json 体检配置，并把我们的核心术语加入白名单。` | `profile --write-config` 或按指南自定义中/英文摘要字数上限、禁长破折号、禁 `~`、严格防括号、术语白名单与单位变体组 |

## 怎么开始

直接描述你的任务，不必先记住 skill 的内部术语。例如：

```text
把这段 Discussion 改得更清楚，保持我的科学判断和引用不变。
```

```text
先检查下面的机制解释是否被结果支持，指出问题后再决定要不要改写。
```

```text
只改语言，不改变数字、引用、论断强度和段落结构。
```

如果你不知道该怎么提问，可以这样说：

```text
我不知道这段适合怎么处理。请给我三种相关路线、各自会交付什么，
再给出下一条最有效的请求。
```

技能会根据已有材料给出相关路线。任务已经明确时直接执行；只有描述了处境却没有
交付目标时，才先推荐路线并等你选择。

对于实质性段落或章节修改，默认会先给出一份简短的“推理摘要”：读者终点、证据角色、
证据到结论之间的必要推论，以及逐句之间的真实关系。它不是模型私密思维链，而是可以对照
原文、图表和文献逐项核对的论证记录。只有你明确说“只给修改稿”或要求 manuscript-only 输出时，
才不把摘要放进交付结果；同样的逻辑检查仍会执行。

自然度规则也分两个阶段使用：起草时约束段落角色、句式和证据对应的措辞，成稿后再检查跨句、跨段才会出现的重复表达和重复结构。

常见入口：

| 你的问题 | 适合的处理 |
| --- | --- |
| “这句话英文不自然” | 局部语言编辑 |
| “这段机制解释是否过度” | 证据与论断强度审查 |
| “帮我写 Discussion” | 恢复论证基础后起草 |
| “用这篇论文学习写法” | 确认文献角色后提取可迁移的写法 |
| “全文投稿前检查” | 跨章节一致性和交付前检查 |

## 工作方式

技能先阅读你提供的正文、图表、方法、笔记和已确认的修改决定，再选择处理深度：

| 深度 | 适用情况 |
| --- | --- |
| 局部编辑 | 句子、段落、翻译、术语或图表引用 |
| 实质性修改 | 重建推理、组织证据、重写段落或章节 |
| 全文综合 | 投稿检查、跨章节一致性、标题—摘要—结论协调 |

如果材料足够，直接完成任务。材料恢复后仍有会改变交付内容的科学选择，才会询问作者。
问题会分轮提出，并说明每种选择的后果。

对于多章节、全文、跨会话或作者明确要求保留上下文的任务，可以在论文项目中维护一个
轻量的 `MANUSCRIPT-CONTEXT.md`。它把观察、解释和作者决定分开记录，并保留来源：
当前稿件的立场记为 `working`，作者明确接受的判断才记为 `accepted`，未接受的建议记为
`provisional`。作者接受某个解释不等于证据已核实。普通编辑仍按当前稿件执行，不需要逐条重新确认。
文件只保留影响后续修改的术语、科学状态、证据角色、论断边界和未决选择，不替代原始材料。

普通任务仍使用一次整合审查。对于机制或因果解释、摘要或结论修改、全文或投稿级任务，
技能内部会先过证据闸门，再分别检查科学忠实度与论证/体裁质量，最后整合复核。你也可以直接说：
“请做双轴审查，分别检查科学忠实度和表达质量。”这时结果会分成两个部分；不要求时不会增加额外的
agent 或重复流程。

作者决定机制、因果关系、证据角色、结论强度和贡献定位。技能负责整理论证和表达，
不会把参考文献中的事实、机制或结构直接写成作者自己的内容。

写作组织服从科学内容、读者需要以及作者或期刊的明确要求。技能仍要求讲清研究理由、
识别核心发现和证据角色、逐句检查证据—推论—结论链条、检查段落是否推进理解，并用论证图安排顺序；这些规划不要求
每段套用相同的开头、展开和收尾。有作用的主题句、过渡、总结和并列结构可以保留，
不会为了“去模板化”而强制删去或刻意换句式。图表标题和图注遵循 Results 中的专门规范。

重写整个小节时，还会检查高频表达、句式骨架、段落角色和收尾方式是否形成重复模板。
例如 `is consistent with` 只有在表达“相容/一致”关系时才使用，不能作为所有推论的通用替代；
如果多个段落都重复“总起—数据—推论—总结”，优先调整段落的科学任务和推进关系，而不是机械替换同义词。

## 文献和检索

一篇参考文献可以作为：

- 事实或引文支持；
- 术语和概念来源；
- 推理参考；
- 写作风格样本；
- 作者指定的比较对象。

新文献检索需要明确授权。获得授权后，会核对来源的可比性、记录状态和具体结论；
有争议的机制也会检索可能削弱或限定该机制的证据。没有检索授权时，文字保持在已核实材料的范围内。

## 大段起草和全文翻译

句子、单段和局部翻译通常在一个上下文中完成。多章节、投稿级修改或长对话中的大任务，
也不按篇幅自动拆分。只有旧稿或过程信息会干扰当前起草、相互依赖的证据或跨章节决定需要
单独协调，或作者明确要求独立写作与审查时，才拆成规划、写作和审查。只要求提纲或检查点时，
先交付该内容，不自动启动写作。

多章节或全文翻译交付前，会检查术语和模态统一、标题—摘要—结论一致，以及图表和交叉引用。
作者要求逐段确认时，按段落推进。

## 交付前检查

- 句子级：含义、术语、数字、引用和模态；
- 段落或章节级：证据关系、必要推理、段落承接和重复；
- 全文级：术语、数字、论断强度、图表和交叉引用；
- 删除或合并后：图表、公式、补充材料、脚注、附录、标签和题注仍然有效。

段落和小节以完成科学功能为准，不要求每段加总结句。处理重复内容时，先看当前作者立场和
证据正确性，再看术语一致性，最后才用具体程度决定取舍；无法判定的冲突会保留并说明。

如果你要求“只给修改稿”，只返回修改后的文本，除非存在一个必须回答的阻塞问题。

完整规则见：

- [作者意图访谈](references/author-intent-interview.md)
- [科学推理](references/manuscript-reasoning.md)
- [推理摘要与逐句桥接审查](references/reasoning-trace.md)
- [科学完整性](references/scientific-integrity.md)
- [文献学习](references/reference-learning.md)
- [交接式起草](references/handoff-drafting.md)
- [持久化论文上下文](references/manuscript-context.md)
- [论文跨会话交接](references/manuscript-session-handoff.md)
- [科学审查双轴](references/scientific-review-axes.md)
- [自然度与 AI 风格检查](references/academic-naturalness.md)
- [补充材料与附录](references/supplementary.md)

如果你希望对一个方案进行连续、尖锐的压力测试，请明确说“请像 Grill Me 一样挑战这个方案”。
普通论文任务不会自动进入完整 Grill。

## 仓库说明

`SKILL.md`、`references/` 和 `agents/` 是技能本体。`AGENTS.md`、`scripts/`、
`.githooks/` 和 `CHANGELOG.md` 是仓库自身的维护协议（变更记录、提交规范、
部署脚本），与技能的使用无关。

## 安装

### Codex

PowerShell：

```powershell
git clone https://github.com/deathcats4/scientific-manuscript-editor.git "$env:USERPROFILE\.codex\skills\scientific-manuscript-editor"
```

macOS 或 Linux：

```bash
git clone https://github.com/deathcats4/scientific-manuscript-editor.git ~/.codex/skills/scientific-manuscript-editor
```

### ZCode

PowerShell：

```powershell
git clone https://github.com/deathcats4/scientific-manuscript-editor.git "$env:USERPROFILE\.zcode\skills\scientific-manuscript-editor"
```

macOS 或 Linux：

```bash
git clone https://github.com/deathcats4/scientific-manuscript-editor.git ~/.zcode/skills/scientific-manuscript-editor
```

安装后重新启动工具，或重新加载 skills。

仓库内的 `scripts/save.sh` 会把已提交版本同步到存在的 `~/.agents/skills/`、
`~/.codex/skills/`、`~/.zcode/skills/` 和
`~/.gemini/config/plugins/academic-pack/skills/` 目录。保存前需要 Python 3.9+ 和 PyYAML，
会检查本次待提交版本的 YAML 元数据、description 长度和本地 Markdown 链接。
校验失败会在修改变更记录、暂存、提交和部署前停止；这些检查不评估实际写作效果。

### 机械卫生扫描

需要对稿件做只读的机械体检、文风信号扫描或改后保真核验时，可以运行 [manuscript_lint.py](scripts/manuscript_lint.py)（通常 1 秒内完成，已适配 Windows 默认控制台 UTF-8 输出）。脚本支持 `.md`、`.qmd`、`.rmd`、`.txt`、`.rst`、`.tex` 与 `.docx`（自动跳过 Word 临时锁文件 `~$*.docx` 及文末 CRediT 作者贡献声明中的姓名/分工括号）：

```powershell
# 1) 默认跨学科通用硬检查（含正文装饰性加粗 / 段首加粗冒号 warn 提醒；支持 Markdown、LaTeX 与 Word .docx）
python scripts/manuscript_lint.py manuscript.md
python scripts/manuscript_lint.py manuscript.docx
python scripts/manuscript_lint.py manuscript.docx --supplement Supplementary_Information.docx --supplement Raw_Data.xlsx
python scripts/manuscript_lint.py manuscript.tex

# 2) 叠加期刊与作者风格开关，或读取单篇论文的项目配置文件（含 Highlights、必备声明与双盲门禁）
python scripts/manuscript_lint.py manuscript.md --config .manuscript_lint.json
python scripts/manuscript_lint.py manuscript.md --strict-parens --no-em-dash --no-tilde --max-abstract-words 250 --highlights Highlights.md --require-section "Data availability" --forbid "TBD_TERM"
python scripts/manuscript_lint.py manuscript.docx --supplement SI.docx --double-blind

# 3) 文风与参考基线审计（整节/全文改写建议默认随同运行；屏蔽代码块、表格、公式、引文与参考文献列表，定位破折号/括号聚集、符号链、Tier-1/2 风格词、套话支架、跨段 N-gram 重复及相对参考稿的多维漂移）
python scripts/manuscript_lint.py manuscript.md --count-dashes --style-audit `
  --unit-variants 'mg/L|mg L−1|mg l-1' `
  --ref references_selected/ --ref-section Discussion `
  --ignore robust

# 4) 提取可复用期刊与分节档案（按章节无损合并到 VENUE-PROFILE.md，导出快速机械配置 .manuscript_lint.json 与可选缓存基线 .manuscript_lint.baseline.json；投稿指南建议同时由 AI 精读确认）
python scripts/manuscript_lint.py profile references_selected/ --section Discussion --venue "Target Journal" --article-type "Research Article" --target manuscript.md --target-role content-only --guide GUIDE-FOR-AUTHORS.md --out VENUE-PROFILE.md --write-config .manuscript_lint.json --write-baseline .manuscript_lint.baseline.json

# 5) 改后保真门控与改稿偏好提取（大段重写后默认随同运行；支持跨载体，例如 .docx 与 .md 互比；硬核对数字、引文、图表号，软提示否定/方向/情态偏移与候选写作偏好）
python scripts/manuscript_lint.py compare before.docx after.docx
```

载体读取均为只读。`.docx` 通过 XML 读取段落、表格、脚注和尾注，跳过修订删除、域指令和审阅批注。`.tex` 屏蔽导言区、注释、公式和引用命令，内嵌文献表可核对引用键。外部 `.bib` 由 TeX 工具链核对。PDF 优先用 `pymupdf` 按版面重建阅读顺序，备用的 `pypdf` 按文本顺序合并断行。普通目录扫描自动跳过 PDF 及技能产物文件（`VENUE-PROFILE.md`、`MANUSCRIPT-CONTEXT.md`、`AUTHOR-VOICE.md` 等），`profile` 和 `--ref` 可读取 PDF 目录或 `--write-baseline` 生成的缓存基线 JSON（不要把 `VENUE-PROFILE.md` 传给 `--ref`）。`.doc`、`.odt`、`.rtf` 需先导出为支持的格式。

`profile` 逐篇列出提取后端、命中标题、逐篇指标与离散区间，并按章节区块无损更新 `VENUE-PROFILE.md`（再次运行其他章节或同节重跑时保留其他章节与人工笔记，除非传 `--force`）；同时提取全篇结构与格式快照（各节标题树、摘要词/字数、是否合并 Results and discussion、图题/表注样式与样本、图号/公式/引文格式、英美拼写倾向、文末声明清单，以及只含快速机械规则的 `.manuscript_lint.json`）。官方投稿指南以 AI 直接阅读并与作者确认为主，`--guide` 仅作快捷预检。指定章节后，参考集全部缺节或目标稿缺节时会输出诊断、跳过差值并返回状态码 1；省略 `--target-role` 时保持 `unset`，不会静默假设初稿角色。段界失真时，报告标明每段句数不可用。使用 `VENUE-PROFILE.md` 时按论证功能配对范文和草稿段落，弱化词频率仅作信息参考（不触发风格漂移报警）；经作者明确确认适用范围的跨论文个人偏好可独立记入可选的 `AUTHOR-VOICE.md`。

扫描默认区分 `error` 与 `warn`（占位符默认为 `warn`，投稿门禁可加 `--fail-on-placeholders` 升为 `error`；`--max-abstract-words` 同时支持英文词数与中文字符数校验；`--style-audit` 仅输出位置与频率线索作为 `warn`，不打分也不阻塞，加 `--strict` 可将全部 `warn` 视为失败）。传入 `--ref`（支持 PDF/文本范文或缓存基线 JSON）加 `--ref-section` 时，所有对比项（Tier-2 词、连接词、句长、括号/破折号密度）均严格限定在目标稿的对应章节范围内，不跨节误报；未传 `--ref` 时 Tier-2 词仅在同段共现时提示；可用 `--watch` / `--ignore` 增减自定义词。单位变体必须由用户显式提供候选组，工具只报告共存形式，不判断换算是否正确，也不会自动改写文件或替代科学逻辑审阅。
