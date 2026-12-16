# Windows x64 installer / Windows x64 安装向导

Use the **Full Package** for double-click setup. It runs the embedded Python interpreter from the extracted folder, uses the same library as the Skill and opens a local browser interface bound to 127.0.0.1 on a temporary port. The interface uses a per-session secret. Do not share the console URL. Setup is meant for a personal, trusted computer.

## Sources

- The redistributable runtime is the [Python Software Foundation's Windows x64 embeddable package](https://www.python.org/downloads/release/python-31317/). See `runtime/LICENSE.txt` in the Full Package. The upstream Python runtime has its own license. The project license applies to the project's original code.
- The optional Python libraries come from PyPI as locked Windows wheels. The installer extracts their libraries into private directories. It does not run source builds or update global packages. See [download URLs, revisions and digests](downloads.json) for exact sources and the installed distribution metadata for licenses.
- Windows OCR uses the Microsoft Windows Media OCR feature and installed English language data. Tesseract.js uses the [Node.js distribution](https://nodejs.org/dist/v24.24.0/), registry.npmjs.org packages, and the English trained data in @tesseract.js-data/eng. No npm lifecycle scripts are run.
- PP-OCRv5 uses PaddlePaddle 3.2.2 on CPU and pinned PaddlePaddle mobile detection and English recognition models. See [PaddleOCR](https://github.com/PaddlePaddle/PaddleOCR).
- GLM-OCR, Qwen3-VL-2B and PaddleOCR-VL-1.8 use the [model revisions and hashes](../skills/ocr-context-corrector/references/vision-models.json) and the [ggml-org Windows single-file distribution](https://github.com/ggml-org/llama-install.sh). The CPU feature probe and runtime require a valid Hugging Face Authenticode signature. The tested Vulkan build is b13219. Other CPU variants require the same publisher check.
- Software and model terms are set by the respective publishers. Review the relevant terms before selecting an engine or redistributing downloaded files. This project does not bundle those optional models.

## Maintenance

Use a fresh copy of the Full Package for upgrades. Valid cached downloads can be reused. Setup stages new dependencies privately, verifies the selected assets and publishes an engine's ready status only after real recognition succeeds. A cancelled operation leaves previously verified downloads available. Existing model paths supplied with `--models` are read only. The offline text demo uses the same library as the Skill. Only explicit confirmations, keep decisions and term management update the project database. Exporting a dictionary excludes feedback. See [project learning](LEARNING.md).

Maintainers can build from an audited source tree with `python installer/build_full.py --source PATH_TO_SOURCE_ZIP --python-zip PATH_TO_OFFICIAL_EMBED_ZIP --wheel PATH_TO_BUILT_WHEEL --output NEW_FULL_ZIP`. The builder verifies the pinned runtime digest and matches the wheel against the bundled library. The build does not include local-data, model files, browser sessions or cached user files.

## 中文说明

双击安装需要完整版。项目词库和确认记录的操作见[项目学习](LEARNING.md#用自己的词校对)。程序在解压目录内运行，使用临时端口和会话密钥，只接受当前本机页面的请求。安装器在选择引擎后从上方列出的渠道下载所需文件。校验通过并实际读图成功后才会登记为可用。可复用已校验的缓存，不会改写指定目录中的旧模型。更换版本时建议使用新目录。

Python 的许可随运行环境一起提供。可选组件和模型各自遵循其发布方的条款，使用或再分发前请核对相应许可。安装向导不会关闭安全软件或改动系统执行策略。
