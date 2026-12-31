# OCR Pipeline · Keep your reader / 保留已有 OCR

[中文](#中文使用说明) · [Reader setup / 已有引擎](image.md) · [Review flags / 复核提示](mixed-page.md)

[Import OCR files and use local services / 导入识别文件与接入本机服务](adapters.md)

[Windows 共享复核 / Shared Windows review](shared-review.md)

## Compression and tiny glyphs (b22)

In the single-image Windows view, Compare IDs optionally checks the b21 rendering with the same reader and retains b21 on disagreement. This can add one OCR call. Check the original image even if both agree. Neither the CLI nor the normal single-pass path enables a second read.

The optional small-text view uses local pixel filters for weak, compressed or coloured strokes. It never requests another engine. The plan records the selected view. Check `plan.horizontal_scale or plan.scale` for the horizontal factor and use `plan.source_box()` for coordinate mapping. A JPEG-like block pattern is a heuristic. Check the original before relying on digits or punctuation.

## Choose where to start

| You have | Call | What runs |
|---|---|---|
| A screenshot and an existing OCR app | `preprocess_image(source)` | Prepare pixels only. Save a PNG for your app. |
| OCR text or a clipboard export | `postprocess_text(text)` | Review text locally with no reader or image dependencies. |
| A configured reader or callable | `Pipeline(engine=reader).run(source)` | Use the supplied reader, preserve its response, then review the text. |

No stage installs a reader or discovers an alternative. A router you explicitly pass retains its own configured routing rules. If you supply an external callback that sends data elsewhere, its own privacy rules apply.

### Prepare an image without OCR

~~~python
from adaptive_ocr import preprocess_image

prepared = preprocess_image("page.png", mode="auto")
prepared.save("prepared.png")
print(prepared.plan.reason, prepared.elapsed_ms)
~~~

Use a local single-frame PNG path, PNG bytes, a Pillow image, or a uint8 grayscale or BGR array. Transparent areas are composited on white. The input and output are limited to 16 million pixels each. The result contains a BGR array in `image`, PNG bytes via `png()` and an `ImagePlan`. Use `plan.source_box(box)` to map coordinates to the source. Saving requires a new .png path. Install the image extras for this stage.

- `auto` selects the original size, a white border or 2× enlargement from the ink height and margins. No OCR or line review takes place. A clear page may remain the same size.
- `small-text` is opt-in for cropped English UI text. It accepts PNG and JPEG paths or bytes, estimates glyph size, selects one view and flags the result for review. Use `Pipeline(reader, preprocessing="small-text", correction=False)` or `adaptive-ocr-pipeline prepare original.jpg prepared.png --mode small-text`. No OCR runs during preparation. Use the original image for direct comparison. JPEG file coordinates refer to the EXIF-oriented image. The mode does not enable project learning.
- `windows` applies the small-text filters for a single block when appropriate. This is not page segmentation. Inspect digits and symbols after sharpening.
- `direct`, `pad` and `enlarge` request original size, a 32-pixel white border, or 2× followed by that border.

### Review text without OCR

~~~python
from adaptive_ocr import postprocess_text

out = postprocess_text("The optional arqument is missing.")
print(out.raw, out.text)
for edit in out.findings:
    print(edit.start, edit.end, edit.raw, edit.proposed, edit.status)
~~~

Use `protected_spans=[(start, end)]` for literal ranges. Indices count Python characters from zero and exclude the end. Supply a configured `Corrector` with `corrector=project` to use existing project vocabulary and confirmed feedback. An explicit keep takes priority over general English review. No feedback is recorded by reviewing a reading.

### Run an existing engine

~~~python
from adaptive_ocr import Pipeline

def enhance(existing_ocr, source):
    pipeline = Pipeline(engine=existing_ocr, input_format="bgr")
    result = pipeline.run(source)
    return result.raw, result.text, result.warnings
~~~

| Reader interface | Integration |
|---|---|
| Function, `read`, `readtext` or `recognize` | Receives a BGR array by default. Callbacks also accept `input_format="rgb"`, `"pil"`, `"png"` (bytes) or `"path"` (temporary PNG removed when the callback returns). |
| Existing Python workflow handling its own inputs | `Pipeline(engine=existing_ocr, preprocessing=False)` passes the original argument to the callback. This also works with a path or document that the callback understands. |
| Output | Return a string, a list of strings, a list of (box, text, confidence) triples, or an object or mapping with a string `text` field. Supply `extract_text=lambda result: result["payload"]["value"]` for other results. A positional `predict` method can use this extractor too. |
| Initialized Paddle-compatible predictor or line adapter | A predictor returning aligned boxes, texts and scores via `predict(input=...)`, or a `read_lines` adapter returning OCRLine objects, can be wrapped with `OCR(reader)`. |
| Configured `OCR` instance | Auto mode respects the existing reader configuration. Pass `preprocessing=False` to request direct mode. An already prepared frame goes through direct mode once. |
| Configured `OCRRouter` | Call with an unprocessed page and default preprocessing. The router owns page splitting and any retries. Pass `strict_review=True` to `run` for stricter router warnings. |

`Pipeline` never closes a reader or a supplied project. To avoid an extra resize, pass a `PreparedImage` directly to `run` instead of its array. The result retains `recognition` (the original response), `raw` (original OCR string), `reading` (input to correction), `text` (preview), `findings`, `warnings`, `review_required`, `plan` and `timings_ms`. Findings and protected spans refer to `reading`. A router keeps the individual plans inside its regions. Native reader or router preparation is timed inside OCR. `correction=False` skips the final review while keeping the reader's own preview and warnings.

### Learn only from explicit feedback

~~~python
from adaptive_ocr import Corrector, Pipeline

with Corrector("menu", db_path="menu.sqlite3") as project:
    pipe = Pipeline(corrector=project, learning=True)
    record = pipe.learn("MISQ", "MISO", cues=["soybean"], source="user")
    print(pipe.correct_text("Check the soybean MISQ recipe.").text)
    pipe.retract(record)
~~~

This example writes a local database. Without a supplied project, `learning=True` creates an in-memory project. Use a context manager to close it. Review alone never promotes a prediction into a label.

## 中文使用说明

b22 源码版仍使用原有小字开关。桌面固定 Windows OCR 单图可额外选择“编号对照”。两图处理结果相同时只读一次，否则额外读取一次。任何全文分歧均保留 b21 全文，新结果单列，不会把任一读数视为业务真值。命令行及普通模式不会自动二读。小字模式的含数字或明显大写编号行跳过自动文字修改。程序按像素线索判断是否存在压缩损伤，可能误判。处理后的横向和纵向倍率有时不同，请使用 `plan.source_box()` 还原坐标。压缩图须回看原件核实数字和标点。

**可选小字增强**。固定 Windows OCR 时，在单图页勾选“小字增强”。切换时若已选图会重新读取，关闭后回到原来的流程。该选项仅在当前页面生效，不更改自动模式或桌面批处理。仅需图片时在“图像预处理”中选择“小字增强”。命令行 prepare、run、batch 可用 `--mode small-text`，不与 shared 复核叠加。支持 PNG 或 JPEG 路径和字节，坐标按方向校正后的图片计算。建议裁出一块英文文字，保留原图并核对符号、数字与编号。

- **只处理图片**。在 Windows 界面打开“图像预处理”，选择、拖放或粘贴一张 PNG，选处理方式，点“预处理”，核对前后图片并保存。无需配置 OCR。原图清晰时自动模式可能不改变尺寸。Windows 小字模式适合单块正文，不拆分整页。
- **只处理文字**。已有识别结果就打开“文字校对”。命令行和 Python 的文字校对可独立运行，不需要图像库。原文、建议和位置都会保留。需要保留原样的内容可用 `protected_spans` 指定字符区间，左闭右开。
- **接入现有系统**。把已初始化的引擎或回调交给 `Pipeline`。回调接收的默认格式为 BGR 数组，也可指定 RGB、Pillow、PNG 字节或临时文件路径。原程序已有图像处理时，设置 `preprocessing=False`，把原始输入交给回调。只需要引擎读数时用 `correction=False`。接入外部服务前自行核对数据去向。
- **项目学习**。传入原有 `Corrector` 可复用已确认的拼写和词库。只有显式调用 `learn` 才记录反馈。未指定项目时，开启学习只保存在内存里。可以撤回记录。调用方负责关闭自己传入的项目和引擎。

### Command line / 命令行

From the Skill directory, run one of these commands. An installed wheel provides the equivalent `adaptive-ocr-pipeline` command. 在 Skill 目录内运行下列命令。安装 wheel 后可将 `python scripts/pipeline.py` 换成 `adaptive-ocr-pipeline`。

~~~sh
python scripts/pipeline.py prepare input.png output.png --mode auto
python scripts/pipeline.py correct result.txt
python scripts/pipeline.py correct - --text
python scripts/pipeline.py run input.png --engine windows
python scripts/pipeline.py run input.png --engine tesseract --executable "C:\Program Files\Tesseract-OCR\tesseract.exe"
~~~

`correct -` reads UTF-8 from standard input. `--text` prints only the text preview. Use the default JSON output for audit. The selected CLI reader or service must already exist. For a routed page or an existing Python object use the Python interface. 原生 Tesseract 与 Tesseract.js 是不同引擎。使用现有配置时请勿用陌生程序或下载路径替代原有引擎。
