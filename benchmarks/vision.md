# Local vision OCR · 本地视觉模型测试

[Setup / 安装](../skills/ocr-context-corrector/references/vision.md) · [Paired counts / 同图计数](vision-500.json) · [Previous evaluation / 上版评测](README.md)

**0.21.0a1 · 2026-12-14.** Each engine reads a single, tightly cropped English paragraph. The reference is the visible text of the source webpage. No engine receives the answers. The model profiles are optional. PP-OCRv5 remains the default for the image CLI.

每张图只包含一段紧裁的英文正文。参考答案取自网页的可见原文，识别阶段不读取答案。三个新模型按需启用，图片命令行仍默认使用 PP-OCRv5。

## How to read the chart · 如何看图

The cards show overall accuracy on 419,574 reference letters and digits across 1,500 screenshots. Higher is better. Changes are percentage points relative to PP-OCRv5 in 0.20, calculated before rounding. Below, each pair of bars compares one engine before and after processing. The desktop chart gives that difference in percentage points. The last column counts reviewed paragraphs with no letter or digit errors.

图顶显示三档综合正确率，越高越好。分母为 1,500 张截图中的 419,574 个参考英数字符。右侧数字是相对 0.20 的 PP-OCRv5 提升或下降的百分点，按未舍入的正确率计算。下方每对长条比较同一引擎处理前后的正确率，桌面图还列出两者相差的百分点。末列统计增强后英数字符全部正确的段落数。

| Configuration / 方案 | Character edits / 英数错误数 | Exact / 英数全对 | Strict accuracy / 严格正确率 |
| --- | ---: | ---: | ---: |
| 0.20 PP-OCRv5 + line retries | 881 | 1,019 / 1,500 | 99.112% |
| 0.21 GLM-OCR | 116 | 1,426 / 1,500 | 99.349% |
| 0.21 Qwen3-VL-2B | 787 | 1,242 / 1,500 | 99.412% |
| 0.21 PaddleOCR-VL-1.8 | 3,033 | 1,263 / 1,500 | 98.416% |

GLM reduced the aggregate error count, but 32 previously exact crops gained errors. Qwen had the best strict character accuracy. PaddleOCR-VL sometimes emitted formatting commands that the scorer counted as extra text. At 50% scale, 129 raw GLM and 170 raw Qwen responses reached the output limit. Repetition raised their raw error rates above 100%. No response reached that limit after enlargement.

GLM 的总错误数下降，但有 32 张原本全对的截图出现了错误。保留大小写和标点后，Qwen 的字符正确率最高。PaddleOCR-VL 有时会输出排版命令，评分时这些命令按多余文字计入。50% 小字原图中，GLM 有 129 张、Qwen 有 170 张达到生成上限，重复输出使原生错误率超过 100%。放大后两者均未再触及上限。

## What changed · 改动

We selected the presets in the [50-passage pilot](model-study.md). GLM-OCR and Qwen3-VL use bicubic enlargement to twice the original dimensions and a 32-pixel white border on each side. PaddleOCR-VL retains the original image. The preview checks for truncation, repeated sequences, empty output and numeric lookalikes. The English reviewer runs on usable responses. No other model rewrites the result.

在 50 段试测后固定处理方式。GLM 和 Qwen 使用双三次插值放大两倍，四周各加 32 像素白边。PaddleOCR-VL 保持原尺寸。首遍输出经过异常检查及英文复核。触及生成上限、空白或重复的结果仍计入评分。对同一画面的重复调用只保留一次识别，避免把重复运行的波动算作校对收益。

## Paired evaluation · 同图测试

- 250 passages from 48 [Python 3.13 documentation](https://docs.python.org/3.13/library/) pages and 250 passages from 27 [Project Gutenberg](https://www.gutenberg.org/) books. The same crop bounds were used at Chrome device scale factors 1, 0.75 and 0.50.
- Each scale has 139,858 alphanumeric and 146,373 non-whitespace reference characters. The three scales reuse the same passages. The first 50 passages informed the presets. The other 450 were already used to evaluate 0.20. No claim of independent release validation is made.
- The baseline uses the frozen 0.20.0a1 prediction on each identical image, with PP-OCRv5 mobile, English recognition and local line retries. The chart also shows the earlier Windows OCR and Tesseract.js runs with Paddle retries. Compare columns within the same row to measure preprocessing and review. Comparing a new profile with 0.20 also changes the underlying model.
- Each new profile ran on local [llama.cpp b13171](https://github.com/ggml-org/llama.cpp/releases/tag/b13171) with Vulkan, temperature 0, seed 42, 384 output tokens and 2,048 context tokens per slot. See [model revisions, hashes and prompts](../skills/ocr-context-corrector/references/vision-models.json). The Qwen profile is the 2B Instruct model. This test does not cover the larger Qwen models or a full-page document parser.
- We sum per-image Levenshtein distances and divide by total reference characters. The primary metric applies NFKC and case folding, then keeps ASCII letters and digits. Strict scoring removes whitespace only. Accuracy is one minus character error rate, floored at zero. Repetition can cause more edits than there are reference characters. The exact count requires zero edits across the entire paragraph under the primary metric.

每档包含 250 段技术文档和 250 段英文书籍，对应 48 个文档网页和 27 本书。三种渲染比例重复使用相同段落和裁切位置。首批 50 段参与了预处理选择，其余 450 段也已用于 0.20 回归测试，仍需全新来源验证。0.20 的基线取自相同图片的已存结果，以 SHA-256 校验。比较同一模型的原图与增强结果，可观察图片处理和文字复核的合计作用。与 0.20 比较时，底层模型也发生了变化。

主指标对每张图做 NFKC 归一化及大小写折叠，只保留 ASCII 字母和数字。严格指标仅去空白。逐图编辑距离相加后除以总字符数得到错误率，正确率为 1 减错误率，最低显示零。重复输出会使编辑数超过参考字符数。英数全对要求整段没有任何英数差异。

## Rebuild · 复核

The public data contains only frame hashes, character counts and distances. In each model array the fields are direct edits, edits before text review, edits after text review, strict direct edits, strict reviewed edits, direct length-limit flag and reviewed length-limit flag. Check the field order in the JSON header. The commands below rebuild and verify the tables and SVGs from counts. They do not run any model.

公开数据只包含图像哈希、字符和编辑计数以及触及生成上限的标记。各字段顺序见文件头。以下命令从计数重新生成并检查图表，不会启动 OCR 或下载模型。

~~~sh
python benchmarks/render.py
python benchmarks/render.py --check
~~~
