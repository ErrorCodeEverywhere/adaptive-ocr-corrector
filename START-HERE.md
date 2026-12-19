# Adaptive OCR Corrector v1.1.0b2 · Windows x64

[导入已有 OCR 文件与本地服务接入 / Import OCR exports and use a local service](./skills/ocr-context-corrector/references/adapters.md)

[Earlier RC4 / 旧版 RC4](https://github.com/ErrorCodeEverywhere/adaptive-ocr-corrector/releases/download/v1.0.0rc4/01-adaptive-ocr-1.0.0rc4-full-win-x64.zip) · [项目学习图文教程](installer/LEARNING.md#用自己的词校对) · [Learning guide](installer/LEARNING.md) · [English](#quick-start-for-windows-x64)

## Windows 64 位快速开始

[首次试用、升级和回退说明](BETA.md) · [English upgrade notes](BETA.md#english-notes)

首次启动可直接校对文字或预处理图片。若要识别图片，先看“使用现有 OCR”。需要建议时点“帮我选择引擎”，查看下载量后再决定安装。学习记录可在“项目学习”中备份。退出前如需保留批次，暂停后点“保存任务副本”，重启后打开 `.ocrjob`。项目备份和任务副本均为明文。

已有 RapidOCR、EasyOCR 或 Umi-OCR 时，先在“使用现有 OCR”中核对路径，再点“固定使用”。Umi-OCR 需要你已启用的本机 HTTP 服务。未找到环境时，可在原 Python 环境中启动本程序。[复用指南](skills/ocr-context-corrector/references/existing.md)

一次处理多份文件时，进入**批处理**。选择图片或已有文字，再导入文件夹。标准答案可以后补。完成后导出 ZIP，关闭窗口前请确认下载成功。[批处理指南](skills/ocr-context-corrector/references/batch.md)

固定 Windows OCR 后，符合条件的小字区域会用同一引擎额外读取最多 4 次。出现多次读图提示时，展开“模型原始读数”并核对原图。[十字体测试与耗时](benchmarks/windows-multifont.md) 只想保存处理后的图片时，在“图像预处理”选择 Windows 模式。[13 px 实测及限制](benchmarks/windows-13px.md)

校对或读图后，展开**阶段评估**。填入标准答案可以检查哪些阶段减少或增加了错误。固定使用 Windows OCR、原生 Tesseract、Tesseract.js 或 PP-OCRv5 时，选图前可勾选原图对照。只有点击“确认对照并学习”才会记录效果。可在“项目学习”中暂停或撤回。升级前另行备份 local-data/processing.sqlite3。[操作与实测](skills/ocr-context-corrector/references/processing.md)

只需图像优化时，直接打开**图像预处理**并保存 PNG。只需文字校对时，直接粘贴已有结果。这两项都不要求安装 OCR。[Pipeline 示例](skills/ocr-context-corrector/references/pipeline.md#中文使用说明)

当前预览版只需一个 ZIP。[按用途选择组件](README.zh-CN.md#如何安装)。下方旧版截图仅供参考。

1. **完整解压** ZIP 到自己可以写入的文件夹，例如 D 盘或 E 盘。不要在压缩包里直接运行。此版本适用于 Windows x64。
2. 双击 **Install.cmd**。保留打开的控制台，向导会在默认浏览器中打开本机页面。若没有自动弹出，请打开控制台显示的本机地址。请勿转发这个临时地址。
3. **文字校对**可以直接离线使用。打开示例，选“校对文字”，检查 `arqument` 是否变为 `argument`。无需另装 Python。
4. 先在**设置 → 使用现有 OCR** 中核对检测结果，点击**固定使用**或**沿用上次设置**完成验证。找不到时点击“重新检测”。如果需要安装其他引擎，可选择固定引擎或智能自动。固定引擎只用指定的一种。智能自动会先推荐组合，你可以取消勾选或自定义，再确认预计下载量。已验证的组件会被复用。
5. 打开**图片识别**，选择、拖入或粘贴 PNG 即默认开始识别。可用[样图](examples/first-page.png)试读。设置中可关闭自动读取。单张图片限 20 MB、1,600 万像素。
6. 点击“退出”关闭本机服务。再次双击 **Install.cmd** 可继续使用，已安装的引擎会保留。

![引擎管理](installer/guide/setup-zh-CN.png)

![随包示例的识别结果](installer/guide/read-zh-CN.png)

### 教会程序一个新词

在“文字校对”中点击“学习示例”，选中 MISQ，填入 MISO，关键词保留 soybean。确认后换一句含有 soybean MISQ 的文字再校对。点击“项目学习”管理词库、查看记录和撤回。学习数据以明文保存在 local-data/learning.sqlite3，升级前请备份。

### 这个包里有什么

- 独立的 Windows x64 Python 运行环境、双语安装向导、文字校对与读图界面。
- Python 库、单独可安装的 wheel、完整项目源码、Agent Skill、示例与自检工具。
- 六个引擎的按需配置和下载校验清单。模型文件在选择之后下载。完整版没有额外的功能解锁步骤。

### 模型、空间与隐私

复用已检测的兼容引擎无需下载。安装缺少的新组件才需要联网。共用依赖只准备一次。安装时会校验下载内容，视觉模型运行程序还会通过 Windows 验证其发布者。下载失败时可重试，程序会复用校验通过的缓存。Windows OCR 需要系统英语 OCR 组件，该组件由 Windows 管理。视觉模型需要支持 Vulkan 的设备及相应驱动，实际可用性以安装后读图测试为准。

程序、依赖和缓存保存在解压目录的 `local-data` 中，不改系统 PATH。图片只经本机回环地址传递，临时图片用完即清理。手动配置的学习数据库可能包含明文记录。请勿把使用过的整个目录打包分享，分享原始 ZIP 即可。

已有三个视觉模型的配套 GGUF 文件时，可在首次配置前放入根目录的 `models` 文件夹。文件名和校验值见 [模型清单](skills/ocr-context-corrector/references/vision-models.json)。也可以在终端使用 `Install.cmd --models "D:\MyModels"` 指向原有目录。PP-OCRv5 的两份模型分别放在该目录下的 `PP-OCRv5_mobile_det` 和 `en_PP-OCRv5_mobile_rec` 文件夹。已存在但校验不符的用户模型不会被覆盖。

如果遇到 Windows 拦截，保留保护设置并核实来源。若引擎文件损坏，退出后将 `local-data` 重命名留存，再打开向导重新安装。更新时解压到新文件夹，先备份自有数据。卸载时先退出，确认没有保存在本文件夹内的自有数据，再移除解压目录。

## Quick start for Windows x64

Review text or prepare an image immediately. For OCR, select an existing reader or choose **Help me choose** to preview download size. Back up a project under **Learning**. To resume a batch after restarting, pause it, choose **Save progress** and reopen the `.ocrjob` file. Both kinds of backup are unencrypted.

For RapidOCR, EasyOCR and Umi-OCR, check the source under **Use existing OCR** before selecting **Use only**. Umi-OCR requires its local HTTP service. [Reader guide](skills/ocr-context-corrector/references/existing.md#english-guide)

Select **Batch** to process images or existing OCR exports from a folder. Add reference text when available and download the ZIP before closing the window. [Batch guide](skills/ocr-context-corrector/references/batch.md#english-guide)

Fixed Windows OCR can reread a small-text region up to four times. Check the original image and raw reading before using the preview. [Results and timing](benchmarks/windows-multifont.md#english-notes) Use Windows mode in **Prepare PNG** to export the processed image. [13 px results and limits](benchmarks/windows-13px.md#english-notes)

Open **Stage evaluation** after a review. Supply reference text to see which stages fixed or introduced errors. In supported fixed modes, opt in before choosing a PNG to compare methods. Only **Confirm comparison & learn** records results. Pause or undo under **Learning**. Back up local-data/processing.sqlite3 before upgrading. [Guide](skills/ocr-context-corrector/references/processing.md#english-guide)

Open **Prepare PNG** to save a processed image or **Review text** to paste existing OCR output. Neither step needs a reader. [Pipeline examples](skills/ocr-context-corrector/references/pipeline.md)

Use one ZIP. [Choose components by workflow](README.md#how-to-install). Screenshots below show the earlier interface.

1. Extract the **entire Full Package ZIP** into a writable folder. Double-click **Install.cmd**. Keep the console open. The setup page opens in your default browser on this computer. Use the address in the console if needed. Keep that temporary address private.
2. Choose **Review text** to try English correction offline. The portable Python runtime is included.
3. Open **Settings → Use existing OCR** first. Check the detected location and choose **Use only** next to a reader or **Use previous settings**. Keep the original files in place. Fixed reader uses one engine without fallback. Automatic suggests a set and selects among verified readers for each region. Adjust the selection before saving. Windows OCR needs the English OCR language feature. Vision models require Vulkan support.
4. In **Read PNG**, select, drop or paste a PNG up to 20 MB and 16 million pixels. Reading starts automatically unless disabled in Settings. Check important values against the original.
5. Use **Exit** to close the local service. Open **Install.cmd** again to use your verified readers.

Try [examples/first-page.png](examples/first-page.png) in the extracted folder. The first line should read `Adaptive OCR example`.

![Engine selection](installer/guide/setup-en.png)

![Example result](installer/guide/read-en.png)

Use **Review text → Learning example** to confirm a spelling. Manage terms and undo labels under **Learning**. Back up the unencrypted local-data/learning.sqlite3 database before upgrading.

The package includes the library, wheel, Skill, source, examples and installer. Large models download on demand. After a failed download, retry to reuse verified files. Setup stores private dependencies in `local-data` beside the app. Images stay on the computer. Share the original ZIP, not your working folder. For existing model pairs, use the `models` directory or start with `Install.cmd --models "D:\MyModels"`. See [sources and licenses](installer/README.md) and [feedback backup](skills/ocr-context-corrector/references/release.md).

If Windows blocks a file, keep protection enabled and verify its source. For a clean retry, exit and move the old local-data folder aside. Extract updates into a new folder. To remove the application, exit, preserve your own files and remove the extracted folder.

[中文 README](README.zh-CN.md) · [English README](README.md) · [License](LICENSE)
