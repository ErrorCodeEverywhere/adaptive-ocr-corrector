# Windows 共享复核 / Shared Windows review

## 技术资料字段复核 · b9

固定 Windows 英语 OCR 后，程序可对小型数值面板、带标签的测量行及部分科学计数法表格做额外的本地分行复读。桌面自动使用这套检查。Python 和 Skill 仍需显式选择 shared。额外读图会增加耗时。无法可靠确定版式时保留原结果。

单图或批处理结果中展开“字段复核”。星号表示待检查。选择字段后可以看原图区域、其他读数、风险原因和分行复读原文。选择“定位并修改”后，核实文字位置再编辑。无法唯一定位时需手动选择。若原值正确，可点“已核对此值”。单项确认只针对所显示的原始候选，不等于整页无误，不用于学习。修改后的正文和早先核对的证据分开保存，编辑后应重新检查。单图核对只保留在当前结果中。批量任务用 ZIP 或 JSON 保存字段证据，纯文本与 CSV 不含全部详情。

review_evidence.fields 只列实际提取的候选。row 是识别到的图像行号，column 是表格列或该测量行的字段顺序，行标使用 0。box 是原图像素矩形，测量行可能共用一块区域。text、alternatives、observations 是识别证据，reasons 和 review_required 表示初始疑点，confirmed 和可选 reviewed_value 记录用户对该读数的确认。字段未出现、没有警告或多次识别相同都不证明准确。原始读数在 raw，人工编辑请查看 final。不要自动把候选写入正式记录。

本版不承诺任意扫描件、复杂合并单元格、任意单位或多语种均适用。表格预览使用制表符，缺项可能显示 [?]。正负号、小数点、指数、上标、单位大小写必须核对。没有字段证据时，按整页检查。

## 适用范围

b8 在已有三倍读数、单区块英文、笔画行高约 7 至 10.5 像素且已经需要复核时，检查读数是否丢行或缺词。预览只采用已经读到的完整行，不拼造数值。缩放比例为测试条件，用户无需告诉程序原图大小。zoom-line-preview 表示已改用部分复读文字，原读数、另一倍率的读数和提醒均保留。

b7 对固定 Windows 英语 OCR 提供一套共享的页面复核。桌面版沿用原来的页面检查，Python 和 Skill 通过显式选项启用。旧调用仍使用原路径。共享复核会根据图片情况增加本机读图次数，通常比原来的单次读取耗时更长。已有文字请直接使用 correct，无需重扫。

~~~python
from adaptive_ocr import OCR, Pipeline, run_batch

with OCR.windows() as reader, Pipeline(reader, review_policy="shared") as pipe:
    page = pipe.run("page.png")
    print(page.raw, page.reading, page.text)
    print(page.review_required, page.warnings, page.review_evidence)
    rows = run_batch("images", pipeline=pipe)
~~~

从 Skill 目录运行以下命令。使用 wheel 时，可将 python scripts/pipeline.py 换成 adaptive-ocr-pipeline。保留默认 JSON 输出。

~~~sh
python scripts/pipeline.py run page.png --engine windows --review-policy shared
python scripts/pipeline.py batch images results.zip --engine windows --review-policy shared
~~~

- 三端核对范围为同一台 Windows 电脑、同一英语引擎、原图、空项目与相同复核方式。桌面项目词库和历史选读可以改变读数。Python 和 Skill 仍按顺序处理，项目数据不会从桌面自动导入。
- review_evidence.views 是各次页面观察，page 表示页面读数，zoom3 和 zoom4 仅在实际执行对应读图后出现。regions 是输入图像中的区域坐标，顺序为左、上、右、下。它们不是字段坐标。原始首读保存在 raw，复核后的页面文字保存在 reading，校对预览保存在 text 或批量结果的 preview 中。
- 桌面单图展开“查看校对前的读数”，批处理展开原文对照。导出 ZIP 内 results.json 保留证据。空读会触发 empty-reading。命令行显式共享模式只接受完整的 JSON 或 ZIP，防止只取文字丢失提醒。旧调用仍然可以使用 --text。
- 不与手工预处理模式、其他引擎或自定义识别函数叠加。单张路径使用 PNG，批量沿用原有五种格式。处理敏感资料时请留意结果可能包含原文和多次读数。不要自动确认或把预览当成训练标签。

## English notes

b9 adds bounded local rereads for compact measurement panels and some aligned numeric tables in shared Windows review. Use the field panel to inspect the image region, candidate readings and reasons. Field confirmation applies to the displayed candidate only. It does not approve an entire page or update learning. Manual edits and original evidence remain separate. See review_evidence.fields in JSON or ZIP exports. Row indices are one-based, column 0 is a row label, and boxes can span a whole measurement line. An absent field is not a verified value. Check signs, decimal separators, units and exponents against the image. More reads take more time.

For small English print, zoom-line-preview marks a line selected from an existing 3× observation. This does not verify a field or add another OCR pass. Check the source before using it.

Opt into the desktop page checks with a fixed Windows English reader. The examples above require a compatible Windows installation and image dependencies. Existing calls keep their original defaults. The shared policy can make additional local OCR calls. It uses the original frame and controls preprocessing. For a single PNG keep JSON output. For a folder select a new JSON or ZIP path. The output may contain sensitive text.

Compare raw, reading, text (preview in batches), warnings and review_required. The review_evidence object includes whole-page readings and input-space regions, not verified field positions. An empty reading requires inspection. Inspect important values against the original. Desktop project history, parallel execution and manual decisions are separate from this shared policy.
