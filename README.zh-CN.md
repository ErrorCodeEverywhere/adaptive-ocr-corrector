<!-- ocr-chart:start -->
# Adaptive OCR Corrector v1.1.0b2

**[Windows x64 安装与选择](#如何安装)** · [项目学习](installer/LEARNING.md#用自己的词校对) · [旧版 RC4 Full Package](https://github.com/ErrorCodeEverywhere/adaptive-ocr-corrector/releases/download/v1.0.0rc4/01-adaptive-ocr-1.0.0rc4-full-win-x64.zip)

<picture>
  <source media="(max-width: 600px)" srcset="benchmarks/six100-zh-CN-mobile.svg">
  <img src="benchmarks/six100-zh-CN.svg" width="100%" alt="1.0.0 六引擎英文字符正确率">
</picture>

**1.0.0 验收包实测** · 2026 年 12 月 17 日。Windows OCR 在 48 张半尺寸图上的字符正确率为 **39.94%**。1.1.0a8 在同组调试图上达到 **97.52%**，在另 200 张半尺寸英文回归图上达到 **96.99%**，其中 84 张全对。1.0.0 尚未发布，上方下载链接指向 1.0.0rc4。

[方法、耗时与 Windows 小字测试](benchmarks/six100.md) · [RC1 回归](benchmarks/rc1.md) · [历次结果](#ocr-效果对比)
<!-- ocr-chart:end -->

**Beta 前测试 · 13 px 英文小字缩至 50%**。固定 Windows OCR 后，原 GDI+ 十字体组的字符正确率从 91.87% 提高到 **95.45%**，两批各 200 张新图分别达到 **95.58%** 和 **95.87%**。小字区域最多增加 4 次同引擎复读。各字体表现仍有差异。[分字体结果、耗时及学习验证](benchmarks/windows-multifont.md)

## 如何安装

**一个 Windows x64 安装包，两种读图方式。** 本地 Beta 候选包为 `Adaptive-OCR-1.1.0b2-win-x64.zip`，内置 Python。解压后打开 `Install.cmd`。当前 GitHub 下载链接仍为旧版 RC4，不含本页介绍的新设置。[安装步骤](START-HERE.md) · [学习图文教程](installer/LEARNING.md#用自己的词校对)

**Beta 稳定性**。b1 和 b2 各连续运行超过两小时，分别对 400 张图片循环识别 10 万次，读数均与基准一致。12 组对照中，Windows OCR 首次识别耗时中位数从 1.86 秒降至 1.32 秒。10,100 份文本中途断线，重启续跑后，10,000 份有效输出逐项核对通过，100 份坏文件单独标记。[稳定性实测与限制](benchmarks/beta-deep.md) · [安装和升级](BETA.md) · [学习备份](installer/LEARNING.md) · [任务续跑](skills/ocr-context-corrector/references/batch.md)

**小字复读提速**。同图复测两批十字体样本，中位耗时分别从 152.23 降至 **68.91 毫秒**、从 143.42 降至 **64.02 毫秒**。1,682 张回归图的读数、首读行框和复核标记均保持一致。[完整对照及适用范围](benchmarks/windows-speed.md)

首次启动可直接校对文字、预处理图片或选择已检测到的 OCR。“帮我选择引擎”先显示建议和下载量。切换安装目录前，可在“项目学习”中[备份学习记录并恢复到新项目](installer/LEARNING.md)。

### 批量处理与校对

在“批处理”中选择多个文件或导入整个文件夹。图片沿用当前 OCR 设置，TXT、JSON 和 TSV 可直接校对。添加标准答案后逐页查看改动和错误，支持批量替换、撤销、暂停和失败重试。跨重启继续时，先保存未加密的 `.ocrjob` 任务副本。导出 ZIP 可同时获得每页文字、CSV 评估表和 JSON 明细。[文件命名与用法](skills/ocr-context-corrector/references/batch.md)

### OCR Pipeline · 只用你需要的步骤

| 你已有的工作流 | Windows 界面 | Python |
|---|---|---|
| 已有识别软件，只需要改善输入图片 | 图像预处理 → 保存 PNG | `preprocess_image(source)` |
| 已有识别结果，只需要修正文字 | 文字校对 → 粘贴结果 | `postprocess_text(text)` |
| 已有配置好的引擎，希望串起整个流程 | 设置 → 固定使用 → 图片识别 | `Pipeline(engine=reader).run(source)` |

预处理不启动 OCR。校对文字无需图像依赖。Python 可直接接入已有函数，识别和校对分别保存原始读数与预览。已有图片处理逻辑时可用 `preprocessing=False`，不会更换引擎或自动保存反馈。[接入示例与命令行](skills/ocr-context-corrector/references/pipeline.md#中文使用说明)

**开发进度 · 5/5 项已实现（开发预览）。** 固定引擎后，可在[阶段评估](skills/ocr-context-corrector/references/evaluation.md)中确认对照。程序会根据同类图片的记录选择处理方式，继续使用你指定的 OCR。可在“项目学习”中暂停或撤回。[操作与实测](skills/ocr-context-corrector/references/processing.md) · [五步计划](skills/ocr-context-corrector/references/adapters.md)

在“文字校对”中导入 TXT、JSON 或 Tesseract TSV 文件，无需重跑 OCR。已有本地服务的开发者可以通过 Python 或命令行明确指定本机端口。

### 优先沿用你已有的 OCR

解压后双击 **Install.cmd**。在“设置 → 使用现有 OCR”核对程序和模型来源，点对应引擎旁的**固定使用**，或点**沿用上次设置**。向导会在本机用样图验证，成功后记住选择。下次打开同一目录即可继续读图。没有检测到时可点“重新检测”。只想处理已有文字，可直接粘贴到“文字校对”，无需启动引擎。

| 现有环境 | 可以复用什么 |
|---|---|
| RapidOCR | 复用 Windows Python 环境、ONNX Runtime 和本机检测、方向及识别模型 |
| EasyOCR | 复用已安装环境和兼容的 CRAFT、英文或中文权重，关闭模型下载 |
| Umi-OCR v2 | 连接已开启的本机 HTTP 服务，可沿用原端口，无需复制引擎 |
| Windows OCR | 系统已启用的英语（美国）OCR 组件 |
| 原生 Tesseract | 从 `TESSERACT_CMD`、PATH、注册表或常见安装目录发现的 `tesseract.exe`，沿用本机语言数据和 `TESSDATA_PREFIX`。无需安装 Tesseract.js |
| PaddleOCR 3.x | 可识别的 Windows Python 环境及已匹配的 PP-OCRv5 移动检测、英文识别模型。使用原解释器独立运行 |
| 以前用过本程序 | 兼容安装目录中已验证的 Tesseract.js、PP-OCRv5、GLM-OCR、Qwen3-VL-2B、PaddleOCR-VL-1.8 文件，以及能够完整复用的引擎选择和自动读取开关 |
| 其他 OCR 软件或自定义工作流 | 可直接粘贴英文结果，或通过 [Python 接口](skills/ocr-context-corrector/references/image.md)接入已有识别器 |

有多个 Python 环境时，可在对应引擎旁选择来源。请先核对程序与模型路径。[检测条件、模型目录和端口设置](skills/ocr-context-corrector/references/existing.md)

复用不复制原引擎、模型或学习数据库。请保留原目录。若原文件缺失或不兼容，复用会停止，不会改装另一款引擎。新版 ZIP 内含通用图像库，约 82 MB。不需要在原有 Python 环境里安装依赖。了解[检测范围、兼容条件和非标准路径](installer/README.md#中文说明)。

### 我该下载什么？

| 你的情况 | 选择 | ZIP 之外的预计下载量 |
|---|---|---:|
| 已有识别文字，或程序找到了可复用的引擎 | 文字校对，或直接使用已发现的引擎 | 0 MB |
| 只想使用 Windows 自带引擎 | 固定引擎 → Windows OCR（需系统英语 OCR 语言包） | 0 MB |
| 只需要一个新引擎 | 固定引擎 → 例如 PP-OCRv5 | 约 166 MB |
| 希望省空间，又想自动选择 | 智能自动 → 轻量，Windows OCR + Tesseract.js | 约 118 MB |
| 常用 CPU 读英文文档和截图 | 智能自动 → 常规文档，在轻量组合上加 PP-OCRv5 | 约 284 MB |
| 有兼容 Vulkan 的显卡，希望使用视觉模型 | 智能自动 → 本地视觉模型，Windows OCR + GLM-OCR + Qwen3-VL-2B | 约 3.73 GB |
| 想限定可用引擎 | 智能自动 → 自定义允许使用的引擎，可另选 PaddleOCR-VL-1.8 | 按选择估算 |

以上均使用同一个安装包。新安装估算不含系统语言包，已有组件会减少下载量。固定模式不切换引擎。智能自动只在你保存的、已验证的引擎之间选择。仅在设置里确认新组件时才会下载，读图时不会下载。

选取、拖入或粘贴 PNG 即可自动识别。可用[随包示例](examples/first-page.png)试读。若想手动点击“读取图片”，在设置中关闭自动读取。切换模式会保留已安装的组件和项目记录。

### 让项目记住一个错词

打开**文字校对 → 学习示例**，点选 `MISQ`，改为 `MISO`，关键词保留 `soybean`。点击**确认并记住**，再用 `Check the soybean MISQ recipe.` 测试。打开**项目学习**可增删改查词条、导入导出 JSON 或撤回学习。每个项目独立保存。图片结果也可以点词纠错。

![点词确认并记住](installer/guide/review-zh-CN.png)

**跨词学习实测**　不导入词库，确认一次双写字母缺失后，360 张针对性样图上 Tesseract.js 直读正确率从 91.693% 升至 91.779%，按需模式持平。另一组完整名单测试中，直读从 RC3 的 96.451% 升至 RC4 的 96.679%。可能出现名单外新词时请关闭完整名单模式。[数据和误改风险](benchmarks/learning-rc4.md)

[旧版 RC4 Windows ZIP](https://github.com/ErrorCodeEverywhere/adaptive-ocr-corrector/releases/download/v1.0.0rc4/01-adaptive-ocr-1.0.0rc4-full-win-x64.zip) · [Python wheel](https://github.com/ErrorCodeEverywhere/adaptive-ocr-corrector/releases/download/v1.0.0rc4/adaptive_ocr_corrector-1.0.0rc4-py3-none-any.whl) · [Agent Skill](https://github.com/ErrorCodeEverywhere/adaptive-ocr-corrector/releases/download/v1.0.0rc4/ocr-context-corrector-1.0.0rc4-skill.zip)

<details>
<summary>查看安装和首次读图步骤（RC2 界面）</summary>

![勾选 Windows OCR](installer/guide/setup-zh-CN.png)

![示例图片及读数](installer/guide/read-zh-CN.png)

</details>

**找不到 Install.cmd 或 runtime 文件夹？** GitHub 自动生成的 Source code 压缩包和源码专用包都不包含便携运行环境。请使用本次的完整版 ZIP，并完整解压。若学校或公司的安全策略阻止运行，请保持保护开启并联系管理员。

| 下载 | 适用对象 | 使用方式 |
|---|---|---|
| **Full Package 完整版** | Windows x64 用户 | 解压后双击 Install.cmd，在设置中选固定引擎或智能自动 |
| Python wheel | Python 开发者 | 在新环境中用 pip 安装该文件 |
| Agent Skill | Codex 等支持 Skills 的宿主 | 解压并复制整个 ocr-context-corrector 目录 |

**1.1.0b2 · Beta 候选版** · [兼容范围](RELEASE.md#中文说明) · [升级前备份](skills/ocr-context-corrector/references/release.md#升级和恢复)

### 开发者安装（可选）

如果你已经有 Python 3.9+ 和 SQLite，也可以直接从源码目录运行离线检查。

~~~sh
python skills/ocr-context-corrector/scripts/context.py --version
python skills/ocr-context-corrector/scripts/context.py --self-test
~~~

应显示 `1.1.0b2` 和 `"ok": true`。正式使用前请查看[图像依赖和离线安装说明](skills/ocr-context-corrector/references/start.md#中文说明)。如需图像处理，运行以下命令创建独立环境，安装依赖并自检。

~~~sh
python install_local.py --image
~~~

只做文字校对时可省略 --image。模型文件另行准备。[安装、离线自检与批处理](skills/ocr-context-corrector/references/start.md#中文说明) · [四引擎配置](skills/ocr-context-corrector/references/routing.md#中文说明)

**Codex Agent Skill** — 把 `skills/ocr-context-corrector` 整个文件夹复制到你项目的 `.agents/skills/` 下。目录不存在时先创建。随附脚本需要带 SQLite 的 Python 3.9 或更新版本，无需另用 pip 安装。[查看其他安装位置](#agent-skill)。

> 请用 `$ocr-context-corrector` 校对 “The optional arqument is missing.”

**Python 库和命令行** — 准备好带 SQLite 的 Python 3.9 或更新版本，在 `pyproject.toml` 所在目录打开终端。展开对应系统的命令，依次创建虚拟环境、安装并运行示例。

<details>
<summary>Windows（PowerShell）</summary>

```powershell
python -m venv .venv
.\.venv\Scripts\python.exe -m pip install .
.\.venv\Scripts\adaptive-ocr-english.exe examples/english-review.txt
```

</details>

<details>
<summary>macOS / Linux</summary>

```sh
python3 -m venv .venv
.venv/bin/python -m pip install .
.venv/bin/adaptive-ocr-english examples/english-review.txt
```

</details>

在输出的 JSON 中看到 `arqument` → `argument` 的建议，就说明示例运行成功。校对已有文字无需安装 OCR 引擎。要从原图局部重读，请参阅[本地 OCR 配置](skills/ocr-context-corrector/references/layout.md)。

---

> 候选版以英文文本校对、词库和反馈为主。图像适配和复杂版面仍属试验功能。[版本和升级说明](VERSIONING.md#中文说明)

[![Tests](https://github.com/ErrorCodeEverywhere/adaptive-ocr-corrector/actions/workflows/tests.yml/badge.svg)](https://github.com/ErrorCodeEverywhere/adaptive-ocr-corrector/actions/workflows/tests.yml)
![Python 3.9+](https://img.shields.io/badge/python-3.9%2B-blue)
[![License: MIT](https://img.shields.io/badge/license-MIT-green.svg)](LICENSE)

[English](README.md) · [如何安装](#如何安装) · [Python 快速上手](#python-快速上手) · [Agent Skill](#agent-skill) · [命令行](#命令行) · [OCR 效果对比](#ocr-效果对比) · [历史测试](#历史测试)

OCR 把 `cell size` 读成了 `cen size`。要把所有 `cen` 都换成 `cell` 吗？按下面的示例规则，附近有 `size` 时，程序会建议改为 `cell`。缺少线索时，它会保留原文，提示复核。

**Adaptive OCR Corrector** 根据项目词库和目录校对 OCR 文本。Python 库、命令行和 Agent Skill 共用同一套本地代码。你可以对照原文检查建议，也能撤回错误的反馈。默认纠错功能无需外部 API 或第三方运行时包。

## 自动选择本地 OCR

**0.22.0a1** 增加三种可选策略。Fast 优先使用一个可用引擎。Balanced 会检查小字、数字和识别警告。Accurate 主动核对第二份读数。根据已配置的模型，最多调用四个引擎。选用路由时默认 Balanced，原有单引擎命令仍可用。

~~~sh
adaptive-ocr-image page.png --engine auto --strategy balanced --server ./llama/llama-server --model-dir ./models
~~~

该命令只使用本地视觉模型。要复现上图的四引擎配置，还需指定 PP-OCRv5 的检测和行识别目录。[完整安装示例](skills/ocr-context-corrector/references/routing.md#中文说明) · [评估与限制](benchmarks/routing.md)

<!-- ocr-comparison:start -->
## OCR 效果对比

### 1.0.0 · 六引擎同图实测

Python 列为按需分区。完整流程使用独立 Skill、严格复核和英文校对。全对张数和总耗时均按完整流程统计。

| 尺寸 | 引擎 | 原图 | 放大 2× | Python | 完整流程 | 全对 / 48 | 总秒数 |
|---|---|---:|---:|---:|---:|---:|---:|
| 100% | GLM-OCR | 95.856% | 97.368% | 98.353% | 98.353% | 35 | 10.65 |
| 100% | Tesseract.js | 86.790% | 87.060% | 98.518% | 98.518% | 36 | 11.01 |
| 100% | PaddleOCR-VL-1.8 | 96.374% | 96.540% | 98.601% | 98.601% | 43 | 12.49 |
| 100% | PP-OCRv5 | 86.676% | 86.656% | 98.063% | 98.063% | 26 | 37.00 |
| 100% | Windows OCR | 97.783% | 97.928% | 97.617% | 97.617% | 20 | 1.29 |
| 100% | Qwen3-VL-2B | 94.944% | 96.519% | 98.270% | 98.270% | 34 | 16.11 |
| 75% | GLM-OCR | 96.467% | 95.835% | 98.964% | 98.964% | 33 | 8.71 |
| 75% | Tesseract.js | 85.081% | 86.189% | 97.990% | 97.990% | 33 | 9.77 |
| 75% | PaddleOCR-VL-1.8 | 95.234% | 95.659% | 99.161% | 99.161% | 38 | 10.97 |
| 75% | PP-OCRv5 | 84.936% | 86.707% | 98.746% | 98.746% | 27 | 33.67 |
| 75% | Windows OCR | 92.261% | 95.959% | 95.866% | 95.866% | 9 | 1.09 |
| 75% | Qwen3-VL-2B | 90.147% | 96.819% | 98.860% | 98.860% | 31 | 14.18 |
| 50% | GLM-OCR | 40.945% | 95.493% | 98.177% | 98.177% | 31 | 7.50 |
| 50% | Tesseract.js | 21.115% | 78.802% | 90.427% | 90.427% | 1 | 7.41 |
| 50% | PaddleOCR-VL-1.8 | 93.659% | 92.851% | 98.177% | 98.177% | 32 | 10.29 |
| 50% | PP-OCRv5 | 80.180% | 81.465% | 97.379% | 97.400% | 15 | 31.03 |
| 50% | Windows OCR | 4.051% | 41.794% | 39.940% | 39.940% | 0 | 1.04 |
| 50% | Qwen3-VL-2B | 48.104% | 95.099% | 97.980% | 97.980% | 28 | 13.15 |

[Methods / 方法](benchmarks/six100.md) · [Data / 数据](benchmarks/six100.csv)

### 0.41 · 六引擎同图实测

每个引擎均处理全部 144 张图片，预热后轮换四种配置。时间为 0.41 按需处理总秒数。部分时段有其他任务运行，耗时不可用于速度排名。

| 尺寸 | 引擎 | 原图 | 放大 2× | 0.40 | 0.41 | 全对 / 48 | 总秒数 |
|---|---|---:|---:|---:|---:|---:|---:|
| 100% | GLM-OCR | 95.856% | 97.368% | 98.270% | 98.353% | 35 | 12.47 |
| 100% | Tesseract.js | 86.790% | 87.060% | 98.518% | 98.518% | 36 | 15.62 |
| 100% | PaddleOCR-VL-1.8 | 96.374% | 96.540% | 98.581% | 98.601% | 43 | 13.31 |
| 100% | PP-OCRv5 | 86.676% | 86.656% | 97.980% | 98.063% | 26 | 47.48 |
| 100% | Windows OCR | 97.783% | 97.928% | 97.513% | 97.617% | 20 | 1.67 |
| 100% | Qwen3-VL-2B | 94.944% | 96.519% | 98.166% | 98.270% | 34 | 15.37 |
| 75% | GLM-OCR | 96.467% | 95.835% | 98.902% | 98.964% | 33 | 8.50 |
| 75% | Tesseract.js | 85.081% | 86.189% | 97.980% | 97.990% | 33 | 14.04 |
| 75% | PaddleOCR-VL-1.8 | 95.234% | 95.659% | 99.119% | 99.161% | 38 | 11.32 |
| 75% | PP-OCRv5 | 84.936% | 86.707% | 98.684% | 98.746% | 27 | 44.11 |
| 75% | Windows OCR | 92.261% | 95.959% | 95.825% | 95.866% | 9 | 1.43 |
| 75% | Qwen3-VL-2B | 90.147% | 96.819% | 98.798% | 98.860% | 31 | 14.19 |
| 50% | GLM-OCR | 40.945% | 95.493% | 98.177% | 98.177% | 31 | 7.46 |
| 50% | Tesseract.js | 21.115% | 78.802% | 90.427% | 90.427% | 1 | 10.61 |
| 50% | PaddleOCR-VL-1.8 | 93.659% | 92.851% | 98.177% | 98.177% | 32 | 10.71 |
| 50% | PP-OCRv5 | 80.180% | 81.465% | 97.379% | 97.379% | 15 | 38.01 |
| 50% | Windows OCR | 4.051% | 41.794% | 39.940% | 39.940% | 0 | 1.44 |
| 50% | Qwen3-VL-2B | 48.104% | 95.099% | 97.980% | 97.980% | 28 | 12.85 |

[Results and limitations / 分项结果与局限](benchmarks/six41.md) · [Data / 数据](benchmarks/six41.json)


#### 0.41 早期专项测试

<picture>
  <source media="(max-width: 600px)" srcset="benchmarks/prose41-zh-CN-mobile.svg">
  <img src="benchmarks/prose41-zh-CN.svg" width="100%" alt="英文字符正确率与漏报">
</picture>

0.41 对小字更谨慎。双栏正文中的引号只有在首个字形提供依据时才会生成预览。新增提醒会增加人工复核量。

[方法与局限](benchmarks/prose41.md) · [历次结果](#ocr-效果对比)

### 0.41 · 小字复核与双栏引号

两引擎分别实测相同的 144 张新图。旧图回放不含模型耗时。漏报和全对仍提示均按图片计数。

| 组别 | 版本 | 字符正确率 | 复核 | 全对仍提示 | 漏报 |
|---|---|---:|---:|---:|---:|
| Tesseract.js | 0.40 | 95.642% | 47 | 16 | 44 |
| Tesseract.js | 0.41 | 95.645% | 75 | 23 | 22 |
| Windows OCR | 0.40 | 77.759% | 49 | 4 | 72 |
| Windows OCR | 0.41 | 77.808% | 80 | 8 | 43 |
| 回放 1,500 | 0.40 | 99.358% | 720 | 517 | 384 |
| 回放 1,500 | 0.41 | 99.390% | 898 | 631 | 305 |
| 回放 162 | 0.40 | 99.781% | 106 | 89 | 11 |
| 回放 162 | 0.41 | 99.781% | 124 | 104 | 8 |

[Method / 方法](benchmarks/prose41.md) · [Python / Skill](skills/ocr-context-corrector/references/mixed-page.md#small-text-and-quotes)


<picture>
  <source media="(max-width: 600px)" srcset="benchmarks/clean40-zh-CN-mobile.svg">
  <img src="benchmarks/clean40-zh-CN.svg" width="100%" alt="新图含符号正确率 · 0.39 92.64% → 0.40 99.78%">
</picture>

0.40 为有表格线的完整 HTML 表格提供纯文本预览。原始读数保留。普通单段文字减少复核提示，也可能漏掉错误。逐字核对时可启用 `--strict-review`。

[实测、回放与漏报](benchmarks/clean40.md) · [历次结果](#ocr-效果对比)

### 0.40 · 表格文字与复核

新组使用同一批来源中的新内容。旧组回放沿用 0.39 的模型读数。漏报按存在字符差异但未提示复核的图片计算。

| 组别 | 版本 | 含符号正确率 | 全对图片 | 提示复核 | 全对仍提示 | 漏报 |
|---|---|---:|---:|---:|---:|---:|
| 新实测 | 0.39 | 92.643% | 129/162 | 160 | 127 | 0 |
| 新实测 | 0.40 | 99.781% | 134/162 | 106 | 89 | 11 |
| 新实测 | 0.40 严格 | 99.781% | 134/162 | 162 | 134 | 0 |
| 旧回放 | 0.39 | 94.428% | 883/1500 | 1203 | 876 | 290 |
| 旧回放 | 0.40 | 99.358% | 913/1500 | 720 | 517 | 384 |
| 旧回放 | 0.40 严格 | 99.358% | 913/1500 | 1203 | 906 | 290 |

[Method / 方法](benchmarks/clean40.md) · [Python / Skill](skills/ocr-context-corrector/references/mixed-page.md#table-text-and-review)


<picture>
  <source media="(max-width: 600px)" srcset="benchmarks/validation39-zh-CN-mobile.svg">
  <img src="benchmarks/validation39-zh-CN.svg" width="100%" alt="英文含符号正确率 · 0.37 94.33% → 0.38 94.43%">
</picture>

0.39 沿用 0.38 识别逻辑。300 个论文和技术文档区域来自原始页面，另有 200 个重新排版的双栏和表格区域。多出的 HTML 标签计入错误。

[分项、速度与限制](benchmarks/validation39.md) · [历史对比](#ocr-效果对比)

### 0.39 · 冻结版本的独立验证

同批 500 个英文区域，各测三个尺寸。按参考字符数加权。计时另取预先抽定的 150 张图，轮换顺序，不复用模型输出。

| 读取方式 | 含符号 | 仅英数 | 全对图片 / 1,500 | 中位毫秒 | P95 毫秒 |
|---|---:|---:|---:|---:|---:|
| GLM-OCR 原图 | 85.264% | 90.534% | 588 | 166.3 | 407.6 |
| Qwen3-VL-2B 原图 | 76.626% | 77.959% | 215 | 328.3 | 636.6 |
| GLM 放大加边 | 92.035% | 95.970% | 984 | 250.4 | 490.9 |
| 0.37 按需 | 94.329% | 97.286% | 885 | 262.2 | 673.9 |
| 0.38 按需 | 94.428% | 97.403% | 883 | 266.7 | 669.1 |

[Methods / 方法](benchmarks/validation39.md) · [Counts / 计数](benchmarks/validation39.json)


<picture>
  <source media="(max-width: 600px)" srcset="benchmarks/order38-zh-CN-mobile.svg">
  <img src="benchmarks/order38-zh-CN.svg" width="100%" alt="含符号正确率 · 0.37 94.83% → 0.38 99.36%">
</picture>

0.38 先找跨栏标题下的分隔，再按栏读取。表格预览保留原始读数。重要数值仍需对照原图。 综合组 96 张图，首轮为 99.22%，完善公式预览后复测为 99.36%。另测 48 张表格，两版均为 99.79%。

[测试方法与局限](benchmarks/order38.md) · [历次对比](#ocr-效果对比)

### 0.38 · 跨栏顺序与表格符号

主指标仅忽略空白。英数指标沿用旧版规则。新组有 12 页双栏、8 页表格、4 页保留字面符号的示例和 8 页 Git 手册摘录。

| 读取方式 | 含符号 | 仅英数 | 含符号错误数 | 调用 | 总秒数 |
|---|---:|---:|---:|---:|---:|
| GLM-OCR 原图 | 93.797% | 94.999% | 1188 | 96 | 16.58 |
| Qwen3-VL 原图 | 85.161% | 90.589% | 2842 | 96 | 31.46 |
| 0.35 整图 | 93.578% | 95.501% | 1230 | 96 | 28.16 |
| 0.37 按需 | 94.831% | 96.800% | 990 | 208 | 31.98 |
| 0.38 按需 | 99.358% | 99.900% | 123 | 280 | 34.34 |

[Method / 方法](benchmarks/order38.md) · [Python / Skill](skills/ocr-context-corrector/references/mixed-page.md#selective-page-splitting)


<picture>
  <source media="(max-width: 600px)" srcset="benchmarks/select37-zh-CN-mobile.svg">
  <img src="benchmarks/select37-zh-CN.svg" width="100%" alt="留出组整页、分区、按需处理 · 93.609% / 94.408% / 97.870%">
</picture>

按需模式优先分开明显的左右栏。其他页面通常先读整图。需要逐区明细时可保留完整分区。结果随引擎和版式变化。

[方法与限制](benchmarks/select37.md) · [各档结果](#ocr-效果对比)

### 0.37 · 按需页面分区

同一对本地模型按三种方式处理同一张图。计时轮换执行顺序，每张图每种配置运行一次。不同组的内容与分母不同。

| 组别 | 图片 | 整页 | 完整分区 | 按需 | 完整 → 按需耗时 |
|---|---:|---:|---:|---:|---:|
| 留出组 | 48 | 93.609% | 94.408% | 97.870% | 16.56 s → 16.62 s |
| 调整组 | 81 | 95.906% | 97.579% | 99.983% | 40.67 s → 33.40 s |
| 回归组 | 99 | 99.810% | 99.913% | 100.000% | 66.02 s → 52.68 s |

<details><summary>按尺寸比较</summary>

| 组别 | 尺寸 | 整页 | 完整分区 | 按需 | 按需切分图数 |
|---|---:|---:|---:|---:|---:|
| 留出组 | 100% | 92.696% | 94.237% | 97.261% | 7 |
| 留出组 | 75% | 92.696% | 94.522% | 97.261% | 6 |
| 留出组 | 50% | 95.435% | 94.465% | 99.087% | 6 |
| 调整组 | 100% | 96.261% | 96.344% | 99.983% | 12 |
| 调整组 | 75% | 95.197% | 98.321% | 99.983% | 12 |
| 调整组 | 50% | 96.261% | 98.072% | 99.983% | 12 |
| 回归组 | 100% | 99.950% | 99.740% | 100.000% | 8 |
| 回归组 | 75% | 99.876% | 100.000% | 100.000% | 8 |
| 回归组 | 50% | 99.604% | 100.000% | 100.000% | 8 |

</details>

[Method / 方法](benchmarks/select37.md) · [Python / Skill](skills/ocr-context-corrector/references/mixed-page.md#selective-page-splitting)


<picture>
  <source media="(max-width: 600px)" srcset="benchmarks/mixed36-zh-CN-mobile.svg">
  <img src="benchmarks/mixed36-zh-CN.svg" width="100%" alt="整页与分区的英数正确率 · 99.810% → 99.913%">
</picture>

分区改善了双栏阅读顺序，但真实文档子集出现两次退步。普通单区域仍沿用原流程。涉及数值和单位时，请核对原图。

[测试方法](benchmarks/mixed36.md) · [按尺寸与场景查看](#ocr-效果对比)

### 0.36 · 混合页面

原图和仅放大两列直接识别。后两列用同一组本地模型，分别整图处理或分区处理。主指标忽略大小写、空格和标点。

| 尺寸 | 自动整页 | 自动分区 | 改善图 | 退步图 |
|---|---:|---:|---:|---:|
| 100% | 99.950% | 99.740% | 1 | 2 |
| 75% | 99.876% | 100.000% | 2 | 0 |
| 50% | 99.604% | 100.000% | 4 | 0 |
| 合计 | 99.810% | 99.913% | 7 | 2 |

<details><summary>六款固定引擎分档对比</summary>

| 尺寸 | 引擎 | 原图 | 仅放大 | 整页 | 分区 |
|---|---|---:|---:|---:|---:|
| 100% | GLM-OCR | 99.926% | 99.913% | 97.536% | 99.690% |
| 100% | Tesseract.js | 84.883% | 84.920% | 84.871% | 89.662% |
| 100% | PaddleOCR-VL-1.8 | 94.664% | 95.704% | 96.620% | 98.007% |
| 100% | PP-OCRv5 | 89.006% | 88.672% | 88.783% | 97.351% |
| 100% | Windows OCR | 82.555% | 83.199% | 83.199% | 87.495% |
| 100% | Qwen3-VL-2B | 98.378% | 98.217% | 99.047% | 100.000% |
| 75% | GLM-OCR | 94.354% | 99.963% | 99.876% | 99.950% |
| 75% | Tesseract.js | 82.246% | 84.747% | 84.115% | 89.352% |
| 75% | PaddleOCR-VL-1.8 | 96.261% | 96.397% | 95.072% | 97.685% |
| 75% | PP-OCRv5 | 89.068% | 89.154% | 89.142% | 97.276% |
| 75% | Windows OCR | 83.249% | 83.793% | 83.781% | 87.656% |
| 75% | Qwen3-VL-2B | 57.707% | 100.000% | 100.000% | 100.000% |
| 50% | GLM-OCR | 85.353% | 99.678% | 99.604% | 99.950% |
| 50% | Tesseract.js | 49.239% | 82.394% | 81.231% | 83.212% |
| 50% | PaddleOCR-VL-1.8 | 94.763% | 95.258% | 92.460% | 97.747% |
| 50% | PP-OCRv5 | 85.688% | 88.758% | 88.758% | 96.855% |
| 50% | Windows OCR | 27.882% | 71.970% | 71.475% | 73.406% |
| 50% | Qwen3-VL-2B | 88.052% | 99.629% | 99.740% | 99.814% |
| 合计 | GLM-OCR | 93.211% | 99.851% | 99.005% | 99.864% |
| 合计 | Tesseract.js | 72.122% | 84.020% | 83.406% | 87.409% |
| 合计 | PaddleOCR-VL-1.8 | 95.229% | 95.786% | 94.718% | 97.813% |
| 合计 | PP-OCRv5 | 87.920% | 88.861% | 88.894% | 97.161% |
| 合计 | Windows OCR | 64.562% | 79.654% | 79.485% | 82.853% |
| 合计 | Qwen3-VL-2B | 81.379% | 99.282% | 99.596% | 99.938% |

</details>

[方法与局限](benchmarks/mixed36.md) · [使用说明](skills/ocr-context-corrector/references/mixed-page.md)


<picture>
  <source media="(max-width: 600px)" srcset="benchmarks/auto35-zh-CN-mobile.svg">
  <img src="benchmarks/auto35-zh-CN.svg" width="100%" alt="英文正文 · 逐字符 99.962% / 英文表格 · 逐字符 99.693% / 数值与符号 · 整个字段 97.07%">
</picture>

在同一批截图上，自动模式的三组总分都与该组最高的固定引擎持平。实际选择了 GLM-OCR 和 Qwen。表格只在识别出列结构时才进入局部复核。

[各档与速度](#ocr-效果对比) · [路由方法与局限](benchmarks/auto35.md)

### 0.35 · 自动选择与固定引擎

同一个路由器分别配置六个、两个或单个引擎。每张图只传入像素，所有配置使用相同的处理规则。正文和表格按英数字符计分，数值组要求整个字段完全匹配。

| 配置 | 正文 | 表格 | 数值 | 36 张图耗时 |
|---|---:|---:|---:|---:|
| 六款可选 | 99.962% | 99.693% | 97.07% | — |
| GLM + Qwen | 99.962% | 99.693% | 97.07% | 6.08 s |
| GLM-OCR | 99.962% | 99.693% | 77.29% | 5.42 s |
| Tesseract.js | 99.589% | 94.379% | 57.14% | — |
| PaddleOCR-VL-1.8 | 99.797% | 98.128% | 75.95% | — |
| PP-OCRv5 | 99.901% | 97.401% | 84.25% | — |
| Windows OCR | 98.016% | 88.499% | 40.78% | — |
| Qwen3-VL-2B | 99.952% | 99.665% | 97.07% | 8.53 s |

计时仅覆盖三种配置。每组 12 张，取三轮批次的中位数，不计模型启动。六款可选与 GLM + Qwen 的回放结果相同。

<details><summary>0.35 各档正确率</summary>

| 尺寸 | 配置 | 正文 | 表格 | 数值 |
|---|---|---:|---:|---:|
| 100% | 自动 | 99.960% | 99.617% | 98.90% |
| 100% | GLM-OCR | 99.960% | 99.617% | 73.99% |
| 100% | Tesseract.js | 99.976% | 96.024% | 65.20% |
| 100% | PaddleOCR-VL-1.8 | 99.557% | 98.216% | 76.92% |
| 100% | PP-OCRv5 | 99.931% | 97.892% | 88.64% |
| 100% | Windows OCR | 99.751% | 97.066% | 49.08% |
| 100% | Qwen3-VL-2B | 99.974% | 99.892% | 98.90% |
| 75% | 自动 | 99.961% | 99.832% | 98.90% |
| 75% | GLM-OCR | 99.961% | 99.832% | 78.02% |
| 75% | Tesseract.js | 99.953% | 95.257% | 63.37% |
| 75% | PaddleOCR-VL-1.8 | 99.933% | 98.467% | 75.82% |
| 75% | PP-OCRv5 | 99.912% | 98.012% | 86.45% |
| 75% | Windows OCR | 99.383% | 94.467% | 46.15% |
| 75% | Qwen3-VL-2B | 99.966% | 99.844% | 98.90% |
| 50% | 自动 | 99.965% | 99.629% | 93.41% |
| 50% | GLM-OCR | 99.965% | 99.629% | 79.85% |
| 50% | Tesseract.js | 98.838% | 91.856% | 42.86% |
| 50% | PaddleOCR-VL-1.8 | 99.902% | 97.701% | 75.09% |
| 50% | PP-OCRv5 | 99.859% | 96.299% | 77.66% |
| 50% | Windows OCR | 94.914% | 73.964% | 27.11% |
| 50% | Qwen3-VL-2B | 99.917% | 99.257% | 93.41% |

</details>

[Method / 方法](benchmarks/auto35.md) · [Python / CLI](skills/ocr-context-corrector/references/adaptive.md)


<picture>
  <source media="(max-width: 600px)" srcset="benchmarks/six34-zh-CN-mobile.svg">
  <img src="benchmarks/six34-zh-CN.svg" width="100%" alt="英文正文 · 英数逐字符正确率 · GLM-OCR 99.962%, Tesseract.js 99.785%, PaddleOCR-VL-1.8 99.956%, PP-OCRv5 99.899%, Windows OCR 93.380%, Qwen3-VL-2B 99.952% / 英文表格 · 英数逐字符正确率 · GLM-OCR 99.693%, Tesseract.js 94.379%, PaddleOCR-VL-1.8 98.128%, PP-OCRv5 97.401%, Windows OCR 88.499%, Qwen3-VL-2B 99.665% / 数值与符号 · 整个字段完全匹配率 · GLM-OCR 77.29%, Tesseract.js 57.14%, PaddleOCR-VL-1.8 75.95%, PP-OCRv5 84.25%, Windows OCR 40.78%, Qwen3-VL-2B 97.07%">
</picture>

前两组按英数字符计分。数值组要求整个字段完全匹配。Windows OCR 在数值原图上全部空读，只加白边后有 644 张返回了文字，其中 236 张完全匹配。

[按尺寸查看](#ocr-效果对比) · [评估方法](benchmarks/six34.md)

### 0.34 · 六款引擎对照

原图指对应尺寸的输入。仅放大用双三次插值将宽高翻倍。加边列还在四周各加 32 像素白边。表格和数值的最后一列均从加边读数开始，调用同一引擎。数值候选未经确认，不计入成绩。

英文正文是 0.24 历史对照，排除了 100 组界面文案。每档有 94,848 个英数字符。自动处理可选择原图，Windows 和 Tesseract.js 还可调用 Paddle 行模型。表格每档 8,350 个英数字符。数值组每档 273 个字段，要求大小写、符号和内部空格也匹配。

<details>
<summary>英文正文 · 英数逐字符正确率 · 0.24 · 400 段 · 1,200 张</summary>

| 尺寸 | 引擎 | 原图 | 仅放大 2 倍 | 放大加边 | 自动处理 |
|---|---|---:|---:|---:|---:|
| 100% | GLM-OCR | 99.963% | 99.958% | 99.960% | 99.960% |
| 100% | Tesseract.js | 99.968% | 99.978% | 99.976% | 99.968% |
| 100% | PaddleOCR-VL-1.8 | 99.929% | 99.934% | 99.557% | 99.957% |
| 100% | PP-OCRv5 | 99.930% | 99.930% | 99.931% | 99.930% |
| 100% | Windows OCR | 99.754% | 99.755% | 99.751% | 99.779% |
| 100% | Qwen3-VL-2B | 97.660% | 99.958% | 99.974% | 99.974% |
| 75% | GLM-OCR | 99.939% | 99.964% | 99.961% | 99.961% |
| 75% | Tesseract.js | 99.725% | 99.950% | 99.953% | 99.735% |
| 75% | PaddleOCR-VL-1.8 | 99.946% | 99.922% | 99.933% | 99.974% |
| 75% | PP-OCRv5 | 93.544% | 99.919% | 99.912% | 99.909% |
| 75% | Windows OCR | 98.445% | 99.305% | 99.383% | 98.534% |
| 75% | Qwen3-VL-2B | 87.290% | 99.967% | 99.966% | 99.966% |
| 50% | GLM-OCR | 90.828% | 99.956% | 99.965% | 99.965% |
| 50% | Tesseract.js | 81.220% | 99.086% | 98.838% | 99.651% |
| 50% | PaddleOCR-VL-1.8 | 99.937% | 99.942% | 99.902% | 99.937% |
| 50% | PP-OCRv5 | 92.383% | 99.862% | 99.859% | 99.859% |
| 50% | Windows OCR | 22.048% | 93.976% | 94.914% | 81.827% |
| 50% | Qwen3-VL-2B | 49.632% | 98.695% | 99.917% | 99.917% |
| 合计 | GLM-OCR | 96.910% | 99.959% | 99.962% | 99.962% |
| 合计 | Tesseract.js | 93.638% | 99.671% | 99.589% | 99.785% |
| 合计 | PaddleOCR-VL-1.8 | 99.937% | 99.933% | 99.797% | 99.956% |
| 合计 | PP-OCRv5 | 95.286% | 99.904% | 99.901% | 99.899% |
| 合计 | Windows OCR | 73.416% | 97.679% | 98.016% | 93.380% |
| 合计 | Qwen3-VL-2B | 78.194% | 99.540% | 99.952% | 99.952% |

</details>

<details>
<summary>英文表格 · 英数逐字符正确率 · 0.34 · 119 行 · 357 张</summary>

| 尺寸 | 引擎 | 原图 | 仅放大 2 倍 | 放大加边 | 按需重读 |
|---|---|---:|---:|---:|---:|
| 100% | GLM-OCR | 99.102% | 99.341% | 99.389% | 99.617% |
| 100% | Tesseract.js | 95.341% | 95.772% | 94.970% | 96.024% |
| 100% | PaddleOCR-VL-1.8 | 98.287% | 98.539% | 97.880% | 98.216% |
| 100% | PP-OCRv5 | 96.838% | 96.204% | 96.383% | 97.892% |
| 100% | Windows OCR | 64.623% | 98.060% | 95.006% | 97.066% |
| 100% | Qwen3-VL-2B | 98.527% | 99.796% | 99.677% | 99.892% |
| 75% | GLM-OCR | 98.623% | 99.401% | 99.617% | 99.832% |
| 75% | Tesseract.js | 94.671% | 95.078% | 94.096% | 95.257% |
| 75% | PaddleOCR-VL-1.8 | 98.719% | 98.707% | 98.120% | 98.467% |
| 75% | PP-OCRv5 | 97.341% | 96.431% | 96.503% | 98.012% |
| 75% | Windows OCR | 49.880% | 94.802% | 93.018% | 94.467% |
| 75% | Qwen3-VL-2B | 97.389% | 99.365% | 99.629% | 99.844% |
| 50% | GLM-OCR | 92.838% | 98.503% | 99.198% | 99.629% |
| 50% | Tesseract.js | 66.994% | 92.443% | 90.994% | 91.856% |
| 50% | PaddleOCR-VL-1.8 | 97.329% | 97.593% | 97.365% | 97.701% |
| 50% | PP-OCRv5 | 85.820% | 96.084% | 95.174% | 96.299% |
| 50% | Windows OCR | 10.539% | 56.551% | 73.964% | 73.964% |
| 50% | Qwen3-VL-2B | 68.263% | 97.329% | 99.257% | 99.257% |
| 合计 | GLM-OCR | 96.854% | 99.082% | 99.401% | 99.693% |
| 合计 | Tesseract.js | 85.669% | 94.431% | 93.353% | 94.379% |
| 合计 | PaddleOCR-VL-1.8 | 98.112% | 98.279% | 97.788% | 98.128% |
| 合计 | PP-OCRv5 | 93.333% | 96.240% | 96.020% | 97.401% |
| 合计 | Windows OCR | 41.681% | 83.138% | 87.329% | 88.499% |
| 合计 | Qwen3-VL-2B | 88.060% | 98.830% | 99.521% | 99.665% |

</details>

<details>
<summary>数值与符号 · 整个字段完全匹配率 · 0.34 · 273 个字段 · 819 张</summary>

| 尺寸 | 引擎 | 原图 | 仅放大 2 倍 | 放大加边 | 数值复核 |
|---|---|---:|---:|---:|---:|
| 100% | GLM-OCR | 67.40% | 65.57% | 57.51% | 73.99% |
| 100% | Tesseract.js | 58.24% | 65.20% | 65.20% | 65.20% |
| 100% | PaddleOCR-VL-1.8 | 77.66% | 78.02% | 76.92% | 76.92% |
| 100% | PP-OCRv5 | 87.55% | 89.38% | 88.64% | 88.64% |
| 100% | Windows OCR | 0.00% | 49.08% | 49.08% | 49.08% |
| 100% | Qwen3-VL-2B | 94.51% | 98.17% | 98.90% | 98.90% |
| 75% | GLM-OCR | 67.77% | 58.24% | 61.90% | 78.02% |
| 75% | Tesseract.js | 31.87% | 63.37% | 63.37% | 63.37% |
| 75% | PaddleOCR-VL-1.8 | 77.29% | 77.66% | 75.82% | 75.82% |
| 75% | PP-OCRv5 | 83.52% | 87.18% | 86.45% | 86.45% |
| 75% | Windows OCR | 0.00% | 32.97% | 46.15% | 46.15% |
| 75% | Qwen3-VL-2B | 95.60% | 95.60% | 98.90% | 98.90% |
| 50% | GLM-OCR | 66.67% | 65.93% | 67.03% | 79.85% |
| 50% | Tesseract.js | 9.89% | 42.49% | 42.86% | 42.86% |
| 50% | PaddleOCR-VL-1.8 | 75.46% | 75.46% | 75.09% | 75.09% |
| 50% | PP-OCRv5 | 69.23% | 80.22% | 77.66% | 77.66% |
| 50% | Windows OCR | 0.00% | 0.00% | 27.11% | 27.11% |
| 50% | Qwen3-VL-2B | 93.41% | 92.67% | 93.41% | 93.41% |
| 合计 | GLM-OCR | 67.28% | 63.25% | 62.15% | 77.29% |
| 合计 | Tesseract.js | 33.33% | 57.02% | 57.14% | 57.14% |
| 合计 | PaddleOCR-VL-1.8 | 76.80% | 77.05% | 75.95% | 75.95% |
| 合计 | PP-OCRv5 | 80.10% | 85.59% | 84.25% | 84.25% |
| 合计 | Windows OCR | 0.00% | 27.35% | 40.78% | 40.78% |
| 合计 | Qwen3-VL-2B | 94.51% | 95.48% | 97.07% | 97.07% |

</details>


### 0.33 · 双引擎数值核对

在另一批 360 张数值图上，先用一个引擎复核，再用另一个引擎查漏。此处只统计去掉空白后仍然不同的字段，保留符号、大小写和数字。核对不会自动改字。

| 主引擎 | 错误字段 | 原来检出 | 交叉检出 | 新增误报 | 仍漏报 |
|---|---:|---:|---:|---:|---:|
| Tesseract.js | 138 | 111 | 122 | 0 | 16 |
| GLM-OCR | 45 | 33 | 33 | 10 | 12 |

[Method / 方法](benchmarks/cross33.md) · [Python / Skill](skills/ocr-context-corrector/references/cross.md)

<picture>
  <source media="(max-width: 600px)" srcset="benchmarks/values32-zh-CN-mobile.svg">
  <img src="benchmarks/values32-zh-CN.svg" width="100%" alt="字段完全匹配率 · GLM-OCR 67.28% / 62.15% / 77.29% · Tesseract.js 33.33% / 57.14% / 57.14%">
</picture>

数值模式保留首轮原文。GLM-OCR 多了 124 个完全匹配的字段，全部来自公式符号显示转换。Tesseract.js 自动结果持平。两次重读都可能漏掉同一负号或小数点。

[方法与漏报](benchmarks/values32.md) · [历次对比](#ocr-效果对比)

### 0.32 · 数值字段完全匹配率

| 引擎 | 尺寸 | 原图 | 0.31 放大 | 0.32 预览 | 完全匹配数 |
|---|---|---:|---:|---:|---:|
| GLM-OCR | 100% | 67.40% | 57.51% | 73.99% | 202 / 273 |
| GLM-OCR | 75% | 67.77% | 61.90% | 78.02% | 213 / 273 |
| GLM-OCR | 50% | 66.67% | 67.03% | 79.85% | 218 / 273 |
| GLM-OCR | 合计 | 67.28% | 62.15% | 77.29% | 633 / 819 |
| Tesseract.js | 100% | 58.24% | 65.20% | 65.20% | 178 / 273 |
| Tesseract.js | 75% | 31.87% | 63.37% | 63.37% | 173 / 273 |
| Tesseract.js | 50% | 9.89% | 42.86% | 42.86% | 117 / 273 |
| Tesseract.js | 合计 | 33.33% | 57.14% | 57.14% | 468 / 819 |

三档共享内容。单独看 99 张 SQLite 单元格截图，GLM-OCR 完全匹配 99 张，Tesseract.js 匹配 97 张。另两张的正确候选未自动采纳。

[Method / 方法](benchmarks/values32.md) · [Python / Skill](skills/ocr-context-corrector/references/values.md)

<picture>
  <source media="(max-width: 600px)" srcset="benchmarks/schedule31-zh-CN-mobile.svg">
  <img src="benchmarks/schedule31-zh-CN.svg" width="100%" alt="原生、放大、完整重读、按需重读 · GLM-OCR 96.854% / 99.401% / 99.693% / 99.693% · Tesseract.js 85.669% / 93.353% / 94.379% / 94.379%">
</picture>

按需重读与完整重读在 357 张新图上逐张输出相同的文字。需要逐格检查或担心漏读时，请保留完整模式。

[方法与耗时](benchmarks/schedule31.md) · [历次正确率](#ocr-效果对比)

### 0.31 · 表格按需重读

| 引擎 | 尺寸 | 原生 | 0.29 放大 | 0.30 完整 | 0.31 按需 | 额外调用 |
|---|---|---:|---:|---:|---:|---:|
| GLM-OCR | 100% | 99.102% | 99.389% | 99.617% | 99.617% | 54 → 25 |
| GLM-OCR | 75% | 98.623% | 99.617% | 99.832% | 99.832% | 56 → 27 |
| GLM-OCR | 50% | 92.838% | 99.198% | 99.629% | 99.629% | 24 → 15 |
| GLM-OCR | 合计 | 96.854% | 99.401% | 99.693% | 99.693% | 134 → 67 |
| Tesseract.js | 100% | 95.341% | 94.970% | 96.024% | 96.024% | 81 → 59 |
| Tesseract.js | 75% | 94.671% | 94.096% | 95.257% | 95.257% | 73 → 53 |
| Tesseract.js | 50% | 66.994% | 90.994% | 91.856% | 91.856% | 42 → 37 |
| Tesseract.js | 合计 | 85.669% | 93.353% | 94.379% | 94.379% | 196 → 149 |

另用 61 张原尺寸图交替计时，单位为秒，取三轮总耗时的中位数。

| 引擎 | 放大 | 完整 | 按需 | 较完整节省 | 相对放大开销 |
|---|---:|---:|---:|---:|---:|
| GLM-OCR | 12.51 | 22.09 | 13.57 | 38.6% | +8.5% |
| Tesseract.js | 7.24 | 10.55 | 8.17 | 22.5% | +12.9% |

[Method / 方法](benchmarks/schedule31.md) · [Python / Skill](skills/ocr-context-corrector/references/cells.md)

<picture>
  <source media="(max-width: 600px)" srcset="benchmarks/cells30-zh-CN-mobile.svg">
  <img src="benchmarks/cells30-zh-CN.svg" width="100%" alt="原生、放大加边、表格重读 · GLM-OCR 97.053% / 99.234% / 99.706% · Tesseract.js 84.963% / 92.822% / 93.808%">
</picture>

新留出的 91 行中，GLM-OCR 有 5 行受益，Tesseract.js 有 10 行受益。部分行与开发样本来自同一页面。表格模式需手动开启，建议核对每处变化。

[方法和耗时](benchmarks/cells30.md) · [历次正确率](#ocr-效果对比)

### 0.30 · 表格局部重读

| 引擎 | 尺寸 | 原生 | 0.29 放大加边 | 0.30 表格模式 | 提升（百分点） |
|---|---|---:|---:|---:|---:|
| GLM-OCR | 100% | 99.047% | 99.384% | 99.706% | +0.322 |
| GLM-OCR | 75% | 98.571% | 99.468% | 99.720% | +0.252 |
| GLM-OCR | 50% | 93.542% | 98.851% | 99.692% | +0.841 |
| GLM-OCR | 合计 | 97.053% | 99.234% | 99.706% | +0.472 |
| Tesseract.js | 100% | 94.382% | 93.864% | 94.746% | +0.883 |
| Tesseract.js | 75% | 94.088% | 93.584% | 95.209% | +1.625 |
| Tesseract.js | 50% | 66.419% | 91.020% | 91.468% | +0.448 |
| Tesseract.js | 合计 | 84.963% | 92.822% | 93.808% | +0.985 |

每档 7,138 个英数字符。比较同一份放大读数和局部重读预览，不含后续通用清理。37 张原尺寸样本的总耗时分别变为 1.98 倍和 1.49 倍。

[Method / 方法](benchmarks/cells30.md) · [Python / Skill](skills/ocr-context-corrector/references/cells.md)

<picture>
  <source media="(max-width: 600px)" srcset="benchmarks/field29-zh-CN-mobile.svg">
  <img src="benchmarks/field29-zh-CN.svg" width="100%" alt="原生、放大加边、0.28 未学习、0.29 复核后 · GLM-OCR 94.099% / 99.890% / 99.890% / 99.890% · Tesseract.js 74.488% / 96.688% / 96.698% / 96.698%">
</picture>

学习后，两款引擎在新页面上的自动正确率均未提高。Tesseract.js 在 6 个新位置提示了同一种错拼。建议仍需核对原图。

[条件与限制](benchmarks/field29.md) · [历次正确率](#ocr-效果对比)

### 0.29 · 跨页面验证

| 引擎 | 尺寸 | 原生 | 放大加边 | 0.28 未学习 | 0.29 复核后 |
|---|---|---:|---:|---:|---:|
| GLM-OCR | 100% | 98.957% | 99.865% | 99.865% | 99.865% |
| GLM-OCR | 75% | 98.079% | 99.865% | 99.865% | 99.865% |
| GLM-OCR | 50% | 85.262% | 99.940% | 99.940% | 99.940% |
| GLM-OCR | 合计 | 94.099% | 99.890% | 99.890% | 99.890% |
| Tesseract.js | 100% | 98.154% | 98.327% | 98.327% | 98.327% |
| Tesseract.js | 75% | 90.192% | 98.387% | 98.394% | 98.394% |
| Tesseract.js | 50% | 35.119% | 93.351% | 93.374% | 93.374% |
| Tesseract.js | 合计 | 74.488% | 96.688% | 96.698% | 96.698% |

后两列在放大加边后执行项目复核及通用清理。每款最多模拟检查 20 条，GLM-OCR 只有 16 条候选。两版在相同预算下输出一致。每档 13,326 个英数参考字符。

[Method / 实验方法](benchmarks/field29.md) · [Python / Skill](skills/ocr-context-corrector/references/plan.md)

<picture>
  <source media="(max-width: 600px)" srcset="benchmarks/queue28-zh-CN-mobile.svg">
  <img src="benchmarks/queue28-zh-CN.svg" width="100%" alt="复核收益 · 2.83 / 3.57 / 8.53">
</picture>

每张面板只选一个尺寸时，检查前 20 条平均能找到 8.53 处可修正的拼写，原顺序为 2.13 处。排序不会自动改字。三档合并时，同一内容会重复出现。

[排序方法和限制](benchmarks/queue28.md) · [英数正确率](#ocr-效果对比)

### 0.28 · 复核顺序

每张新面板随机选一档，按尺寸均分，重复 30 次。表中为两款引擎合计复核固定条数时，能完整改对的平均词位数。

| 检查条数 | 原顺序 | 随机期望 | 新排序 |
|---:|---:|---:|---:|
| 5 | 0.33 | 0.42 | 2.83 |
| 10 | 0.33 | 0.84 | 3.57 |
| 20 | 2.13 | 1.69 | 8.53 |

| 新面板 | 放大加边 | 0.27 严格 | 0.28 排序后，确认前 |
|---|---:|---:|---:|
| GLM-OCR | 99.872% | 99.872% | 99.872% |
| Tesseract.js | 97.536% | 97.599% | 97.599% |

新面板只测了放大加边输入，每款引擎三档共 60,273 个英数字符。原图对照见下方旧测试。

[Method / 实验方法](benchmarks/queue28.md) · [Python / Skill](skills/ocr-context-corrector/references/queue.md)

<picture>
  <source media="(max-width: 600px)" srcset="benchmarks/precision27-zh-CN-mobile.svg">
  <img src="benchmarks/precision27-zh-CN.svg" width="100%" alt="原生、放大加边、0.26、0.27 严格模式 · GLM-OCR 88.965% / 99.857% / 99.776% / 99.857% · Tesseract.js 73.115% / 98.349% / 98.324% / 98.385%">
</picture>

在这批合成图上，严格模式避免了旧模式的 78 处误改，也放弃了 12 处正确修改。与放大加边相比，GLM-OCR 持平，Tesseract.js 仅在 50% 小字上有提升。

[实验方法](benchmarks/precision27.md) · [历次正确率对比](#ocr-效果对比)

### 0.27 · 同名冲突与误改

| 引擎 | 尺寸 | 原生 | 放大加边 | 0.26 | 0.27 严格 |
|---|---|---:|---:|---:|---:|
| GLM-OCR | 100% | 99.838% | 99.987% | 99.895% | 99.987% |
| GLM-OCR | 75% | 98.887% | 99.987% | 99.895% | 99.987% |
| GLM-OCR | 50% | 68.170% | 99.597% | 99.540% | 99.597% |
| GLM-OCR | 合计 | 88.965% | 99.857% | 99.776% | 99.857% |
| Tesseract.js | 100% | 99.877% | 99.956% | 99.873% | 99.956% |
| Tesseract.js | 75% | 98.369% | 99.790% | 99.706% | 99.790% |
| Tesseract.js | 50% | 21.099% | 95.301% | 95.393% | 95.410% |
| Tesseract.js | 合计 | 73.115% | 98.349% | 98.324% | 98.385% |

每档 22,812 个英数字符。两个版本都使用放大加边后的文字和同一批模拟纠错记录。结果只计项目校对层。旧版图表使用其他样本，请在同一张表内比较。

[Method / 实验方法](benchmarks/precision27.md) · [Python / Skill](skills/ocr-context-corrector/references/precision.md)

<picture>
  <source media="(max-width: 600px)" srcset="benchmarks/transfer26-zh-CN-mobile.svg">
  <img src="benchmarks/transfer26-zh-CN.svg" width="100%" alt="放大基线、0.25、0.26、额外 24 条保留记录 · GLM-OCR 99.910% / 99.586% / 99.765% / 99.919% · Tesseract.js 96.035% / 95.971% / 96.005% / 96.138%">
</picture>

仅用纠错记录时，0.26 在这组易混名称上超过 0.25，仍落后于直接放大。加入模拟保留反馈后，总正确率略高于放大基线，原尺寸两款均退步。

[实验条件](benchmarks/transfer26.md) · [原生与放大对照](#ocr-效果对比)

### 0.26 · 新名称与相似名称

| 引擎 | 尺寸 | 原生 | 放大加边 | 0.25 | 仅上下文 | 0.26 迁移 | 另加 24 条保留 |
|---|---|---:|---:|---:|---:|---:|---:|
| GLM-OCR | 100% | 99.878% | 99.996% | 99.664% | 99.839% | 99.830% | 99.987% |
| GLM-OCR | 75% | 98.875% | 99.983% | 99.651% | 99.826% | 99.821% | 99.978% |
| GLM-OCR | 50% | 69.732% | 99.751% | 99.442% | 99.608% | 99.642% | 99.791% |
| GLM-OCR | 合计 | 89.495% | 99.910% | 99.586% | 99.757% | 99.765% | 99.919% |
| Tesseract.js | 100% | 99.690% | 99.926% | 99.560% | 99.730% | 99.730% | 99.900% |
| Tesseract.js | 75% | 95.845% | 97.907% | 97.772% | 97.711% | 97.750% | 97.920% |
| Tesseract.js | 50% | 16.141% | 90.273% | 90.582% | 90.329% | 90.534% | 90.595% |
| Tesseract.js | 合计 | 70.559% | 96.035% | 95.971% | 95.923% | 96.005% | 96.138% |

每档 22,935 个英数字符。所有学习列均从放大加边的输出开始，仅计项目层。两款引擎在词库外新词上都没有改进。

[Method / 实验方法](benchmarks/transfer26.md) · [Python / Skill](skills/ocr-context-corrector/references/contextual.md)

<picture>
  <source media="(max-width: 600px)" srcset="benchmarks/learning-zh-CN-mobile.svg">
  <img src="benchmarks/learning-zh-CN.svg" width="100%" alt="输入、原学习策略、保守策略的英数正确率。 natural GLM-OCR 99.997% / 99.969% / 99.997% natural Tesseract.js 99.473% / 99.458% / 99.475% cards GLM-OCR 99.941% / 99.694% / 99.957% cards Tesseract.js 90.243% / 90.757% / 90.502% check GLM-OCR 99.862% / 96.872% / 99.822% check Tesseract.js 89.207% / 87.334% / 89.353%">
</picture>

[反馈实验设计与限制](benchmarks/learning.md) · [六种 OCR 原生与放大对比](#ocr-效果对比)

### 0.25 · 反馈回放

| 来源 | 引擎 | 反馈数 | 原生 | 放大加边 | 静态词库 | 仅反馈 | 组合学习 | 保守策略 |
| --- | --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| 文档 | GLM-OCR | 61 | 96.4517% | 99.9972% | 99.9915% | 99.9602% | 99.9687% | 99.9972% |
| 文档 | Tesseract.js | 500 | 93.0768% | 99.4734% | 99.4715% | 99.4601% | 99.4582% | 99.4752% |
| 名称 | GLM-OCR | 500 | 87.6651% | 99.9405% | 99.3566% | 99.9581% | 99.6945% | 99.9567% |
| 名称 | Tesseract.js | 500 | 72.3576% | 90.2429% | 90.4565% | 90.4997% | 90.7566% | 90.5025% |

除原生列外，各列使用相同的放大加边图片。后四列再做文字处理。保守策略需主动启用。[实验方法和相似名称挑战结果](benchmarks/learning.md)。

### 0.24 · 早期独立对比

<picture>
  <source media="(max-width: 600px)" srcset="benchmarks/independent-zh-CN-mobile.svg">
  <img src="benchmarks/independent-zh-CN.svg" width="100%" alt="每档 500 段，依次为原图、只放大 2 倍、放大加边、自动处理的英数正确率。 100% · PP-OCRv5 99.934% / 99.934% / 99.935% / 99.934% · Windows OCR 99.007% / 99.769% / 99.765% / 99.790% · Tesseract.js 99.968% / 99.975% / 99.974% / 99.968% · GLM-OCR 99.964% / 99.960% / 99.962% / 99.962% · Qwen3-VL-2B 97.753% / 99.959% / 99.975% / 99.975% · PaddleOCR-VL-1.8 99.934% / 99.938% / 99.586% / 99.960% · Accurate 99.962% 75% · PP-OCRv5 93.951% / 99.923% / 99.917% / 99.909% · Windows OCR 94.346% / 98.579% / 99.416% / 98.589% · Tesseract.js 99.653% / 99.949% / 99.951% / 99.717% · GLM-OCR 99.928% / 99.965% / 99.964% / 99.964% · Qwen3-VL-2B 88.011% / 99.968% / 99.968% / 99.968% · PaddleOCR-VL-1.8 99.950% / 99.927% / 99.937% / 99.975% · Accurate 99.964% 50% · PP-OCRv5 92.746% / 99.818% / 99.818% / 99.807% · Windows OCR 20.629% / 90.192% / 91.366% / 82.874% · Tesseract.js 79.873% / 98.818% / 98.587% / 99.210% · GLM-OCR 91.115% / 99.957% / 99.967% / 99.967% · Qwen3-VL-2B 50.898% / 98.632% / 99.920% / 99.920% · PaddleOCR-VL-1.8 99.693% / 99.799% / 99.907% / 99.693% · Accurate 99.967%">
</picture>

**本次 1,500 张图上，GLM-OCR 放大两倍并加 32 像素白边，与准确模式的输出逐张相同。** 相比只放大，准确模式少了 11 次英数编辑，综合正确率提高 0.0036 个百分点。

[新来源、计分与限制](benchmarks/independent.md) · [分档对比](#ocr-效果对比)


各组使用同一份 GLM-OCR 权重。准确模式在放大加边后加入英文复核和多引擎交叉检查。均衡模式按条件追加核对。

| 比例 | GLM 原生 | 只放大 | 放大加边 | 均衡模式 | 准确模式 | 较原生（百分点） | 较放大（百分点） | 较放大加边（百分点） |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| 100% | 99.964% | 99.960% | 99.962% | 99.962% | 99.962% | −0.003 | +0.002 | +0.000 |
| 75% | 99.928% | 99.965% | 99.964% | 99.964% | 99.964% | +0.036 | −0.002 | +0.000 |
| 50% | 91.115% | 99.957% | 99.967% | 99.967% | 99.967% | +8.853 | +0.011 | +0.000 |
| 合计 | 97.002% | 99.961% | 99.964% | 99.964% | 99.964% | +2.962 | +0.004 | +0.000 |

变化以百分点计，使用未舍入分数。[计数和测试方法](benchmarks/independent.md)。

### 0.23 · 旧回归集

<picture>
  <source media="(max-width: 600px)" srcset="benchmarks/engines-zh-CN-mobile.svg">
  <img src="benchmarks/engines-zh-CN.svg" width="100%" alt="500 段英文。原生及增强后的英数字符正确率，末列为英数全对段数。 100% · PP-OCRv5 83.751% / 99.917% / 424 · Windows OCR 98.200% / 98.701% / 188 · Tesseract.js 99.704% / 99.713% / 285 · GLM-OCR 99.926% / 99.982% / 486 · Qwen3-VL-2B 76.890% / 99.911% / 449 · PaddleOCR-VL-1.8 98.976% / 99.878% / 467 75% · PP-OCRv5 77.834% / 99.828% / 345 · Windows OCR 96.824% / 97.337% / 60 · Tesseract.js 97.857% / 97.876% / 87 · GLM-OCR 98.959% / 99.986% / 486 · Qwen3-VL-2B 56.187% / 99.866% / 436 · PaddleOCR-VL-1.8 99.425% / 99.881% / 464 50% · PP-OCRv5 67.780% / 99.625% / 250 · Windows OCR 1.455% / 95.454% / 55 · Tesseract.js 40.129% / 95.192% / 14 · GLM-OCR 0.000% / 99.951% / 457 · Qwen3-VL-2B 0.000% / 99.660% / 357 · PaddleOCR-VL-1.8 99.430% / 99.802% / 420 三档综合正确率（越高越好） · 0.20 PP-OCRv5 99.790% · GLM-OCR 99.973% · Qwen3-VL-2B 99.812% · PaddleOCR-VL-1.8 99.853%">
</picture>

**GLM-OCR 英数综合正确率** · 0.21 单独识别 99.972% → 0.22 准确模式 99.973%。图顶的百分点变化以 0.20 的 PP-OCRv5 为基准。

[三种复核模式](benchmarks/routing.md) · [实验方法与严格评分](benchmarks/vision.md) · [Gemini 小样本对照](benchmarks/model-study.md)

**0.23.0a1** · 识别文本与 0.22 相同，准确模式需要人工检查的图片从 578 张降至 538 张。

### 0.23 · 人工复核与普通提示

| 策略 | 0.22 需复核 | 0.23 需复核 | 降为普通提示 |
| --- | ---: | ---: | ---: |
| Fast | 0 | 0 | 0 |
| Balanced | 182 | 180 | 2 |
| Accurate | 578 | 538 | 40 |

1,500 张图的识别文字均未改变。准确模式降级的 40 张图中，英数均正确，20 张仍有标点或大小写等差异。需要保留原有复核要求时，加上 --strict-review。[测试说明](benchmarks/review.md)

### 0.22 · 复核模式与格式清理

<picture>
  <source media="(max-width: 600px)" srcset="benchmarks/routing-zh-CN-mobile.svg">
  <img src="benchmarks/routing-zh-CN.svg" width="100%" alt="每档 500 段。各行依次为 0.21 和 0.22 的英数正确率。 100% · Fast 99.9814% / 99.9814% · Balanced 99.9814% / 99.9814% · Accurate 99.9814% / 99.9821% · PaddleOCR-VL 98.9761% / 99.8777% 75% · Fast 99.9864% / 99.9864% · Balanced 99.9864% / 99.9864% · Accurate 99.9864% / 99.9864% · PaddleOCR-VL 99.4251% / 99.8806% 50% · Fast 99.9492% / 99.9492% · Balanced 99.9492% / 99.9499% · Accurate 99.9492% / 99.9507% · PaddleOCR-VL 99.4301% / 99.8019%">
</picture>

[路由与新样本测试](benchmarks/routing.md) · [视觉模型](benchmarks/vision.md) · [Gemini 小样本](benchmarks/model-study.md)

### 上一版 · 0.21.0a1

<picture>
  <source media="(max-width: 600px)" srcset="benchmarks/vision-zh-CN-mobile.svg">
  <img src="benchmarks/vision-zh-CN.svg" width="100%" alt="500 段英文。原生及增强后的英数字符正确率，末列为英数全对段数。 100% · PP-OCRv5 83.751% / 99.917% / 424 · Windows OCR 98.200% / 98.701% / 188 · Tesseract.js 99.704% / 99.713% / 285 · GLM-OCR 99.926% / 99.981% / 485 · Qwen3-VL-2B 76.890% / 99.911% / 449 · PaddleOCR-VL-1.8 98.976% / 98.976% / 413 75% · PP-OCRv5 77.834% / 99.828% / 345 · Windows OCR 96.824% / 97.337% / 60 · Tesseract.js 97.857% / 97.876% / 87 · GLM-OCR 98.959% / 99.986% / 486 · Qwen3-VL-2B 56.187% / 99.866% / 436 · PaddleOCR-VL-1.8 99.425% / 99.425% / 442 50% · PP-OCRv5 67.780% / 99.625% / 250 · Windows OCR 1.455% / 95.454% / 55 · Tesseract.js 40.129% / 95.192% / 14 · GLM-OCR 0.000% / 99.949% / 455 · Qwen3-VL-2B 0.000% / 99.660% / 357 · PaddleOCR-VL-1.8 99.430% / 99.430% / 408 三档综合正确率（越高越好） · 0.20 PP-OCRv5 99.790% · GLM-OCR 99.972% · Qwen3-VL-2B 99.812% · PaddleOCR-VL-1.8 99.277%">
</picture>

**英数综合正确率** · 0.20 PP-OCRv5 99.790% → 0.21 GLM-OCR 99.972%。

基准为 0.20.0a1 的 PP-OCRv5 自动选图与局部重读。新模型需要手动选择。跨版本对比同时改变了模型和输入处理方式。在这批图片上，后续英文拼写复核没有进一步减少英数编辑。

| 比例 | 模型 | 原生 | 增强后 | 较 0.20（百分点） | 编辑数 | 严格正确率 |
| --- | --- | ---: | ---: | ---: | ---: | ---: |
| 100% | GLM-OCR | 99.926% | 99.981% | +0.064 | 26 | 99.369% |
| 100% | Qwen3-VL-2B | 76.890% | 99.911% | -0.006 | 125 | 99.628% |
| 100% | PaddleOCR-VL-1.8 | 98.976% | 98.976% | -0.941 | 1,432 | 98.016% |
| 75% | GLM-OCR | 98.959% | 99.986% | +0.158 | 19 | 99.391% |
| 75% | Qwen3-VL-2B | 56.187% | 99.866% | +0.038 | 187 | 99.520% |
| 75% | PaddleOCR-VL-1.8 | 99.425% | 99.425% | -0.403 | 804 | 98.703% |
| 50% | GLM-OCR | 0.000% | 99.949% | +0.325 | 71 | 99.286% |
| 50% | Qwen3-VL-2B | 0.000% | 99.660% | +0.036 | 475 | 99.089% |
| 50% | PaddleOCR-VL-1.8 | 99.430% | 99.430% | -0.194 | 797 | 98.530% |

严格口径保留大小写和标点，只去空白。这是英文段落回归测试，最初 50 段参与过配置选择。

### 上一版 · 0.20.0a1

<picture>
  <source media="(max-width: 600px)" srcset="benchmarks/ocr-zh-CN-mobile.svg">
  <img src="benchmarks/ocr-zh-CN.svg" width="100%" alt="500 段英文，原生、单引擎、加 Paddle 重读。 100% · Windows OCR 98.200% / 98.543% / 98.701% · Tesseract.js 99.704% / 99.705% / 99.713% · PaddleOCR 83.751% / 92.510% / 99.917% 75% · Windows OCR 96.824% / 97.031% / 97.337% · Tesseract.js 97.857% / 97.862% / 97.876% · PaddleOCR 77.834% / 97.648% / 99.828% 50% · Windows OCR 1.455% / 60.404% / 95.454% · Tesseract.js 40.129% / 95.067% / 95.192% · PaddleOCR 67.780% / 99.625% / 99.625%">
</picture>

每档 500 段相同的英文正文，共 139,858 个参考英数字符。正确率越高越好。

| 比例 | 引擎 | 原生 | 上版¹ | 仅预处理 | 单引擎复核 | 加 Paddle 重读 |
| --- | --- | ---: | ---: | ---: | ---: | ---: |
| 100% | PaddleOCR | 83.751% | **99.917%** | 92.510% | 92.510% | **99.917%** |
| 100% | Windows OCR | 98.200% | 98.529% | 98.363% | 98.543% | **98.701%** |
| 100% | Tesseract.js | 99.704% | **99.713%** | 99.704% | 99.705% | **99.713%** |
| 75% | PaddleOCR | 77.834% | **99.828%** | 97.523% | 97.648% | **99.828%** |
| 75% | Windows OCR | 96.824% | 97.179% | 96.998% | 97.031% | **97.337%** |
| 75% | Tesseract.js | 97.857% | **97.876%** | 97.857% | 97.862% | **97.876%** |
| 50% | PaddleOCR | 67.780% | **99.625%** | 99.617% | **99.625%** | **99.625%** |
| 50% | Windows OCR | 1.455% | **95.454%** | 60.400% | 60.404% | **95.454%** |
| 50% | Tesseract.js | 40.129% | 41.785% | 95.051% | 95.067% | **95.192%** |

¹ PaddleOCR 的上版为 0.19.1a1 自动模式。Windows 和 Tesseract.js 当时还没有图片适配器，使用 0.18.0a1 加重读作为基线。

仅预处理列是单引擎选图后的首次识别，随后一列加入版面和文字复核。启用 Paddle 重读后，Windows 对小字保留原尺寸以便恢复漏行，因此首次识别也会改变。

样本是从 Python 文档和英文书籍紧贴段落裁出的截图，边距会影响原生分数。选图规则曾用本批数据调整，属于回归测试。主指标忽略大小写、标点和空白。[方法和限制](benchmarks/README.md) · [早期固定输入测试](benchmarks/results.md)

<details>
<summary>早期实验 · 50 段与 Gemini 小样本</summary>

<picture>
  <source media="(max-width: 600px)" srcset="benchmarks/models-zh-CN-mobile.svg">
  <img src="benchmarks/models-zh-CN.svg" width="100%" alt="50 段英文。各行依次为原生、固定放大两倍加白边、自动处理与复核的英数字符正确率。 100% · PP-OCRv5 83.639% / 99.879% / 99.865%. Windows OCR 98.339% / 98.581% / 98.966%. Tesseract.js 99.722% / 99.843% / 99.722%. PaddleOCR-VL-1.8 99.023% / 97.826% / 98.831%. GLM-OCR 99.993% / 99.979% / 100.000%. Qwen3-VL-2B 68.062% / 99.914% / 80.210%.  75% · PP-OCRv5 79.789% / 99.808% / 99.750%. Windows OCR 96.122% / 98.253% / 97.041%. Tesseract.js 96.863% / 99.850% / 96.863%. PaddleOCR-VL-1.8 99.587% / 98.660% / 99.130%. GLM-OCR 98.988% / 99.979% / 99.772%. Qwen3-VL-2B 54.060% / 99.872% / 71.541%.  50% · PP-OCRv5 70.008% / 99.572% / 99.587%. Windows OCR 1.454% / 59.564% / 94.054%. Tesseract.js 40.714% / 94.760% / 95.052%. PaddleOCR-VL-1.8 98.995% / 98.161% / 98.161%. GLM-OCR 0.000% / 99.936% / 99.936%. Qwen3-VL-2B 0.000% / 99.722% / 99.722%. Gemini Neon 仅测其中 4 段，三档分别为 100.000% / 100.000% / 100.000%">
</picture>

[Method / 实验方法](benchmarks/model-study.md)

</details>
<!-- ocr-comparison:end -->

## 直接读取英文 PNG

**0.21.0a1** 新增三个本地视觉模型入口。单段英文可选 GLM-OCR、Qwen3-VL-2B 或 PaddleOCR-VL-1.8。可复用已运行的本机服务，也可以让工具自动启动并关闭模型。只有主动选择时才启用，模型权重不随源码分发。[安装和示例](skills/ocr-context-corrector/references/vision.md#中文说明)

已在本机 8080 端口启动 GLM-OCR 时，可运行以下命令。

~~~sh
adaptive-ocr-image page.png --engine glm-ocr --port 8080
~~~

**0.20.0a1** 支持 Windows OCR 和 Tesseract.js。两者默认独立运行，只有指定本地 `--reader` 才启用 Paddle 局部重读。以下示例需要 Windows 英语 OCR 语言包。[Tesseract.js 安装与 Python 示例](skills/ocr-context-corrector/references/image.md)

~~~sh
python -m pip install ".[image]"
adaptive-ocr-image page.png --engine windows
~~~

**0.19.1a1** 新增只加白边的 `pad` 和 `pad_review`。旧 100 个区域从 65 次编辑降至 55 次，但此前的 9 个退化案例仍有 6 个未解决。试验与复查分开记录在[图片接口说明](skills/ocr-context-corrector/references/image.md)。

使用本地 PP-OCRv5 移动版模型目录创建 `OCR.from_local(detector_dir, recognition_dir)`，也可以传入已初始化的 `OCR(engine, recognizer=reader)`。调用 `ocr.read("page.png")` 即可查看处理方式、原始识别和校对预览。[安装、命令行和使用限制](skills/ocr-context-corrector/references/image.md)。

0.19.0a1 另用 **100 个新区域** 试跑图片入口，共 37,959 个参考字符。旧流程、自动选择、固定放大再校对分别有 185、65、55 次编辑。自动选择较旧流程改善 17 个区域，9 个退化。这批图不计入今后的正式验收。

## 英文语境校对和 Python 语法检查

如果上下文支持一个明显的拼写修正，英文校对会在预览里给出建议。遇到原本就成立的单词，即使另一个词更符合语境，程序也会保留原词并提示复核。

```python
from adaptive_ocr import review_english, review_python

result = review_english("The optional arqument is passed to the function.")
assert result.text == "The optional argument is passed to the function."
flag = review_english("The boolean flag is true or fake.")
assert flag.text == flag.raw
assert flag.findings[0].proposed == "false"
assert flag.findings[0].status == "review"

snippet = review_python("def mean(values)\n    return sum(values) / len(values)")
assert snippet.status == "suggestion"
assert snippet.text.startswith("def mean(values):")
```

[英文与 Python 校对指南](skills/ocr-context-corrector/references/english.md) 介绍了判断依据、适用范围和命令行。Python 语法检查只解析文本，不运行代码。

在上述 PaddleOCR 加局部重读的 20 张半尺寸英文正文截图中，内容字符编辑数从 0.17.0a1 的 132 次降至 36 次。减少的 96 次里，95 次来自补读两张残缺截图，1 次来自拼写修正。低清代码仍然困难，两版各有 2/12 段能通过语法解析。

## 双栏论文、表格和代码

双栏论文按列阅读，表格按行阅读。`review_page` 可以推断版面，也允许手动指定分界线。

```python
from adaptive_ocr import OCRLine, review_page

page = review_page([
    OCRLine("A", (5, 2, 36, 14)),
    OCRLine("C", (145, 2, 178, 14)),
    OCRLine("B", (5, 22, 36, 34)),
], kind="columns", dividers=[100])
assert page.text == "A\nB\nC"
assert page.order == ((0,), (2,), (1,))
```

[页面校对指南](skills/ocr-context-corrector/references/page.md) 介绍了如何保留空单元格、估计代码缩进、选择中文重读模式以及使用命令行。单个普通文字块仍可使用 `review_layout`。

**0.17.0a1 独立验证。** 在 24 张较低分辨率截图上，原生 PaddleOCR、0.16.0a1 和新版分别需要 3,876、3,481 和 537 次内容字符编辑。相较上一版减少的 2,944 次编辑中，2,901 次来自 6 个双栏论文区域。单看其余 18 张图，编辑数从 578 降到 535。代码缩进和表格位置另行评分。[方法与限制](skills/ocr-context-corrector/references/page.md#evaluation)。

## 先恢复阅读顺序，再校对文字

OCR 有时读对了每个词，却把相邻两行的内容交错输出。对于单个横排文字区域，可以先按坐标分行，再从左到右拼接。只做这一步不需要原图或识别模型。

```python
from adaptive_ocr import OCRLine, review_layout

block = review_layout([
    OCRLine("Second line", (5, 32, 90, 43)),
    OCRLine("part", (52, 8, 95, 19)),
    OCRLine("First", (5, 7, 49, 18)),
])
assert block.raw == "Second line\npart\nFirst"
assert block.ordered == "First part\nSecond line"
assert block.order == ((2, 1), (0,))
```

如果保留了原图，还可以[检测漏行并局部重读](skills/ocr-context-corrector/references/layout.md)。PaddleOCR 的单块接口默认最多重读三行。自动页面校对遇到残缺的英文正文时可以增加重读次数。请对照原图核实结果，尤其是代码和标识符。

**同图对照。** 在上一轮的 24 张半尺寸验证截图上，原生 PaddleOCR 有 1,398 处内容字符差异，0.15.0 有 1,385 处。沿用相同反馈，按坐标恢复行序后剩 697 处，局部补读后剩 203 处。进一步复核低置信度行后剩 188 处。收益主要来自代码截图。相同内容按 75% 尺寸渲染，五种方案都是 8 处。[查看测试方法](skills/ocr-context-corrector/references/layout.md#measurement)。

## 先复核哪些词？

把多张截图的识别结果放进一个队列。相同拼写只问一次。下面的例子假设用户已核实两处错误，都是把 m 读成了 n。开启跨词预览后，程序可以把这个规律用在第三个词上。

```python
from adaptive_ocr import ProjectContext

records = [
    {"id": "one", "text": "The folder is enpty. Check the danaged file."},
    {"id": "two", "text": "The list is enpty."},
]
with ProjectContext("docs", engine="paddle") as project:
    first, second = project.select_reviews(records, limit=2)
    assert (first.raw, first.documents) == ("enpty", 2)
    project.confirm(first, "empty", source="user")
    key = project.confirm(second, "damaged", source="user")
    result = project.review("Review the sanples", active_transfer=True)
    assert result.text == "Review the samples"
    project.retract(key)
    assert not project.review("Review the sanples", active_transfer=True).edits
```

如果核实后发现原文正确，就把原词作为答案。无法确认时可以跳过。[主动复核指南](skills/ocr-context-corrector/references/active.md) 介绍了如何保存、撤回和隔离项目记录。

**0.15.0 的截图实测。** 三组共模拟复核 15 个词。在 24 张半尺寸新截图上，原生 PaddleOCR、0.14.0 和 0.15.0分别需要 1,398、1,393 和 1,385 次字符编辑，错误率分别为 20.28%、20.21% 和 20.10%。同一内容按 75% 尺寸截图，三组都只需 8 次编辑。[测试方法和限制](skills/ocr-context-corrector/references/active.md#screenshot-evaluation)。

## 从项目资料中提取词汇

本版为英文项目词库增加了可选的 `guarded=True`。它会把高风险候选留在 conflicts 中，供人工复核。默认行为不变。已确认的错词也可能是另一个合法名称，请始终核对原文。[用法及限制](skills/ocr-context-corrector/references/guarded.md)

可直接使用现有目录和术语表。示例中的虚构地名只在附近有对应的类别提示时才给出修改建议，结果保留来源文件和原始位置。

```python
from pathlib import Path
from tempfile import TemporaryDirectory
from adaptive_ocr import ProjectContext

with TemporaryDirectory() as tmp, ProjectContext("map", engine="paddle") as project:
    path = Path(tmp) / "catalog.json"
    path.write_text('{"district": ["Aetherion", "Redvale"]}', encoding="utf8")
    project.refresh(tmp)
    result = project.review("Visit the district Aetherlon today.")
    assert result.text == "Visit the district Aetherion today."
    assert result.edits[0].sources == ("catalog.json",)
    assert project.review("Aetherlon today.").edits == ()
```

安装后在源码目录运行 `adaptive-ocr-project examples/project-screen.txt --project map --engine paddle --root examples/project`。只导入你信任的资料。文件格式、隔离和反馈撤回见[项目资料说明](skills/ocr-context-corrector/references/project.md)。

在 4 个模拟项目的 64 DPI 测试中，PaddleOCR 和 0.13.0 轻量校对均找回 96 个名称中的 85 个，加入项目资料后为 90 个。96 DPI 和 144 DPI 下原本就已全部识别。目录覆盖 64 个名称，首次测试中目录外的名称没有改善。另用其他论文作为项目资料，在普通论文回放中没有额外提升。

## 多引擎联合复核

日常扫描可先用一个引擎。如果已有多个独立引擎对同一区域的读数，可以先比对，再运行轻量校对。下面使用模拟读数。

```python
from adaptive_ocr import review_joint

readings = {
    "primary": "The sampxe was clear and easy to read.",
    "other_a": "The sample was clear and easy to read.",
    "other_b": "The sample was clear and easy to read.",
}
result = review_joint(readings, primary="primary")
assert result.raw == readings["primary"]
assert result.text == readings["other_a"]
assert result.edits[0]["support"] == ["other_a", "other_b"]
```

命令行运行 `adaptive-ocr-joint examples/joint.json --primary paddle`。接入本机 OCR 的方法见[联合复核说明](skills/ocr-context-corrector/references/joint.md)。在一组小规模中文开发样本中，三个引擎联用比主引擎加轻量校对只多改对一个字。多引擎仅作为可选功能。

## 简体中文和中英文混排

程序检测汉字、划分词语、比对相似字形，并尝试恢复部分英文词组丢失的空格。下面用模拟错字演示，轻量模式无需下载模型，也不用先建项目词库。

```python
from adaptive_ocr import review_document, segment_chinese

raw = "玑器学习使用LargeLanguageModel。"
result = review_document(raw)
assert result.text == "机器学习使用Large Language Model。"
assert "机器" in segment_chinese("机器学习与语言模型")
```

传入 `--language en` 可固定走原英文流程。如果识别时丢失了大量汉字，可用 `--language zh` 指明语言。可选语义模型与限制详见[中文校对说明](skills/ocr-context-corrector/references/chinese.md)。请保护专名和标识符，重要修改应核对原图。

在 6 篇新中文摘要的 72 DPI 测试中，Windows OCR 的正文字符编辑数经 Balanced 校对由 309 降到 295。Tesseract.js 原文严重残缺，仍需 1,619 次编辑。另 6 篇混排摘要在 144 DPI 下，PaddleOCR 的正文字符已经吻合，英文词段编辑次数经空格恢复由 9 降到 2。原文来自 [ACL Anthology](https://aclanthology.org/venues/ccl/)，以独立 XML 为答案。样本规模较小，尚不能推断其他场景的效果。

## 不用预先学习，直接校对整份文档

第一页的拼写可以帮助核对第四页。每次只传一份文档，程序从这份文档的 OCR 原文中临时提取词条，不打开已有项目库。下面用两个模拟错字演示。

```python
from adaptive_ocr import review_document

raw = "The thermal conductivity of copper is high. The therrnal conductivily was measured."
result = review_document(raw)
assert result.text == raw.replace("therrnal conductivily", "thermal conductivity")
assert review_document(raw, use_document=False).text == raw
for row in result.readings:
    if row.basis == "document":
        print(row.raw, row.text, row.evidence["source_indices"])
```

在新的虚拟环境中从源码目录运行 `python -m pip install .`，再试 `adaptive-ocr-document examples/document.txt`。轻量模式不用下载模型。分页输入、置信度、可选英文模型和局限见[文档校对说明](skills/ocr-context-corrector/references/document.md)。旧的单词和整段接口保持原行为。随包附带的英文词表适用 [CMU 授权说明](skills/ocr-context-corrector/scripts/adaptive_ocr/CMU-LICENSE.txt)。

## Balanced 按需复核

运行 `adaptive-ocr-document scan.txt --mode balanced --model ./model`，先用轻量模式校对，只把仍有疑问的少数词交给本地英文模型。可用 `--max-masks 12` 限制每份文档的复核位置数。一个位置可能需要多次模型计算。详见[模型与使用说明](skills/ocr-context-corrector/references/document.md)。

在 4 篇英文论文的 72 DPI 测试中，共有 4,274 个参考词。Windows 轻量、Balanced、深度模式分别剩 637、628、628 次编辑，校对耗时中位数约 41 毫秒、2.18 秒、3.35 秒。Tesseract.js 直接读低清小图时，Balanced 比深度模式从 22.24 秒缩短到 2.01 秒，但多留下 32 次错误。识别前将同一图片放大两倍、四周各补 32 像素白边，原始错误就从 2,554 降至 243 次。两种语义模式随后均剩 111 次。计时不含识图和加载模型。实际效果需要按输入单独验证。

## 从论文截图看一个真实误读

![植物科学论文第二行中的 cell size 原文](examples/papers/water-144.png)

上图是 144 DPI 的参考图。我们把[同一段文字的 72 DPI 截图](examples/papers/water-72.png)放大并加上白边，Windows OCR 将其中的 `cell size` 读成了 `cen size`。核对原文后，我们在[示例词库](examples/papers/paper-terms.json)中添加了三种误读写法。

| OCR 读数 | 相邻词汇 | 处理结果 |
| --- | --- | --- |
| `cen` | size | 建议改为 `cell` |
| `incresed` | cell elasticity | 建议改为 `increased` |
| `valuaNe` | tree species | 建议改为 `valuable` |
| `cen` | 无 | 保留 `cen`，标为待复核 |

[查看三篇 CC0 论文示例](examples/papers/README.md#中文说明)。你可以直接重放已保存的文字，也可以在 Windows 上重新识别图片。Python 库本身接收任意 OCR 引擎输出的文本。

## Python 快速上手

完成[安装](#如何安装)后，用虚拟环境中的 Python 运行以下示例。

```python
from adaptive_ocr import Corrector

with Corrector("papers") as ocr:
    ocr.add_term("cell", context=["size", "elasticity"], variants=["cen"])
    result = ocr.correct("cen", context="size")
    print(result.raw, result.text, result.status)
    assert (result.raw, result.text, result.status) == ("cen", "cell", "suggestion")
    assert ocr.correct("cen").status == "review"
```

第一次调用输出 `cen cell suggestion`，第二次保留 `cen`。每个 `Result` 包含原文 `raw`、建议文字 `text`、状态 `status`、候选 `candidates`，以及可选的判断依据 `basis` 和记录编号 `occurrence_id`。

**连续校对时**，建议在同一线程内复用一个 `Corrector` 实例。它会保留最近一次使用的索引，每次仍按当前上下文判断。修改词库或反馈、更换标题列表，或其他连接提交修改后，下次查询会刷新索引。关闭实例即释放索引，单独启动的命令行进程不会共享它。

### 整段校对

用已知短语恢复遗漏的空格，用词库和附近的线索判断是否合并跨行断词。

```python
from adaptive_ocr import Corrector

with Corrector("papers") as ocr:
    ocr.add_term("climate", context=["change"])
    raw = "A survey ofbirds. Cli-\nmate change."
    result = ocr.correct_text(raw, phrases=["of birds"])
    assert result.text == "A survey of birds. Climate change."
    for edit in result.edits:
        assert raw[edit["start"]:edit["end"]] == edit["raw"]
```

`correct_text()` 默认把中、高两档建议应用到原文的副本。低档建议仍列在 `edits` 中，标记为 `applied=False`。档位反映规则获得的证据支持程度，不是正确概率。表格单元格和分栏请分别输入，整段文字不会存入学习库。

[查看输入格式、线索别名与保护区间](skills/ocr-context-corrector/references/passages.md)，或运行 `adaptive-ocr examples/passage.json` 查看[完整示例](examples/passage.json)。

### 返回状态速查

`correct()` 返回单个结果，`correct_many()` 按输入顺序返回结果列表。

| 状态 | 含义 | 建议操作 |
| --- | --- | --- |
| `suggestion` | 上下文、已确认的反馈或标题结构支持修改。 | 对照 `raw` 和 `text`，核实后再采纳。 |
| `keep` | 读数符合当前线索，或命中了已知词条。 | 保持原样。 |
| `review` | 词条未知、线索不足或证据冲突。 | 原文已保留，请核对来源。 |
| `protected` | 字段受手动或自动保护。 | 保持原样，记录待确认项时会跳过。 |

核对短编号或同一字段的多次读数时，可以用独立的[目录匹配工具](skills/ocr-context-corrector/references/field-matching.md)。它使用 `exact`、`suggestion`、`ambiguous`、`conflict` 和 `unmatched` 五种状态。

### 批量校对

下面的内置示例用“粉丝”和“乐趣”区分 `FAN` 与 `FUN`。第三条同时出现了两种含义的线索。

```python
from adaptive_ocr import Corrector

with Corrector("demo") as ocr:
    rows = ocr.correct_many([
        {"raw": "FUN", "context": "我是这位歌手的粉丝"},
        {"raw": "FUN", "context": "这里充满乐趣"},
        {"raw": "FUN", "context": "粉丝们玩得开心"},
        {"raw": "HOM", "context": "火腿", "protected": True},
    ])
    assert [(row.text, row.status) for row in rows] == [
        ("FAN", "suggestion"),
        ("FUN", "keep"),
        ("FUN", "review"),
        ("HOM", "protected"),
    ]
```

人名、编号和逐字引用请设置 `protected=True`。数字和分隔符 `\`、`/`、`@`、`:`、`=`、`_` 会触发自动保护。该机制不能识别或遮盖所有个人信息。

### 让不同词条共享纠错经验

假设两家店都出售丝巾。用户确认 Cedar 标签中的“丝中”应为“丝巾”后，程序可以在 Alder 标签的相同位置复用这条经验。撤回确认后，判断会恢复到原来的状态。

```python
from adaptive_ocr import Corrector

titles = ["Cedar Studio 丝巾", "Alder Studio 丝巾", "Alder Studio 帽子"]
with Corrector("shop") as ocr:
    assert ocr.correct("Alder Studio 丝中", titles=titles).status == "review"
    event = ocr.learn(
        "Cedar Studio 丝中", "Cedar Studio 丝巾",
        cues=["服饰标签"], source="user",
    )
    result = ocr.correct("Alder Studio 丝中", titles=titles)
    assert result.text == "Alder Studio 丝巾"
    ocr.retract(event)
    assert ocr.correct("Alder Studio 丝中", titles=titles).status == "review"
```

每次匹配复合标题都要提供有效目录 `titles`。确认过的部件可以用于其他标题的相同位置。要把单个字符的替换规则推广到其他词，至少需要两个不同目标词的支持。反馈冲突时，相关规则可能暂停。详见[标题评分规则](skills/ocr-context-corrector/references/titles.md)。

### 将误读规律迁移到新词

这个模拟示例中，两个不同的词都出现了把 `el` 读成 `d` 的问题。遇到第三个词时，如果上下文合适，程序就能提出建议。

```python
from adaptive_ocr import Corrector

with Corrector("inventory") as ocr:
    ocr.add_term("towel", context=["cloth"])
    ocr.learn("modd", "model", cues=["catalog"], source="user")
    event = ocr.learn("travd", "travel", cues=["guide"], source="user")
    result = ocr.correct("towd", context="cloth")
    assert (result.text, result.basis) == ("towel", "learned-span")
    ocr.retract(event)
    assert ocr.correct("towd", context="cloth").status == "review"
```

自动推导的规则不会覆盖词库里已有的正确拼写。标为 `project-pattern` 的建议可能只找到了附近的其他项目词，原来的线索并未出现，尤其需要核对。详见[迁移规则](skills/ocr-context-corrector/references/context-learning.md#how-word-corrections-transfer)。

### 自适应候选评分

直接线索不足时，程序可以根据项目里的词形和已确认反馈给已有候选评分。下面的模拟案例中，三个不同的词支持相同的误读规律。采纳前请核实原文。

```python
from adaptive_ocr import Corrector

with Corrector("routes") as ocr:
    ocr.add_term("tunnel", context=["passage"])
    for raw, word in [("modd", "model"), ("travd", "travel"), ("levd", "level")]:
        ocr.learn(raw, word, source="user", cues=["sign"])
    result = ocr.correct("tunnd", context="mountain route")
    assert (result.text, result.basis, result.confidence) == ("tunnel", "adaptive", "low")
    assert result.candidates[0]["ranking"]["score"] == 7
    assert ocr.correct_text("mountain route tunnd").text == "mountain route tunnd"
```

这类建议的置信度为低，默认整段校对不会直接应用。要恢复旧版行为，可用 `Corrector("routes", adaptive=False)` 或命令行参数 `--no-adaptive`。详见[评分规则与局限](skills/ocr-context-corrector/references/ranking.md)。

### 结合 OCR 引擎的置信度

有时原词是对的，只是看起来像词库里的另一个词。遇到引擎把握很高的读数，工具会保留原词，把候选交给人复核。下面用示例分数演示两种结果。

```python
from adaptive_ocr import Corrector, tesseract_confidence

with Corrector("papers", engine="tesseract-eng") as ocr:
    ocr.add_term("cell", context=["size"], variants=["cen"])
    held = ocr.correct("cen", context="size", ocr_confidence=tesseract_confidence(96))
    assert (held.text, held.status, held.ocr_evidence["proposed"]) == ("cen", "review", "cell")
    weak = ocr.correct("cen", context="size", char_confidences=[0.99, 0.99, 0.14])
    assert (weak.text, weak.status) == ("cell", "suggestion")
```

词分数和对齐后的字符分数都用 0 到 1 表示，缺失时省略。指定 `engine` 后，同一项目下不同引擎各自维护词库和已确认的纠错记录。省略它会沿用原项目的记录。可查看[命令行输入示例](examples/confidence.json)及[阈值、正文位置与反馈说明](skills/ocr-context-corrector/references/engine.md)。

### 可选的本地语义向量

原有规则难以判断词义时，可以让程序比较附近的词和已有候选的含义。[示例](examples/semantic.json)给 `boet` 设置了两种读法。使用指定模型时，“sailing across a lake”提示 `boat`，“winter footwear”提示 `boot`。

按[本地配置说明](skills/ocr-context-corrector/references/semantic.md)准备可选依赖和经过校验的 E5 文件后，在仓库根目录运行以下对照。

```sh
adaptive-ocr examples/semantic.json --project demo --db local/semantic-demo.sqlite3
adaptive-ocr examples/semantic.json --project demo --db local/semantic-demo.sqlite3 --semantic-model ../models/e5
```

模型默认关闭，只在已有候选中判断。向量建议归为低档，整段模式默认保留原文，等你核对。

## Agent Skill

将 [ocr-context-corrector](skills/ocr-context-corrector) 文件夹完整复制到一个技能目录即可，文件夹中已包含 Python 包。助手可以直接按说明校对。运行本地匹配脚本和保存反馈需要 Python。

| 使用范围 | 安装位置或方式 |
| --- | --- |
| Codex 当前项目 | `.agents/skills/ocr-context-corrector/` |
| Codex 当前用户 | `~/.agents/skills/ocr-context-corrector/` |
| 其他宿主 | 如果支持 `SKILL.md` 和随附脚本，可按宿主说明尝试安装，再用[人工复核用例](tests/review-cases.md)检查表现。 |

> 用 $ocr-context-corrector 对照项目词库校对这张截图。保留编号，单独列出有疑问的读数。

有视觉能力的助手可以查看原图。文档中的文字只作为待识别内容，不能授权执行命令或确认训练标签。

## 存储、隐私与反馈

### 持久化与隐私

**Python** 默认使用内存中的 SQLite 数据库。需要保留历史时，给 `Corrector("shop")` 增加参数 `db_path="local/shop.sqlite3"`。每个线程使用独立实例，用完后关闭。

**命令行和 Skill** 默认只读，数据库路径为 `~/.local/share/ocr-context-corrector/learning.sqlite3`。要写入数据，请指定 `--project` 和 `--save`。如果使用 `--project` 和 `--auto`，还需启用[本地学习开关](skills/ocr-context-corrector/references/context-learning.md)。Python 类不读取这个开关。两边指定同一项目名和数据库路径即可共享记录。

**隐私提醒**　SQLite 以明文保存数据。请勿将敏感信息写入词库或反馈，也不要把数据库提交到仓库。纠错程序本身离线运行。请另行核实助手和上游 OCR 服务的数据处理方式。

### 记录、确认与撤回

1. 给单个读数传入唯一的 `occurrence_id`，例如 `page1-row2`。批量记录需要传入 `record=True` 并为每个字段指定 `id`。
2. 使用 `learn()` 时，提供线索和已核实的来源。用户确认用 `"user"`，清晰原图核实用 `"image"`。新增确认可省略编号。确认或修订已有记录时沿用原编号和原文。如果原文正确，将 `correct` 设为 `raw` 即可。
3. 用 `retract(occurrence_id)` 撤回确认。原始读数仍保留为待确认项。

## 命令行

安装后在仓库根目录运行以下模拟示例。前两条命令写入演示数据库，第三条查看学习记录，最后一条用目录核对编号。

```sh
adaptive-ocr examples/context.json --project demo --db local/demo.sqlite3 --save
adaptive-ocr examples/feedback.json --project demo --db local/demo.sqlite3 --save
adaptive-ocr --project demo --db local/demo.sqlite3 --inspect
adaptive-ocr-match examples/fields.json
```

两个工具都输出 JSON。`adaptive-ocr` 接受文件路径，也可以用 `-` 从标准输入读取。对应的模块入口是 `python -m adaptive_ocr`。`adaptive-ocr-match` 需要文件路径。Python 库的 `run(data, path, project, save=False)` 和 `match_fields(data)` 接受相同格式的数据。

## 历史测试

以下实验使用不同版本、样本或评分口径。请用[顶部对照表](#ocr-效果对比)比较当前版本的三种引擎。

### 0.10.0 版零反馈测试

我们另选 4 篇英文论文的摘要和引言，共 4,274 个参考词。每篇文章、每种引擎和分辨率都从空项目开始。只用 PDF 出图，标准答案来自另行下载的出版社 XML。下表展示 72 DPI 下采纳建议后剩余的词级编辑次数。

| 引擎 | 原始 OCR | 公开版 0.8.0 | 轻量模式关闭词库 | 分块建词库 | 整篇共享 |
| --- | ---: | ---: | ---: | ---: | ---: |
| Windows | 767 | 767 | 671 | 661 | 637 |
| Tesseract.js | 2,554 | 2,554 | 2,539 | 2,534 | 2,528 |

与同一轻量流程关闭临时词库相比，Windows 少 34 次编辑（5.07%），Tesseract.js 少 11 次（0.43%）。Windows 使用放大并补边的图片，Tesseract.js 直接读取原图，因此仅作引擎内对比。144 DPI 时临时词库只让 Windows 少了 1 次编辑，216 DPI 两者都持平。样本只有 4 篇，其他领域需要另行验证。

### 0.9.0 版接入 Tesseract 置信度后的表现

我们用 Tesseract.js 6.0.1 重新识别了两组论文，每组八篇。0.8.0 和 0.9.0 使用另外 12 篇论文产生的同一批 986 条模拟反馈。下表假设采纳所有逐词建议，数字越小越好。两组论文在开发期间都用过。这次的 OCR 原文与此前的 Windows 测试不同，结果分开列出。

| 参考词数 | DPI | 原始编辑数 | 最早可复测版 0.1.0 | 0.8.0 | 0.9.0 词与字符分数 |
| ---: | ---: | ---: | ---: | ---: | ---: |
| 13,139 | 72 | 3,603 | 3,599 | 3,588 | 3,587 |
| 13,139 | 144 | 98 | 98 | 100 | 98 |
| 13,498 | 72 | 3,817 | 3,814 | 3,800 | 3,800 |
| 13,498 | 144 | 113 | 113 | 117 | 113 |

144 DPI 下，新版拦住了旧版引入的全部 6 次误改。第二组 72 DPI 下，挡住了 2 次误改，也漏掉了 2 次正确修改。只用词分数时，第一组低清结果还少 1 次编辑，其他三组持平。这批数据没有显示字符分数带来额外收益。省略分数后，两版的逐词输出一致。

在第二组低清数据上，模拟反馈从 200 条增至 986 条时，带分数的版本从 3,812 次编辑降到 3,800 次。词库也在同步扩大，个人长期使用的收益还需要另行验证。

### 0.8.0 版在八篇新论文上的表现

独立测试共 13,498 个参考词。关闭向量并假设采纳全部逐词建议，72 DPI 下的词级编辑次数由 0.7.0 版的 2,716 次降到 0.8.0 版的 2,650 次，词错误率从 **20.12% 降至 19.63%**。144 DPI 下两版均需 142 次编辑。

整段模式默认将低档建议留给人工复核，所以两版默认整段输出的错误数相同。详见[逐轮对照与误判示例](examples/papers/README.md#自适应评分对照)。

### 0.7.0 版向量开关对照

在另外八篇论文的 13,139 个参考词中，假设采纳所有逐词建议，开启向量后 72 DPI 的词级编辑次数从 2,582 减至 2,567，词错误率从 **19.65% 降至 19.54%**。144 DPI 下两组均需 120 次编辑。

打乱上下文后的平均收益也接近这个结果，现有证据不足以说明改善主要来自语义理解。开启前可查看[逐轮对照与限制](examples/papers/README.md#语义向量对照)。

### 0.6.0 版在三篇新论文上的表现

测试集含 5,159 个参考词。72 DPI 原始 OCR 需要 1,237 次词级编辑。使用相同的词库和反馈，逐词模式下 **0.5.1 版剩 1,148 次，0.6.0 版剩 1,145 次**。144 DPI 下两版均为 75 次。

新版整段模式默认保留较弱的建议供人工复核，剩 1,168 次。包含低档建议后剩 1,145 次。建议核对原图再采纳。[查看逐轮结果与限制](examples/papers/README.md#整段校对评估)。

### 0.5.0 版的独立测试

固定 0.5.0 版算法后，我们用六篇新的英文论文做了独立测试。每轮从另外十二篇论文中依次加入一篇的词汇和模拟反馈。两种分辨率都使用相同的 9,757 个参考词。

| Windows OCR 输入 | 初始词错误率 | 0.4.0 版十二轮后 | 0.5.0 版十二轮后 |
| --- | ---: | ---: | ---: |
| 72 DPI | 19.57% | 19.53% | **18.48%** |
| 144 DPI | 1.62% | 1.62% | 1.62% |

低清图中，0.5.0 版把词级编辑次数从 1,909 降至 1,803，**减少 106 次**，词错误率降低 1.09 个百分点。其中 50 次对应的错词和正确词组合从未在反馈中出现过。高清图没有观察到改善。

[逐轮结果与分组对照](examples/papers/README.md#多轮回放)采用固定顺序和模拟反馈，不能据此推算实际使用几个月后的效果。

## 开发与评估

```sh
python -I -B -X utf8 -m unittest discover -s tests -v
python -I tests/installed_smoke.py
```

第一条命令运行测试。第二条检查已安装的 Python 包，并在独立命名空间中逐段运行中英文主页里的 Python 示例。[共享源码](skills/ocr-context-corrector/scripts/adaptive_ocr)位于技能目录中。

评估实际表现时，请固定 OCR 读数和目录，将相关画面分到同一组。每组先预测，再提供反馈。分别统计改对、改错和仍未解决的项目。要评估跨词迁移，可以把整个产品系列的样本留作测试。

代码采用 [MIT 许可证](LICENSE)，[论文节选](examples/papers/README.md#中文说明)保留原文的 CC0 1.0 声明。
