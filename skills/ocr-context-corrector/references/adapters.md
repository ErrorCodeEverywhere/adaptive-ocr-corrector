# OCR Pipeline · 第三方接入与进度 / Adapters and progress

## 当前进度

1.1.0a4 开发预览已完成第 2 步的首批接入方式。第 3 步随第 1 步提前交付，下一项是第 4 步。下面的状态以本地代码和测试为准，GitHub 的已推送版本可能不同。

| 步骤 | 目标 | 当前状态与验收依据 |
|---|---|---|
| 1 | 统一 OCR Pipeline | 已完成。现有引擎、回调和路由器共用 `Pipeline`，保留原读数。 |
| 2 | 第三方 OCR 接入 | 本轮完成。Windows 导入 TXT、JSON、TSV，Python 和命令行支持文件及显式指定的本机服务。 |
| 3 | 独立图像预处理与文字后处理 | 已完成。两者均可脱离 OCR 单独运行。 |
| 4 | 各阶段质量与耗时评估 | 下一步。已有耗时和校对证据，仍需按阶段对照参考答案、误改和速度。 |
| 5 | 根据确认反馈改进处理选择 | 待开发。已有项目词库及撤回能力，尚未按反馈自动选择处理流程。 |

## 已经有识别结果

打开 Windows 的“文字校对 → 导入已有 OCR 结果”，选择 UTF-8 的 TXT、JSON 或 Tesseract TSV 文件。点击“载入文字”，核对内容后再点“校对文字”。覆盖原有输入前会询问。文件不会触发读图、引擎安装或学习。Windows 导入上限为 2 MiB，提取后最多 12,000 个字符。

- 纯文本保留原有换行。TSV 需要 Tesseract 表头，按原词序组合成行。
- JSON 支持 `{"text":"..."}`、字符串数组、`lines` 行列表、Paddle 风格的 `rec_texts` 和 EasyOCR 风格的 `[框, 文字, 分数]` 行。四边形会转为外接矩形。分数须在 0 至 1 之间，TSV 的百分制分数会换算到该范围。
- 对于 `{"data":[{"body":"The optional arqument is missing."}]}`，填写 `data.0.body`。这个路径只查找 JSON 键和从 0 开始的数组下标，不执行表达式。
- 不同引擎的分数口径可能不同。框和分数仅供核查，不直接作为自动改字的依据。批量页面请逐页处理，避免上下文跨页。

~~~python
from adaptive_ocr import Pipeline

export = {"rec_texts": ["The optional arqument is missing."],
          "rec_boxes": [[10, 5, 250, 20]], "rec_scores": [0.82]}
result = Pipeline().correct_result(export)
print(result.raw, result.text)
print(result.recognition.lines[0].box)
~~~

## 已经有本地 OCR 服务

只有 Python 和命令行会在明确指定服务时发起请求。请先确认服务由你控制，并确认它本身的图片处理和传输方式。程序不会扫描端口，不从导入文件读取地址，也不会跟随重定向或自动换引擎。

~~~python
from adaptive_ocr import LocalOCRService, Pipeline

reader = LocalOCRService(8123, path="/ocr", text_path="data.0.text")
pipe = Pipeline(engine=reader, input_format="png", preprocessing="direct")
result = pipe.run("page.png")
print(result.reading, result.text, result.warnings)
~~~

只连接 `127.0.0.1` 上明确指定的端口。默认发送 PNG，接口也可以接收 `{"image":"..."}` 格式的 Base64 JSON。默认读 JSON，纯文本和 TSV 可选。响应上限 2 MiB，默认连接和读取超时为 30 秒。需要其他认证或协议时可传入你自己的 [Python 回调](pipeline.md)。

## Command line / 命令行

~~~sh
adaptive-ocr-pipeline correct output.json --format json
adaptive-ocr-pipeline correct output.tsv --format tsv
adaptive-ocr-pipeline correct result.json --format json --text-path data.0.body
adaptive-ocr-pipeline run page.png --engine local --port 8123 --path /ocr --mode direct
adaptive-ocr-pipeline run page.png --engine local --port 8123 --request-format base64 --response-format json --text-path data.0.text
~~~

Use `python scripts/pipeline.py` in the Skill directory instead of `adaptive-ocr-pipeline`. Use `-` for standard input to `correct`. Use `--text` only when you do not need the audit fields.

## English notes

Three milestones are available in this preview. The shared pipeline and its independent stages shipped together in the previous development build. This build adds external OCR results and a local service adapter. Stage-level quality reporting comes next, followed by learning pipeline choices from confirmed feedback.

**Files.** Choose **Review text → Import an OCR export**. Load a UTF-8 TXT, JSON or Tesseract TSV file, then review the text. The Windows app accepts up to 2 MiB and 12,000 extracted characters. No reader is required. Python also accepts decoded JSON via `parse_ocr_output` and `Pipeline.correct_result`. Supply one page at a time. JSON supports a text field, a string array, line records, aligned Paddle-style arrays and EasyOCR-style triples. Use a dot-separated path such as `data.0.body` for a nested result. Line metadata remains in `result.recognition.lines` and the original decoded payload in `result.recognition.payload`.

**Local services.** The Python and CLI adapters send one POST to a trusted service on an explicit IPv4 loopback port. The request is either PNG bytes or JSON with an `image` field containing Base64. Responses can be JSON, UTF-8 text or Tesseract TSV. No proxy, automatic discovery, redirects or fallback. Check what the receiving service does with images before sending sensitive content. The default socket timeout is 30 seconds and the response limit is 2 MiB. Use your own callable for authentication or a different protocol.
