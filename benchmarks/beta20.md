# Adaptive OCR Corrector 1.1.0b20 · 可选小字增强

本地开发预览，默认关闭。适合从一块英文界面截图中复制或核对文字。只处理像素，一次调用当前识别器。不会为此下载模型、切换引擎或学习用户历史。若使用已有项目词库，复核面板仍可显示建议。保留原图核对，尤其是编号、负号和小数点。

## 如何使用

- 在“图像预处理”中选择“小字增强”并保存 PNG。无需启动 OCR。适合需要把处理后的图交还旧软件的情况。
- 在“图片识别”固定 Windows OCR，勾选“小字增强”。有图时切换会重新读图。取消后恢复原流程。只影响本页单图，不改变桌面批处理和自动选引擎。对照原图功能单独使用。
- Python 可调用 `preprocess_image(source, mode="small-text")`，或用 `Pipeline(reader, preprocessing="small-text", correction=False)`。命令行 prepare、run、batch 均支持 `--mode small-text`。详见 [Pipeline](../skills/ocr-context-corrector/references/pipeline.md)。PNG 和 JPEG 路径或字节可直接传入。保存新文件不会覆盖原图。
- 该模式选择一个视图，始终提醒复核。不能与 shared 多读模式叠加。用 `--compare-direct` 会为对照另读一次原图。

估算连通笔画高度，排除贯穿表格的边线。常规小字采用双三次放大，中间尺寸适度锐化。极细笔画若仍有彩色边缘，就复用内置桌面笔画滤波器。颜色细节较弱时走亮度恢复，干净的黑白字保留原有处理。大页限制放大倍率和像素总量。**程序看不到原始缩放比例、文件名、答案或 OCR 读数。** 图片过大、文字过大或几乎没有对比度时可能保持原尺寸。

## 同引擎对照

2026-12-26，本机 Windows.Media.Ocr 英语，固定输入区域。下表每格是字符分数，等于 100 ×（1 − 该组全部编辑距离之和 ÷ 该组参考字符总数），NFC 后去除空白，保留大小写、标点。每档重复使用同一批微软文档截图的不同区域，宽高均按标注比例缩放，最后一档缩半后 JPEG 质量 65、4:2:0。前 20 段用于开发，每档 1,652 字符。后 13 段来自同一文档库中其他图片，每档 530 字符，首次计分前固定裁切和参考，后续回归未改变这些分数。不是新企业或真实远程会话盲测。

|区域与输入|原生|原有 windows|普通六倍|四倍加锐化|新增 small-text|新增模式整段全对 / 总段数|
|---|---:|---:|---:|---:|---:|---:|
|开发 · 原尺寸|79.36%|99.52%|99.88%|99.64%|99.88%|18/20|
|开发 · 75%|9.99%|84.93%|93.83%|95.52%|96.31%|8/20|
|开发 · 50%|0.00%|77.97%|21.07%|19.98%|88.62%|7/20|
|开发 · 50% JPEG|0.00%|16.59%|13.92%|14.35%|32.26%|0/20|
|追加 · 原尺寸|44.15%|88.87%|97.92%|97.74%|97.92%|10/13|
|追加 · 75%|11.70%|86.98%|94.15%|95.85%|95.47%|9/13|
|追加 · 50%|0.00%|69.43%|31.89%|32.08%|92.64%|7/13|
|追加 · 50% JPEG|0.00%|23.77%|20.38%|25.47%|45.85%|1/13|

在 75% 开发组，相比六倍放大，一段从错到对、另一段从对到错。追加 75% 的字符分数低于四倍锐化 0.38 个百分点，和三倍放大持平。组分不低于六倍也不能保证每张图不退步。无法取得清晰来源时，JPEG 尤其需要逐字核查。更换保存格式不能找回丢失的信息。

### 桌面开关前后

单图固定 Windows OCR，关闭时走原有共享复核，开启后只读一次并提示校对。两条路径均不加载处理历史和项目词库。按上表相同的 20 段、每档 1,652 个参考字符计分。耗时为同机预热后的 Pipeline 中位数，每张各测一次，不含加载文件、浏览器及人工。原有共享复核有时会复读，所以关闭时的分数可能高于上表 windows 单次前处理。[含追加 13 段的结果](beta20-switch.csv)

|输入|字符分数，关闭 → 开启|整段正确数，关闭 → 开启|毫秒每图，关闭 → 开启|
|---|---:|---:|---:|
|原尺寸|99.52% → 99.88%|15/20 → 18/20|13.58 → 31.54|
|75%|84.93% → 96.31%|7/20 → 8/20|22.16 → 18.41|
|50%|78.93% → 88.62%|4/20 → 7/20|20.51 → 15.69|
|50% JPEG|18.04% → 32.26%|0/20 → 0/20|11.89 → 17.00|

### 真实截图与耗时

以下为 24 张公开截图的开发回归，来自 Odoo、Business Central、Azure RDP、FreeRDP 和 xrdp 的公开材料。未额外缩小原件。预先给定两栏位置，两栏含空格、标点和大小写均正确才计一行，空读不排除。时延为每张上下文图预热后一次前处理和一次英语 Windows OCR 的中位数，包含词框返回，不含文件解码、启动、人工和其他后处理。远程相关图包含设置页面。

|场景|原生全对|原有 windows 全对|六倍全对|新增 small-text 全对|原有 / 六倍 / 新增，毫秒每图|
|---|---:|---:|---:|---:|---:|
|企业软件，16 图|64/115|70/115|74/115|75/115|25.70 / 122.02 / 53.76|
|远程相关，8 图|23/54|28/54|31/54|31/54|50.03 / 251.28 / 121.39|

新增模式相对原有 windows 改对 9、4 行，改错 4、1 行。没有验证自动录入安全性。对照只比较前处理，未比较完整桌面默认复核或 P5 多读。界面截图源自 [Microsoft Win32 指南](https://github.com/MicrosoftDocs/win32/tree/docs/desktop-src/uxguide/images)。[场景统计和耗时](beta20-summary.csv) · [增损](beta20-paired.csv) · [字段回归](beta20-fields.csv) · [旧版 b19](beta19.md)

## English

This unreleased preview adds an optional single-pass view for cropped English screen text. In image preparation, choose **Small text** to export a PNG without running OCR. For individual images, select fixed Windows OCR and toggle **Small text**. Switching it with a file loaded reads the file again. The switch starts off and leaves automatic routing and desktop batches unchanged. Always verify results, especially numbers and compressed text.

```sh
adaptive-ocr-pipeline prepare input.jpg enhanced.png --mode small-text
adaptive-ocr-pipeline run input.jpg --engine windows --mode small-text --no-correction
adaptive-ocr-pipeline batch screenshots results.json --engine windows --mode small-text
```

On the 13 additional English UI regions, 530 reference characters per condition, the new view tied 6× resizing at original size. At 75% it had 24 edits versus 31 for 6× and 22 for 4× with sharpening. On half-size PNGs it had 39 edits versus 361 for 6×. On half-size JPEGs it still had 287 edits and only one perfect region. Scoring removes whitespace and preserves case and punctuation. These controlled resizes are distinct from the 24 public screenshots scored by exact two-field matches. The CSV mode names direct, windows and small-text denote raw input, the previous Windows view and this optional view. In the paired results, gain and loss count complete matches gained and lost by small-text relative to each baseline.
