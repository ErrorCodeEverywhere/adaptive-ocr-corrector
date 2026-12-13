# OCR on three open papers

[中文说明](#中文说明) · [Project README](../../README.md)

These are cropped regions of real PDFs. All three papers carry a CC0 dedication on page 1. Only body text appears in the images. The crops omit the authors, affiliations, publisher branding, tables and illustrations.

## Try the saved readings

From the repository root, use the installed package or the standalone skill. Choose one command.

```sh
adaptive-ocr examples/papers/paper-terms.json --project papers --db local/paper-demo.sqlite3
python skills/ocr-context-corrector/scripts/context.py examples/papers/paper-terms.json --project papers --db local/paper-demo.sqlite3
```

Use a fresh database path to avoid existing project feedback. The example does not enable writes. The [input file](paper-terms.json) contains selected OCR tokens with short local cues and three manually verified variants. The last row deliberately omits context.

| Observed token | Nearby words | Proposed text | Decision |
| --- | --- | --- | --- |
| forest | Hawaiian, birds | forest | No replacement |
| valuaNe | tree species | valuable | Suggest |
| incresed | cell elasticity | increased | Suggest |
| cen | size | cell | Suggest |
| cen | none | cen | Review |

## Read the images

The optional [Windows adapter](read-windows.ps1) uses Windows PowerShell 5.1 and the English (US) OCR language pack. It reads six local PNGs and prints JSON. No network access or Python package is needed for this step.

```powershell
.\examples\papers\read-windows.ps1
```

The adapter enlarges each crop twofold using bicubic interpolation and adds a white margin of 32 pixels. The saved readings came from this setup. Results can vary with the OCR engine and its version. The correction library itself accepts text.

### Forest birds

![Text on forest birds and climate change](birds-144.png)

[Low resolution](birds-72.png) · [Fortini et al., 2015, PLOS ONE, e0140389](https://doi.org/10.1371/journal.pone.0140389) · Page 2, box (196, 301, 580, 329).

### Forest management

![Text on the effects of climate change on forests](forest-144.png)

[Low resolution](forest-72.png) · [Hashida et al., 2020, PLOS ONE, e0230525](https://doi.org/10.1371/journal.pone.0230525) · Page 2, box (196, 106, 580, 133).

### Water and plant growth

![Text on water availability and changes in cell size](water-144.png)

[Low resolution](water-72.png) · [Delfin et al., 2021, PLOS ONE, e0256342](https://doi.org/10.1371/journal.pone.0256342) · Page 2, box (196, 282, 580, 309).

The boxes use PDF points measured from the top left in the order left, top, right, bottom. PDFium rendered each region at 144 and 72 DPI. The text was not retyped or artificially corrupted. The article excerpts retain their [CC0 1.0 dedication](https://creativecommons.org/publicdomain/zero/1.0/). The project's [MIT license](../../LICENSE) covers the code.

## Interpreting this example

Across the three 72 DPI crops, Windows OCR produced 13 word edits against 72 reference words. The default vocabulary made no changes. The three configured variants reduced the count to 10. At 144 DPI all 72 words matched before correction. The counts ignore case and outer punctuation, split on whitespace and count insertions, deletions and substitutions. Context was limited to two words on either side of a token.

The variants were chosen **after** inspecting these same images. This is a worked example of vocabulary configuration. It cannot estimate the benefit on new papers. Missing words remain missing.

## 中文说明

这里选了三篇 PLOS ONE 论文的英文正文，主题是森林鸟类、森林管理和植物水分。每篇首页都标有 CC0 声明。只截取了第二页的两行正文，没有作者信息、机构、照片、图表或期刊标志。上方列出了原文链接、截图和裁剪坐标。

在项目根目录运行第一节的任一命令，可以直接重放保存的 OCR 读数，无需安装图像识别软件。Windows 用户还可以用上方的 PowerShell 示例重新识别图片。程序将图片放大两倍并加白边，随后使用本机英文 OCR。

例如，识别结果为 `cen`，旁边有 `size`，词库就会建议 `cell`。去掉上下文后，程序保留原词，提示复核。

三张低清截图共 72 个词。按词统计，原始结果需要 13 次编辑，配置词库后还需 10 次。三张高清截图在纠错前就全部读对了。这三条词库规则来自同一批图片，只演示如何修正常见误读，不能据此推算其他论文的准确率。
