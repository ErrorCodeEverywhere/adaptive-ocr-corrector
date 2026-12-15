# Check a numeric field with two engines

Choose this optional mode when a second reading is worth the extra work. Crop one field tightly, redact private information first and pass the same image to both readers. The first reader owns the preview. The second can request review but cannot change that preview or clear an earlier warning.

## Compare existing readings

~~~python
from adaptive_ocr import audit_value, compare_values

first = audit_value("314", readings=["314", "314"])
second = audit_value("3.14", readings=["3.14", "3.14"])
check = compare_values(first, second)
assert check.primary.text == "314"
assert check.suggestion == "3.14"
assert check.review_required and check.status == "conflict"
assert "separator" in check.differences
~~~

Supply independent readings of the same field with the same constraints. This function cannot verify how the strings were collected. Two wrong readings can agree.

## Read a local image

Use an existing trusted local GLM-OCR server and a local Tesseract.js installation. Adjust the paths and port. With Tesseract.js as the primary, GLM-OCR checks its result.

~~~python
import os
from adaptive_ocr import OCR

with OCR.tesseract_js("node_modules/tesseract.js", "data/eng.traineddata.gz") as tess:
    with OCR.vision("glm-ocr", port=8080, api_key=os.environ.get("ADAPTIVE_OCR_LOCAL_KEY")) as glm:
        result = tess.cross_check_value("field.png", glm)
        print(result.primary.raw, result.secondary.raw, result.status)
~~~

~~~sh
adaptive-ocr-image field.png --value --cross-check --engine tesseract-js --port 8080 --module-dir node_modules/tesseract.js --language-file data/eng.traineddata.gz
~~~

From the Skill folder, replace `adaptive-ocr-image` with `python scripts/image.py`. Use `--engine glm-ocr` for the reverse direction. Supply `--unit` and `--decimals` only if the column format is known. Both readers inherit these constraints. The default runs three OCR passes per engine, six total. The retry limit applies to each reader. With zero retries the second engine cannot establish corroboration.

## Interpret the JSON

| Status | What to do |
|---|---|
| `conflict` | The second reading and its available retries agree on a different parsed value. Inspect the image. The suggested text is unverified. |
| `agreement` | Both previews agree and the secondary reading is corroborated. Check the primary warnings. |
| `spacing` | Only whitespace differs. Inspect the exact strings when spacing matters. |
| `inconclusive` | Evidence is mixed or insufficient. No replacement is proposed. |
| `unavailable` | A secondary result was empty, truncated or unreliable. Inspect the original. |

The combined review flag preserves all primary review requests and adds corroborated conflicts. It can be false on weak disagreements or an unavailable secondary result. Check `status` before relying on a field. A priority label orders inspection. It is not a probability. Connection and first-pass failures can raise an exception. No learning records are saved.

## 中文说明

已有两份读数时，使用 `compare_values`。直接识图时，使用 `reader.cross_check_value("field.png", other)`。两个引擎必须核对同一个字段。命令行用 `--engine` 指定主引擎，默认共调用六次。使用前先遮盖私人信息。

`primary` 和 `secondary` 分别保留两份结果。即使第二款连续读到不同的数值，也不会自动替换主读数。发现 `conflict` 时要回看原图。若第二款读数不足或两边只差空格，可能不会新增复核标记，请同时检查 `status`。两款都可能把同一个符号读错。
