# Adaptive OCR Corrector

**用熟悉的 OCR 引擎读文档，逐项核对识别结果。** Adaptive OCR Corrector 能放大小字、把多栏页面分开处理，还能让引擎重读难辨的区域。它会保留最初的读数供你比对，也支持直接导入文字校对。

**1.1.0** · 完整版 · 已停止主动开发 · Python 3.9+ · [English](README.md)

[Windows 便携版](WINDOWS-START.md#中文说明) · [Python 快速开始](#快速开始) · [使用说明](START-HERE.md) · [历史评测](HISTORY.zh-CN.md) · [License: MITNC-1.0](LICENSE)

> 只想处理一张截图或校对粘贴的文字？可以先试 [Adaptive OCR Corrector Lite](https://github.com/ErrorCodeEverywhere/adaptive-ocr-lite/blob/main/README.zh-CN.md)。[版本对照](#怎么选版本)

<picture>
  <source media="(max-width: 620px)" srcset="figures/engines-all-mobile.svg">
  <img width="100%" src="figures/engines-all.svg" alt="六个引擎在同一组英文输入上的字符得分。浅蓝为直接识别，黄色仅放大两倍，绿色为同一引擎配合 b22。各项数字见英文主页和配对结果。">
</picture>

**测试版本**　图中保留 b22 的实测结果。1.1.0 沿用这套识别流程。[版本说明](RELEASE.md#what-changed-for-distribution)

每个引擎处理同样的 48 张英文页面，宽高分别取原尺寸的 100%、75% 和 50%，共 144 次输入。字符得分等于 100 ×（1 − 总编辑次数 ÷ 28,956 个去空白参考字符），保留大小写、标点和符号。两列差值依次是仅放大相对直接识别的变化，以及 b22 相对仅放大的变化，单位为百分点。三种方法各自从同一输入开始。这些页面曾用于开发，结果只描述这批样本。

[配对结果](results/b22-paired.csv) · [测试条件](results/Benchmark.md) · [按尺寸查看](README.md#results-by-size)

## 怎么选版本

| 你的任务 | 建议版本 | 可以怎么做 |
|---|---|---|
| 识别一张软件截图 | [Lite 1.0.0](https://github.com/ErrorCodeEverywhere/adaptive-ocr-lite/blob/main/README.zh-CN.md) | 对照原图与增强图的读数，或导出 PNG 给常用引擎。 |
| 校对剪贴板里的几行文字 | [Lite 1.0.0](https://github.com/ErrorCodeEverywhere/adaptive-ocr-lite/blob/main/README.zh-CN.md) | 用个人词库查看建议，选择要应用的修改。 |
| 处理多栏页面或一批文件 | [完整版 1.1.0](#快速开始) | 按区域重读，批量处理并保存进度。 |
| 按项目复核术语和编号 | [完整版 1.1.0](#快速开始) | 分项目维护词库，核对原始读数和候选结果。 |

Lite 提供 Windows、macOS 和 Linux 桌面版。完整版提供 Windows 64 位便携安装包。两版都有 Python 接口，都能单独处理图片或校对已有文字。从图片中读出文字需要兼容的 OCR 引擎。Lite 的图表统计截图中命中的词和短语，完整版首页统计整页字符得分。两组测试的样本和指标不同，不能直接比较百分比。

## 快速开始

**Windows 64 位** · 在 1.1.0 发布附件中选择 `Adaptive-OCR-1.1.0-Setup-x64.exe`。安装包自带 Python，可离线校对文字。图像预处理需要另装三个组件，共 65.44 MB。图片识别还需要兼容的 OCR 引擎。便携安装程序未签名。[校验和安装说明](WINDOWS-START.md#中文说明)

**Python** · 源码压缩包和 wheel 均不含 Windows 运行环境。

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
