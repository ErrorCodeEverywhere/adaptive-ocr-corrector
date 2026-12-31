# 复用已有 OCR / Reuse an existing reader

[Windows 设置](#windows-设置) · [Python](#python) · [English guide](#english-guide) · [批处理](batch.md)

## Windows 设置

1. 打开 `Install.cmd`，在“设置 → 使用现有 OCR”核对引擎、解释器、软件包和模型目录。若同一引擎有多个可用来源，可在该行选择具体环境或模型。
2. 点击该行的“固定使用”。程序使用内置样图验证，成功后保存选择。读图和批处理沿用这项设置。若要允许不同引擎参与同一任务，可在“智能自动”下明确勾选需要的引擎。
3. 安装位置变化后点击“重新检测”。首次使用或更换来源时请核对路径，只验证可信的 Python、模型与本机服务。缺少依赖或模型时，程序不会为了补齐下表三个引擎而下载其他模型。若机器上仍保留原安装，请优先选已有目录。

| 已有工具 | 检测与复用条件 | 不能直接使用时 |
|---|---|---|
| RapidOCR | 复用已有 `rapidocr` 或 `rapidocr_onnxruntime`、NumPy、OpenCV、ONNX Runtime 和完整的本地检测、方向、识别模型 | 检查同一环境中的依赖、模型文件及内嵌字典。可用 `RAPIDOCR_MODEL_DIR` 指向现有模型目录 |
| EasyOCR | 复用已有 EasyOCR、PyTorch、torchvision、NumPy、OpenCV 和本地权重。桌面适配器使用 CPU | 检查检测权重和语言权重是否齐全。自定义网络或其他语言可通过 Python 传入已初始化的 Reader |
| Umi-OCR v2 | 查找已有安装或运行目录，读取可识别的端口配置。使用正在运行的本机 HTTP 服务，不代为启动应用 | 在 Umi-OCR 开启 HTTP 服务，选择本地模型。使用“其他 Python 环境与 Umi-OCR 端口”填写实际端口并验证 |

### 环境与模型

检测读取有限的本地路径和元数据，不遍历整盘。优先检查 `ADAPTIVE_OCR_PYTHON`、`--reuse-from`、当前 venv、Conda、PATH、Python 注册表、用户常见环境目录及应用旁的 `.venv`、`venv` 和附近的 `engines`。Windows 环境通常需要 `Lib/site-packages` 以及根目录或 `Scripts` 下的 `python.exe`。独立 `packages` 目录需要可识别的 Windows x64 NumPy wheel 标签和匹配的 CPython 解释器。既有 PaddleOCR 3 环境也会检查这些 Python 前缀，模型仍须符合 [PP-OCRv5 复用条件](image.md#keep-an-existing-reader--沿用已有引擎)。

便携目录未自动出现时，可从原环境运行以下命令。把示例路径换成已有环境目录。

~~~bat
Install.cmd --reuse-from "D:\OCR tools\my-env"
~~~

- RapidOCR 优先检查显式指定的目录、包内 `models` 和环境下的 `models`。可识别完整的 PP-OCRv6 small/medium、部分 v5/v4 mobile/server 和老版 v4 infer 文件组合。适配器显式传入本地 ONNX 路径，实际兼容性以样图验证为准。
- EasyOCR 检查 `EASYOCR_MODEL_DIR`、`EASYOCR_MODULE_PATH` 或 `MODULE_PATH` 下的模型目录，以及默认 `~/.EasyOCR/model`。需要 `craft_mlt_25k.pth` 和 `english_g2.pth`、`zh_sim_g2.pth`、`zh_tra_g1.pth` 之一。使用 [EasyOCR Reader 的离线选项](https://www.jaided.ai/easyocr/documentation/) 禁止自动下载。
- Umi-OCR 支持 `UMI_OCR_HOME`、`UMI_OCR_PORT`、PATH、常见安装目录以及已运行的 `Umi-OCR.exe` 所在目录。优先读取 Umi-OCR 2.1.5 的 `UmiOCR-data/.pre_settings` 中的 `server_port`，再检查 [UmiOCR-data/.settings](https://github.com/hiroi-sora/Umi-OCR/blob/main/docs/README_CLI.md) 中常见的 HTTP 端口字段。未识别端口时使用默认 1224。只在用户选择后调用 [本机参数与识别接口](https://github.com/hiroi-sora/Umi-OCR/blob/main/docs/http/api_ocr.md)，先检查参数响应，再将 PNG 发到该端口。建议将 Umi-OCR 设为仅本机访问。

### 使用边界

发现文件只代表存在候选。扫描时不导入第三方 OCR，不启动发现的程序，不向端口发送图片。桌面应用的 RapidOCR 和 EasyOCR 适配器在选定的独立 Python 进程中工作，跳过用户环境与启动脚本，禁止常见 Python 网络连接。首次验证记录解释器、包入口与模型哈希，重新打开读取进程时核对。源目录需要保留。更换模型、升级环境或迁移后，请重新检测并验证。

这些检查不能证明第三方代码、权重或服务可信。独立进程并非系统安全沙箱，已有服务的插件和联网行为由其自身设置决定。桌面包首次验证可能解压随包附带的基础图像组件。不会复制原 OCR 模型，也不会替用户安装缺失的 RapidOCR、EasyOCR 或 Umi-OCR。

## Python

Pass initialized objects from your own environment to retain custom model paths, device settings and languages. Choose the relevant example. No entry point below installs a package or owns the supplied reader.

~~~python
from adaptive_ocr import OCR, Pipeline

def read_with_rapid(reader, image):
    with OCR.rapidocr(reader) as engine:
        return Pipeline(engine).run(image)

def read_with_easy(reader, image):
    with OCR.easyocr(reader) as engine:
        return Pipeline(engine).run(image)

def read_with_umi(image, port=1224):
    with OCR.umi(port) as engine:
        return Pipeline(engine).run(image)
~~~

For raw text extraction, `Pipeline(reader).run(image)` accepts RapidOCR objects with `txts` and older pairs of lines and timing data. The wrappers above also retain per-line positions and confidence. Call `Pipeline().correct_result(data)` for an existing Umi-OCR JSON response with boxed lines. No service is needed for a file import.

~~~console
adaptive-ocr-pipeline run page.png --engine umi --port 1224
adaptive-ocr-pipeline batch images results.zip --engine umi --port 1224
~~~

## English guide

In **Settings → Use existing OCR**, check the source paths and select **Use only**. The wizard checks a sample before saving a verified reader. Multiple detected Python sources can be selected from the reader row. Fixed mode and batch mode reuse the saved choice. Select a reader in Automatic mode only if you want it to participate in routing.

The wizard inspects local Python environments, registered interpreters and nearby installations. For an unlisted environment, activate it before launching the app or pass its folder to `Install.cmd --reuse-from`. RapidOCR requires a complete local ONNX set. EasyOCR requires local CRAFT and supported recognition weights. The desktop bridge uses CPU and disables model downloads. For other configurations, pass an initialized Python reader.

Start Umi-OCR yourself with the local HTTP service enabled. The wizard can read common port settings. Check or override the port under **Other Python environments and Umi-OCR ports**. Only IPv4 loopback is supported. Review the service and its plugins before sending images. A failed check does not install a replacement model. Keep the original environment and model files in place.
