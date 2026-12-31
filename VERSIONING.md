# Version policy · 版本编号

[简体中文](#中文说明) · [English README](README.md) · [中文主页](README.zh-CN.md)

## Updating the OCR comparison

The current README uses the [b22 paired run](results/Benchmark.md). The historical renderer only updates the two HISTORY reports and associated benchmark files. Validate the archive with `python benchmarks/render.py --check` and check the b22 chart against the recorded counts using the distribution tests. Keep the reader, input size and comparison method explicit. Preserve ties and regressions.

当前首页显示 b22 实测数据。旧图表生成器仅维护历史报告。复测时应保留相同引擎、输入尺寸、放大对照和退步记录。

## Full edition 1.1.0

The final version number for the full edition is **1.1.0**. Lite has a separate release history and stays at 1.0.0. Preserve the original version labels on earlier tests. The preview increment script only handles prerelease numbers.

## Earlier builds

**1.1.0b22** tested [compression and ID safeguards](benchmarks/beta22.md#english) in the [optional b20 mode](benchmarks/beta20.md#english). [b19](benchmarks/beta19.md#english) checks conflicting fields against the unscaled image. The b18 preview compares short PP-OCRv5 readings with the image using character spacing and ink distribution. [b18 results](benchmarks/beta18.md#english). The b17 preview introduced column profiles for short IDs. [b17 tests and limitations](benchmarks/beta17.md#english). The b16 update adopted [MITNC-1.0](LICENSE) for original project material. The b15 update added isolated value checks and a batch priority filter. [b15 results and limits](benchmarks/beta15.md#english). [b14 results](benchmarks/beta14.md#english). [b13 results](benchmarks/beta13.md#english). [b12 results](benchmarks/beta12.md#english). [b11 results](benchmarks/beta11.md#english). The previous [b10 build](benchmarks/beta10.md#english-notes) integrated b5–b9 with b4. The top chart identifies the version actually benchmarked. The b7 build adds opt-in page review to Python and Skill calls. The b6 snapshot added bounded Windows batch concurrency and review based on matching readings.

The early numbers were development milestones. Some appeared in public commits and installable snapshots. The table provides labels for comparing the same artifacts across the documentation. Previous commits, package metadata and recorded measurements retain their original identifiers. The labels do not imply retroactive releases or new measurements.

| Development label | Original identifier | Milestone | 主要变化 |
| --- | --- | --- | --- |
| 0.1.0 | 3.0.0 | Catalog matching | 目录匹配 |
| 0.2.0 | 3.1.0 | Project feedback | 项目词库和纠错记录 |
| 0.3.0 | 3.2.0 | Composite titles | 复合标题匹配 |
| 0.4.0 | 4.0.0 | Python library and Agent Skill | 共享 Python 核心 |
| 0.5.0 | 4.1.0 | Transfer across words | 跨词汇学习 |
| 0.5.1 | 4.1.1 | Index reuse | 索引复用 |
| 0.6.0 | 4.2.0 | Passage review | 整段校对与证据分级 |
| 0.7.0 | 4.3.0 | Optional local vectors | 可选语义向量 |
| 0.8.0 | 4.4.0 | Adaptive ranking | 自适应候选评分 |
| 0.9.0 | — | OCR confidence and independent engine profiles | OCR 置信度与分引擎学习 |
| 0.10.0 | — | Temporary document vocabulary | 单文档临时词库 |
| 0.11.0a1 | — | Balanced review | 按需语义复核 |
| 0.12.0 | — | Simplified Chinese and mixed text | 简体中文与混排校对 |
| 0.13.0 | — | Optional multi-engine review | 多引擎对照与复核 |
| 0.14.0 | — | Local project vocabulary | 项目级上下文学习 |
| 0.15.0 | — | Active review and verified feedback | 主动复核与反馈 |
| 0.16.0a1 | — | Reading order and local retries | 阅读顺序与局部重识别 |
| 0.17.0a1 | — | Columns, tables, code and selective retries | 多栏、表格、代码与按需重读 |
| 0.18.0a1 | — | English context and Python syntax review | 英文语境与 Python 语法复核 |
| 0.19.0a1 | — | Local PNG input and scale selection | 本地图片输入与自动缩放 |
| 0.19.1a1 | — | Margin-aware image preparation | 按边距选择图片处理方式 |
| 0.20.0a1 | — | Local Windows OCR and Tesseract.js image adapters | 本地 Windows OCR 与 Tesseract.js 图片入口 |
| 0.21.0a1 | — | Three local GGUF vision profiles and generation checks | 三种本地视觉模型和输出检查 |
| 0.22.0a1 | — | Local routing, guarded review and VL text formatting | 本地引擎选择、复核保护及排版标记处理 |
| 0.23.0a1 | — | Review priorities, concurrent checks, batch input and setup checks | 复核分级、并行检查、批量识别与安装自检 |
| 0.24.0a1 | — | Independent source evaluation of the frozen 0.23 pipeline | 冻结 0.23 识别逻辑并用新来源验证 |
| **1.0.0rc4** | — | Cross-word learning and optional complete list mode | 跨词学习与可选完整名单模式 |
| **1.0.0rc3** | — | Interactive learning, dictionaries and feedback undo | 图形化学习、项目词库与撤回 |
| **1.0.0rc2** | — | Windows Full Package, portable runtime and setup wizard | Windows 完整安装包、独立环境和安装向导 |
| **1.0.0rc1** | — | First candidate, offline checks and verified snapshots | 首个候选版、离线自检及反馈备份恢复 |
| **0.41.0a1** | — | Small text, quotation marks, Windows runtime and six readers | 小字、双栏引号、Windows 运行环境与六引擎对比 |
| **0.40.0a1** | — | Table text and single-region review | 表格文字和单区域复核 |
| **0.39.0a1** | — | Independent validation of 0.38 | 0.38 独立验证，识别逻辑不变 |
| **0.38.0a1** | — | Heading-aware reading order and table previews | 跨栏顺序与表格符号预览 |
| **0.37.0a1** | — | Selective page splitting | 按需页面分区 |
| **0.36.0a1** | — | Mixed-page segmentation and region routing | 混合页面分区和逐区选择引擎 |
| **0.35.0a1** | — | Opt-in adaptive routing for single crops | 单区域自动选引擎 |
| **0.34.0a1** | — | Six-engine evaluation with unchanged correction logic | 六款引擎补测，纠错逻辑不变 |
| **0.33.0a1** | — | Two-engine numeric review and task-specific comparisons | 双引擎数值核对与分场景对比 |
| **0.32.0a1** | — | Numeric field protection and strict scoring | 数值保护与严格计分 |
| **0.31.0a1** | — | Selective table retries | 表格按需重读 |
| **0.30.0a1** | — | Optional table cell retries and reading order checks | 表格局部重读与阅读顺序检查 |
| **0.29.0a1** | — | Combined review list and held-out page evaluation | 合并复核列表与跨页面验证 |
| **0.28.0a1** | — | Rank withheld English spellings for review | 英文待核候选排序 |
| **0.27.0a1** | — | Optional precision mode for English names | 可选的英文名称严格模式 |
| **0.26.0a1** | — | Contextual review, cross-word transfer and explicit keeps | 上下文复核、跨词迁移与保留反馈 |
| **0.25.0a1** | — | Feedback replay and optional guarded project suggestions | 反馈回放与可选的保守项目校对 |

The earlier 2.1 instructions predate the executable benchmark. E5 denotes a runtime option, not a separate release.

### Historical numbering change (RC4)

Python orders 1.0.0rc4 below 4.x. Use a fresh virtual environment and install from the current source directory with `python -m pip install .`. Verify the version with `python -c "import adaptive_ocr; print(adaptive_ocr.__version__)"`. An existing 4.x version constraint will not select 1.1.0. The Python import and skill name are unchanged. This numbering change does not migrate the learning database.

### Historical proposal for 1.0.0

1. Specify the supported Python API, CLI options, JSON fields and status meanings. Publish a compatibility and deprecation policy.
2. Verify existing databases can be opened, migrated or restored without losing confirmed feedback. Exercise rollback and cross-project isolation.
3. Publish reproducible tests on new data in the supported domains and languages. Compare corrections and new errors against the previous and original baselines under default settings. Document the effect of accepting weaker suggestions separately.
4. Have independent users try installation, correction and retraction. Resolve known release blockers and document failure cases.

Before 1.0, increment the middle number for a feature milestone and the last number for fixes. Reaching a particular 0.x number does not trigger 1.0.

## 中文说明

完整版使用 **1.1.0**，Lite 独立编号并保留 1.0.0。图表和历史记录保留实测版本。此前的 **1.1.0b22** 在 [b20 可选模式](benchmarks/beta20.md)中验证了[压缩恢复和编号保护](benchmarks/beta22.md)。预览版递增脚本不用于正式版本。

上表给旧里程碑增加了开发编号，便于查阅。原始提交、旧安装包和实测记录保留原编号，不补发历史版本。2.1 是更早的文字说明，未参加可执行版本对照。E5 是运行选项。0.8.0 与原 4.4.0 的纠错逻辑相同，不重复计算性能提升。

Python 的版本排序把 1.0.0rc4 排在 4.x 之前。已有 4.x 约束的环境不会把它当成新版。建议新建虚拟环境，进入当前源码目录，运行 `python -m pip install .`。用 `python -c "import adaptive_ocr; print(adaptive_ocr.__version__)"` 检查版本。导入名、技能名和学习数据库格式保持不变。

### 早期的 1.0.0 标准提案

1. 明确支持的 Python 接口、命令行参数、JSON 字段和状态含义，写清兼容与弃用规则。
2. 验证旧数据库升级、恢复、撤回和项目隔离，确保确认过的反馈不会丢失。
3. 在声明支持的语言和场景上使用未参与开发的数据复测。分别报告默认模式与采纳弱建议时的改对、误改、耗时，以及相对上一版和最初基线的变化。
4. 请独立用户完成安装、纠错和反馈撤回，解决已知的发布阻碍，公开仍可能出错的情况。

开发期增加功能时递增中间一位，修复问题时递增最后一位。是否发布 1.0.0 取决于验证结果，不由版本序号自动决定。
