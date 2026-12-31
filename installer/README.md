# Windows x64 installer / Windows x64 安装向导

> These instructions describe a separately built Windows app. The screenshots show earlier RC2 and RC4 interfaces where marked. See the [source installation](../README.md#quickstart).

[处理方式学习与实测 / Learning processing choices](../skills/ocr-context-corrector/references/processing.md)

[阶段评估与实测 / Stage evaluation and results](../skills/ocr-context-corrector/references/evaluation.md)

[导入已有 OCR 文件与本地服务接入 / Import OCR exports and use a local service](../skills/ocr-context-corrector/references/adapters.md)

## Batch processing / 批处理

[使用指南 / Batch guide](../skills/ocr-context-corrector/references/batch.md)

The batch worker reuses reader instances until the run finishes or pauses. Files are sent individually to the local service. The desktop queue stays in the browser tab unless you explicitly save an unencrypted .ocrjob file. It includes the selected inputs, saved results and matched answers.

## Standalone processing

**Prepare PNG** uses only offline image components and exports a new image. **Review text** works without those components. Both leave reader settings alone. [Python and CLI usage](../skills/ocr-context-corrector/references/pipeline.md)

## Existing readers

[RapidOCR, EasyOCR, Umi-OCR and Python environments / 使用已有 OCR 环境](../skills/ocr-context-corrector/references/existing.md)

The wizard checks local installation records and files. It does not scan the entire disk, import arbitrary projects, start discovered programs during discovery, or probe network endpoints. Review the displayed paths before using a reader. The Windows language check uses the system OCR API. Verification runs a sample only after you confirm the selection.

- Native [Tesseract](https://tesseract-ocr.github.io/tessdoc/Command-Line-Usage.html) uses the local executable and its default language. The wizard checks an absolute `TESSERACT_CMD`, absolute PATH entries, Windows registry install directories and standard Tesseract-OCR locations. It does not edit PATH or language files. Executable changes require revalidation. Only compatible command-line installations with TSV output are supported.
- For [PaddleOCR](https://www.paddleocr.ai/main/en/version3.x/pipeline_usage/OCR.html), detection checks active venv/Conda and common Python PATH layouts for Python, PaddleOCR 3.x, PaddlePaddle, OpenCV and NumPy. It checks the configured model folder, Paddle cache locations including `~/.paddlex/official_models`, and the environment's models folder. Both `PP-OCRv5_mobile_det` and `en_PP-OCRv5_mobile_rec` must match the pinned files. The original Python interpreter runs in isolated mode with bytecode writes disabled. This adapter uses CPU inference without oneDNN and does not import custom training settings or arbitrary scripts.
- The wizard looks for compatible `Adaptive-OCR-*` installations beside the app, in nearby engines folders and in common user and program directories. Set `ADAPTIVE_OCR_HOME` or run `Install.cmd --reuse-from "D:\Apps\Adaptive-OCR-old"` to include another location. The previous installation must use compatible dependency records. Reusing files is separate from importing private learning data. Keep the original folder. Missing sources are not replaced during reads.

The Windows setup can import or download three hash-checked image wheels. The first check extracts them under the current app's local-data folder. No OCR engine or model is bundled in those wheels. Asset verification can take time, especially for large models and Paddle dependencies.

The portable app supports two policies. **Fixed reader** restricts installation and recognition to one saved engine. **Automatic** uses the selected, verified set. The presets are editable shortcuts. Setup suggests a light or CPU-based set using processor count, RAM and disk space. It can suggest local vision when it also detects sufficient NVIDIA memory. Detection is best effort and does not test Vulkan. Verify the download estimate before saving. Only missing selected components are installed. Text review and learning work without an engine.

The wizard stores the policy, allowed readers and immediate reading switch in `local-data/settings.json`. A missing or invalid file returns to Settings without activating readers. Switching mode keeps existing files and feedback. The standalone Python and Skill APIs have their own explicit configuration.

Double-click setup requires a separate **Full Package** build. It runs the embedded Python interpreter from the extracted folder, uses the same library as the Skill and opens a local browser interface bound to 127.0.0.1 on a temporary port. The interface uses a per-session secret. Do not share the console URL. Setup is meant for a personal, trusted computer.

## Sources

- The redistributable runtime is the [Python Software Foundation's Windows x64 embeddable package](https://www.python.org/downloads/release/python-31317/). See `runtime/LICENSE.txt` in the Full Package. The upstream Python runtime has its own license. The project license applies to the project's original code.
- The optional Python libraries come from PyPI as locked Windows wheels. The installer extracts their libraries into private directories. It does not run source builds or update global packages. See [download URLs, revisions and digests](downloads.json) for exact sources and the installed distribution metadata for licenses.
- Windows OCR uses the Microsoft Windows Media OCR feature and installed English language data. Tesseract.js uses the [Node.js distribution](https://nodejs.org/dist/v24.24.0/), registry.npmjs.org packages, and the English trained data in @tesseract.js-data/eng. No npm lifecycle scripts are run.
- PP-OCRv5 uses PaddlePaddle 3.2.2 on CPU and pinned PaddlePaddle mobile detection and English recognition models. See [PaddleOCR](https://github.com/PaddlePaddle/PaddleOCR).
- GLM-OCR, Qwen3-VL-2B and PaddleOCR-VL-1.8 use the [model revisions and hashes](../skills/ocr-context-corrector/references/vision-models.json) and the [ggml-org Windows single-file distribution](https://github.com/ggml-org/llama-install.sh). The CPU feature probe and runtime require a valid Hugging Face Authenticode signature. The tested Vulkan build is b13219. Other CPU variants require the same publisher check.
- Software and model terms are set by the respective publishers. Review the relevant terms before selecting an engine or redistributing downloaded files. This project does not bundle those optional models.

## Maintenance

Use a fresh copy of the Full Package for upgrades. Valid cached downloads can be reused. Setup stages new dependencies privately, verifies the selected assets and publishes an engine's ready status only after real recognition succeeds. A cancelled operation leaves previously verified downloads available. Existing model paths supplied with `--models` are read only. The offline text demo uses the same library as the Skill. Only explicit confirmations, keep decisions and term management update the project database. Exporting a dictionary excludes feedback. See [project learning](LEARNING.md).

Use the [Windows build guide](BUILD.md) for the public setup EXE. For private offline testing only, maintainers can create a separate ZIP with `python installer/build_full.py --source PATH_TO_SOURCE_ZIP --python-zip PATH_TO_OFFICIAL_EMBED_ZIP --wheel PATH_TO_BUILT_WHEEL --image-cache LOCKED_DOWNLOAD_FOLDER --output NEW_FULL_ZIP`. The cache supplies the three locked image dependencies. Keep this populated test ZIP private. It requires separate redistribution and corresponding-source review. Run `python installer/fingerprints.py LOCKED_DOWNLOAD_FOLDER` to reproduce the trusted runtime hashes in `reuse.json` after a dependency change. Never derive trusted hashes from a discovered user's installation.

## 中文说明

**图像预处理**可直接导出 PNG，不启动引擎。首次使用只会解压随包的图像库。**文字校对**不依赖图像库或 OCR。两个入口都保留当前引擎设置。

启动时只检查本地已知位置，不扫描整块硬盘，不探测网络服务，不执行刚发现的外部 OCR。请先核对显示的来源，再点“固定使用”或“沿用上次设置”验证样图。图像功能需要另行下载或本地导入 NumPy、Pillow 和 OpenCV，安装程序会检查文件大小和校验值。首次验证时解压到当前应用的私有目录，不改系统 PATH，不向原有环境安装依赖。

- 原生 Tesseract 检查 `TESSERACT_CMD`、PATH 里的绝对路径、注册表和常用安装目录，使用原程序的默认语言和 TSV 输出。程序更新后需重新验证。它和 Tesseract.js 是两个独立选项。
- PaddleOCR 检查当前虚拟环境、Conda 和 PATH 里的常见 Python 目录，需要已有 PaddleOCR 3.x、PaddlePaddle、NumPy 和 OpenCV。模型从已指定目录、Paddle 缓存、`~/.paddlex/official_models` 或环境的 models 目录查找。目前仅接受校验一致的 `PP-OCRv5_mobile_det` 和 `en_PP-OCRv5_mobile_rec`。用原环境中的 Python 隔离运行，使用 CPU、关闭 oneDNN，不导入自定义脚本和训练参数。
- 旧版程序会从相邻的 `Adaptive-OCR-*`、附近的 engines 目录和常见用户与程序目录中查找。旧版须使用兼容的依赖清单。非标准位置可选用 `ADAPTIVE_OCR_HOME` 或 `Install.cmd --reuse-from "D:\Apps\Adaptive-OCR-old"`。复用不会迁移私人学习数据库。请保留原安装目录，若移动过请重新检测。

同一安装包内有两种读图方式。固定引擎只允许安装和调用保存的单个引擎。智能自动仅从已勾选并通过验证的引擎中选择。首次建议参考处理器线程数、内存和剩余空间，能检测到 NVIDIA 显存时也会参考显存。推荐不能保证 Vulkan 可用，请以实际验证为准。保存后仅安装缺少的组件。无需图像引擎也能校对文字、管理词库。

向导将模式、允许使用的引擎和自动读取开关保存在 `local-data/settings.json`。配置缺失或损坏时需要重新选择。切换模式保留已安装的文件和反馈。单独调用 Python 库或 Skill 时使用各自的参数。

双击安装需要完整版。项目词库和确认记录的操作见[项目学习](LEARNING.md#用自己的词校对)。程序在解压目录内运行，使用临时端口和会话密钥，只接受当前本机页面的请求。安装器在选择引擎后从上方列出的渠道下载所需文件。校验通过并实际读图成功后才会登记为可用。可复用已校验的缓存，不会改写指定目录中的旧模型。更换版本时建议使用新目录。

Python 的许可随运行环境一起提供。可选组件和模型各自遵循其发布方的条款，使用或再分发前请核对相应许可。安装向导不会关闭安全软件或改动系统执行策略。
