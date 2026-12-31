# Feedback replay · 反馈回放

[Guarded project review / 保守策略](../skills/ocr-context-corrector/references/guarded.md) · [Counts / 汇总计数](learning.json) · [Earlier image benchmark / 图片处理对照](independent.md)

**0.25.0a1 · 2026-12-15.** The study uses simulated corrections from source text. It measures a particular sequence of labels, not the behavior of real users over time. Different image sizes repeat the same underlying text. The guard is optional and leaves the existing default intact.

本轮从源文字与实际 OCR 结果生成模拟反馈。读数来自真实引擎，反馈没有逐条经过用户确认。不同尺寸复用同一段文字。这次只验证固定顺序的反馈回放，不能代替长期跟踪。

## Three sets / 三组材料

1. **Prose.** We reused 0.24 readings. A deterministic split assigned 320 passages to training and 180 to evaluation by webpage, section or extension. All sizes of a passage stayed on one side. We derived 1,937 accepted glossary entries from training references. The held-out passages were previously used for image benchmarks. Reference-derived feedback used lowercase single-edit substitutions or one-letter omissions and insertions aligned to a source word. Tesseract.js had 587 eligible occurrences. We used 500. GLM-OCR had 61, so its curve ends at 61. All labels in this set came from native input.
2. **Project names.** We rendered 210 initial training panels and 96 evaluation panels with invented English-like names. Training feedback requires a matching category and a name within two edits of the reference. Each panel contains eight rows, two cue/name pairs per row. The 192 names have four equal buckets by prior exposure in the training text and inclusion in the static glossary. Each test panel draws four names per bucket. Some training names never generated feedback. GLM had 475 eligible labels, so we rendered 40 more training panels only for GLM and appended the first 25 eligible events in fixed order. No held-out panel or row went into training.
3. **Near-neighbors.** We froze the guard before rendering 32 additional panels with new combinations, including names differing by one letter from catalog entries. No new learning occurred on these images. The additional challenge uses the same generator and typography. It cannot estimate prevalence in real projects.

普通文档以来源单元拆分，320 段用于训练，180 段用于测试。测试文字没有进入反馈或静态词库的生成过程。GLM 只能得到 61 条符合条件的原图反馈。项目名称为模拟场景，使用 192 个虚构名称，按是否在训练中出现、是否列在词库分四组。每张测试图各取 4 个名称，共 16 个。第一轮 GLM 有 475 条可用反馈，再补 40 张仅训练的图片，从中取 25 条，测试图不变。保守规则固定后，另用 32 张新面板测试相近名称。

## What the columns mean / 比较方式

All three sets use 100%, 75% and 50% render sizes for testing. The two project experiments use real GLM-OCR Q8_0 and Tesseract.js English predictions. Training panels use 50% size. Each engine uses only its own errors. For names we prefer processed training readings, then supplement from native inputs when needed, without reusing a label position. GLM's 500 corrections include 99 processed and 401 native inputs. All 500 Tesseract corrections come from processed inputs. A feedback count is an occurrence count, not the number of unique words.

| Mode | English | 中文 |
| --- | --- | --- |
| A | Original image, first reading | 原图直读 |
| B | One reading after bicubic 2× enlargement and 32 px white margins | 两倍放大并在每边加 32 像素白边 |
| C | B with a frozen glossary | B 加静态项目词库 |
| D | B with confirmed examples, no imported glossary | B 仅加模拟确认记录 |
| E | B with both sources and active transfer | B 加词库、反馈和主动迁移 |
| F | Same as E with active transfer disabled | E 关闭主动迁移开关，仍保留基础词库匹配 |
| G | E with the optional guard | E 启用保守策略 |

The headline scores use ProjectResult.project_text to isolate the project layer. The local report also scores ProjectResult.text after generic document review. The main metric sums character Levenshtein distances after case folding and NFKC normalization, keeping ASCII letters and digits. One minus this rate gives accuracy. Word slots are aligned separately for diagnosing repeat errors and false corrections. Ambiguous word boundaries make slot attribution approximate.

各阶段按相同测试图配对。主表计项目层输出，另列通用文档复核后的结果。英数正确率按逐图编辑距离总和计算，忽略空白、标点和大小写。按词统计改对与误改时，使用确定性最小编辑距离对齐。分词有歧义，因此按词归因只能作为诊断。

## Findings / 结果

- In 288 project-name screenshots, Tesseract repeated 154 exact error/target pairs found in its 500 simulated corrections. The glossary alone left 97 of those slots wrong. The combined policy left one. The same 96 test panels occur at three sizes. These counts are occurrences, not unique names.
- For each engine, 1,152 test slots used new names already listed and another 1,152 used new names absent from the catalog. Neither group gained any correct slots from E relative to C after 500 labels. The benefit was concentrated in names the system had already encountered.
- On GLM project panels, the glossary alone increased errors from 44 to 476. Learning reduced this to 226, still above 44. The guard reduced it to 32. On the separate near-neighbor set, the guard instead increased errors from 34 to 44. A matching cue cannot identify every near-duplicate name.
- Ordinary prose did not show a consistent gain after preprocessing. Common valid words could be changed into other valid words. Use confirmation for ambiguous names. The guard does not make automatic acceptance safe.

Tesseract 名称组的 154 个重复错词位置中，词库处理后仍错 97 个，加入反馈后仅剩 1 个。两款引擎在从未参加训练的新名称上，相对于静态词库都没有额外改对词位。GLM 的不完整词库会把陌生名称替换成近似的已知名称。保守策略在开发集从 44 降到 32 次字符错误，但在另设的近似名称挑战组从 34 增到 44。一般正文没有稳定收益。请保留原文供确认。

The public package contains aggregate counts only. Run `python benchmarks/render.py --check` to verify the chart. The local study stores reference text separately from model input, with isolated SQLite databases for simulated feedback. No private user history or external OCR service was used.
