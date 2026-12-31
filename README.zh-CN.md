# Adaptive OCR Corrector

**用熟悉的 OCR 引擎读文档，逐项核对识别结果。** Adaptive OCR Corrector 能放大小字、把多栏页面分开处理，还能让引擎重读难辨的区域。它会保留最初的读数供你比对，也支持直接导入文字校对。

**1.1.0** · 完整版 · 已停止主动开发 · [English](README.md)

**[下载 Windows x64 便携版][win]**（32.15 MB，未签名） · [Python wheel][wheel] · [源码 ZIP][source] · [校验值][hashes] · [全部文件][release]

[Windows 安装说明](WINDOWS-START.md#中文说明) · [Python 快速开始](#快速开始) · [使用说明](START-HERE.md) · [历史评测](HISTORY.zh-CN.md) · [License: MITNC-1.0](LICENSE)

> 批处理和多栏文档选完整版。单张截图或短文本可用 [Lite 版](https://github.com/ErrorCodeEverywhere/adaptive-ocr-lite/blob/main/README.zh-CN.md)。 [版本对照](#怎么选版本)

<picture>
  <source media="(max-width: 620px)" srcset="figures/engines-all-mobile.svg">
  <img width="100%" src="figures/engines-all.svg" alt="六个引擎在同一组英文输入上的字符得分。浅蓝为直接识别，黄色仅放大两倍，绿色为同一引擎配合 b22。各项数字见英文主页和配对结果。">
</picture>

**测试版本**　图中保留 b22 的实测结果。1.1.0 沿用这套识别流程。[版本说明](RELEASE.md#what-changed-for-distribution)

每个引擎处理同样的 48 张英文页面，宽高分别取原尺寸的 100%、75% 和 50%，共 144 次输入。字符得分等于 100 ×（1 − 总编辑次数 ÷ 28,956 个去空白参考字符），保留大小写、标点和符号。两列差值依次是仅放大相对直接识别的变化，以及 b22 相对仅放大的变化，单位为百分点。三种方法各自从同一输入开始。这些页面曾用于开发，结果只描述这批样本。

[配对结果](results/b22-paired.csv) · [测试条件](results/Benchmark.md) · [按尺寸查看](README.md#results-by-size)

## 怎么选版本

| 你想做什么 | 建议版本 | 怎么开始 |
|---|---|---|
| Windows 上不想另装 Python | [完整版 1.1.0](#快速开始) | 下载 x64 便携安装包，自带 Python。 |
| 处理多栏文档或批量核对编号 | [完整版 1.1.0](#快速开始) | 按区域重读，分项目维护词库，保存批次进度。 |
| 比较截图读数或校对短文本 | [Lite 1.0.0](https://github.com/ErrorCodeEverywhere/adaptive-ocr-lite/blob/main/README.zh-CN.md) | 对照增强前后的读数，或用个人词库改错。 |
| 在 Mac 或 Linux 上用图形界面 | [Lite 1.0.0](https://github.com/ErrorCodeEverywhere/adaptive-ocr-lite/blob/main/README.zh-CN.md) | 按系统运行安装命令，需 Python 3.9+ 和 Tk。 |

**两版都能**导出增强图片、校对已有文字，也都提供 Python 接口。要从图片中读出文字，还需配合兼容的 OCR 引擎。

**如何看图表**　Lite 统计截图中命中的词和短语，完整版统计整页字符得分。样本和指标不同，不能直接比较两版的百分比。

## 快速开始

**Windows x64** · 下载 [`Adaptive-OCR-1.1.0-Setup-x64.exe`][win]，对照 [SHA-256 清单][hashes] 核验。安装程序未签名。安装到新目录后，双击其中的 `Install.cmd` 即可离线校对文字。[安装步骤与卸载说明](WINDOWS-START.md#中文说明)

**图像处理** · 另需三个图像组件，共 65.44 MB。可在安装时下载，也可按[文件清单](IMAGE-FILES.txt)从本地导入。图片识别还需要兼容引擎。

**Python 3.9+** · 使用现成的 [wheel][wheel]，在下载目录运行 `python -m pip install ./adaptive_ocr_corrector-1.1.0-py3-none-any.whl`，再运行 `adaptive-ocr --self-test`。如需从源码安装，请先解压[源码 ZIP][source]，进入含有 `pyproject.toml` 的目录。

在带 SQLite 的 Python 虚拟环境中，从源码根目录运行以下命令。文字校对无需下载识别引擎。

```sh
python -m pip install .
adaptive-ocr --self-test
```

```python
from adaptive_ocr import Pipeline

result = Pipeline().correct_text("The optional arqument is missing.")
print(result.raw)
print(result.text)
```

程序会保留原文，并在建议中将 `arqument` 改为 `argument`。如需准备英文小字截图，用自己的 PNG 或 JPEG 替换 `screen.jpg`，并指定尚不存在的输出路径。

```sh
python -m pip install ".[image]"
adaptive-ocr-pipeline prepare screen.jpg prepared.png --mode small-text
```

此命令只生成图片。请用同一引擎分别识别原图和处理后的图片，并对照原图核验编号、金额和正负号。普通页面的 `--mode auto` 文件输入使用 PNG。

## 复核与数据

保存的反馈和 Windows 恢复副本可能包含未加密的原文、图片和结果。请勿公开这些文件。外部引擎和代理的数据处理方式由各自的配置决定。

[中文与混排](skills/ocr-context-corrector/references/chinese.md) · [导入已有结果](skills/ocr-context-corrector/references/adapters.md) · [反馈教程](installer/LEARNING.md) · [复核与撤销](skills/ocr-context-corrector/references/context-learning.md)

本源码版使用重新生成的两份 PP-OCRv5 字形参考表。原实验中的字体专项结论不能直接套用到新表。[版本说明](RELEASE.md) · [第三方材料](THIRD-PARTY.md)

## 许可

项目原创部分采用 [MIT + NO CLAUDE（MITNC-1.0）](LICENSE)，第 2 节包含使用方限制。再分发时须保留相应声明及限制。以前按 MIT 分发的副本和第三方材料继续适用各自的许可。

[release]: https://github.com/ErrorCodeEverywhere/adaptive-ocr-corrector/releases/tag/v1.1.0
[wheel]: https://github.com/ErrorCodeEverywhere/adaptive-ocr-corrector/releases/download/v1.1.0/adaptive_ocr_corrector-1.1.0-py3-none-any.whl
[source]: https://github.com/ErrorCodeEverywhere/adaptive-ocr-corrector/releases/download/v1.1.0/adaptive-ocr-corrector-1.1.0-source.zip
[hashes]: https://github.com/ErrorCodeEverywhere/adaptive-ocr-corrector/releases/download/v1.1.0/SHA256SUMS.txt
[win]: https://github.com/ErrorCodeEverywhere/adaptive-ocr-corrector/releases/download/v1.1.0/Adaptive-OCR-1.1.0-Setup-x64.exe
