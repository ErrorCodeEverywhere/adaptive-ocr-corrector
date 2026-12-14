# 简体中文与混排校对

在 Skill 目录运行 `python -I -B scripts/document.py input.txt`。默认自动识别汉字，整份文档使用同一路径。纯英文按旧规则处理。对于简体中文和混合文本可显式传 `--language zh` 或 `--language mixed`，强制原英文模式用 `--language en`。混排路径处理汉字和英文词间空格，不调用英文模型重新改写全部英语。日文和繁体未验证。

## 三种模式

- Light 使用本地词频、字形近邻和同文档中独立出现的词组。分词仅用于判断，不会在每个汉字之间插入空格。英文粘连拆分依赖大写边界和已有词表，不能恢复所有全小写粘连。
- Balanced 从词典无法充分解释的位置中抽取少量候选。默认上限为每 16 个可用汉字向上取整，整份最多 128 处。用 `--max-masks` 指定上限，设为 0 关闭模型判断。
- Deep 检查全部通过初筛的可疑位置。模型分数只用于排序和筛选。校对器可能受旁边的错字影响，不应仅凭模型分数接受修改。

使用 `--blocks` 时输入按阅读顺序排列的词块数组。可将任意字段标为 `protected`，或传 0 至 1 的 `ocr_confidence` 和逐码位 `char_confidences`。纯文本 Python 接口以 `protected_spans` 指定左闭右开的字符区间。请明确保护身份信息、命名实体、数值、代码和专有拼写。不要把整行分数复制给每个字。不要把多篇文章或多个识别引擎的读数混在同一份输入里。

输出 `readings` 保留原始输入和候选，`evidence.edits` 给出原文起止位置、建议与依据。纯文本按整份文本计码位，结构化输入按当前块以单空格拼接后的字符串计。候选依据为 han-visual（形近字和词频）、han-document（同文档词语）、han-transfer（跨词共享字形）、han-context（可选语义复核）及 latin-boundary（英文拆词）。同一段含多个修改时逐项查看。新建议不会回写词库。空格、断行和原文可保留，输出包含敏感原文时不要写入日志。

## 本地模型与词表

语义模式需要 numpy、onnxruntime、tokenizers。将 [固定版本中文 BERT](https://huggingface.co/Xenova/bert-base-chinese/tree/18b8e1c8e40928dbaa1f7e7f49a4c64c94f6785b) 的 tokenizer.json 与 onnx/model_quantized.onnx 并排放在受信任的本地目录。用 `--mode balanced --zh-model DIR` 或 `--mode deep --zh-model DIR`。Python 接口传入 `chinese_model=ChineseBert(directory)`。模型在加载前校验 SHA-256，核心包不会自动下载。

轻量词频表从[结巴词典](https://github.com/fxsjy/jieba)筛选并简化，[许可](../scripts/adaptive_ocr/jieba-LICENSE.txt)随包提供。字形近邻根据 Noto Sans SC 和 Noto Serif SC 在本地的字形相似度生成，包中没有字体文件。不要把字形相似误解为同义。
