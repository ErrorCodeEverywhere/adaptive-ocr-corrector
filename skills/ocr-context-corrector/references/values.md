# Check one numeric field

Use this mode for one tightly cropped number, amount or measurement on a light background. It keeps the first OCR string in `raw`, including its original characters. It does not pick a value by majority vote.

## Compare strings locally

~~~python
from adaptive_ocr import audit_value

item = audit_value("-3.14 mW", readings=["3.14 MW", "3.14 MW"])
assert item.text == item.raw == "-3.14 mW"
assert item.review_required
assert "sign" in item.warnings and "unit-case" in item.warnings

# Use a format constraint only when you know it independently.
item = audit_value("314", readings=["314", "314"], decimal_places=2)
assert "unexpected-decimals" in item.warnings
assert item.text == "314"
~~~

Pass `decimal_mark=","` for decimal commas. A fixed count of decimal places applies to the mantissa. No currency conversion, unit inference or numeric rounding takes place. When the column format is unknown, omit the constraint. A single string without corroboration is unchecked.

## Read a PNG

With image dependencies installed, select one trusted local OCR engine. Adjust the port to match your local server.

~~~python
import os
from adaptive_ocr import OCR

with OCR.vision("glm-ocr", port=8080, api_key=os.environ.get("ADAPTIVE_OCR_LOCAL_KEY")) as reader:
    value = reader.read_value("field.png", expected_unit="mW", decimal_places=2)
    print(value.raw, value.text, value.alternative, value.warnings)
~~~

~~~sh
adaptive-ocr-image field.png --engine glm-ocr --port 8080 --value --unit mW --decimals 2
python scripts/image.py field.png --engine glm-ocr --port 8080 --value
~~~

The second command runs from the Skill directory. Use JSON so the raw string and warnings remain visible. Do not combine this with table mode, automatic routing or text-only output. The initial 2× padded reading is compared with a 3× grayscale and 4× thresholded view by default. Set `max_retries` or `--max-retries` to 0, 1 or 2. The default makes three model calls per field. Redact private areas first.

| Result | How to use it |
|---|---|
| `raw` | Preserve this first reading verbatim. |
| `text` | Preview. Only a short allowlist of literal formula notation can change, with corroboration. No arbitrary markup is evaluated. |
| `alternative` | Two matching rereads supplied a different candidate. Check it against the image. It has not been applied. |
| `consistent` | Available readings agree on the parsed string. All of them may still be wrong. |
| `rendered` | Check a display conversion such as a degree sign or superscript. |
| `review` or `unchecked` | Inspect the source. Disagreements, unexpected formats or incomplete readings need attention. |

The parser recognizes common signs, separators, currencies, powers, tolerances and short units. It cannot validate physical meaning or every locale. A dropped decimal point may produce a perfectly plausible integer. Equations, multi-line fields and identifiers need separate review.

## Protect numbers during prose cleanup

~~~python
from adaptive_ocr import Corrector, quantity_spans

text = "Range ≤ 3.14 mW and -6.10e-3 kg/m³."
with Corrector("notes") as model:
    result = model.correct_text(text, protected_spans=quantity_spans(text))
    assert result.text == text
~~~

The helper finds likely quantities and adjacent short unit strings. It may also protect an ordinary short word. Use explicit offsets for formats that require exact preservation. It cannot restore an omitted sign.

## 中文说明

单个数值截图用 `--value`，普通文本用 `audit_value` 对照读数。默认额外重读两次。若事先知道列格式，可加 `--unit mW --decimals 2`。小数逗号用 `--decimal-mark ,`。格式不符只会报警，不能据此猜出正确值。

`raw` 是原始字符串。`text` 是预览，只在有重读支持时转换少量明确的公式写法。`alternative` 是待核候选，不会自动采纳。请核对原图，尤其是正负号、小数点和单位大小写。段落校对可用 `quantity_spans` 标记需要保护的范围。已有的表格和普通 OCR 模式保持不变。
