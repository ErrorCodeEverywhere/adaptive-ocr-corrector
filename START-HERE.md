# Adaptive OCR Corrector v1.1.0 · Windows x64

[本版许可 / License · MITNC-1.0](LICENSE) · [许可变更 / License change](RELEASE.md)

[导入已有 OCR 文件与本地服务接入 / Import OCR exports and use a local service](./skills/ocr-context-corrector/references/adapters.md)

**[Windows x64 setup / Windows 便携安装说明](WINDOWS-START.md)** · [Release files](RELEASE.md#choose-a-file)

## Install from source

Use Python 3.9+ with SQLite. From the repository root, run `python -m pip install .` in a clean virtual environment and then `adaptive-ocr --self-test`. See the [quickstart](README.md#quickstart), [中文入口](README.zh-CN.md) and [learning examples](installer/LEARNING.md).

**The following Windows instructions apply only to a separately built portable package.** The source ZIP has no bundled Python runtime. Do not use Install.cmd as a source installer. Screenshots illustrate earlier interfaces.

以下 Windows 步骤仅适用于另外构建的便携包。源码压缩包不含便携运行环境，请按上方 Python 说明安装。

## Windows 64 位快速开始

[b22 results](benchmarks/beta22.md) · [Source distribution](RELEASE.md)

[PP-OCRv5 的 50% 小字与初读保护](benchmarks/beta19.md) · [b11 复核](benchmarks/beta11.md) · [b10 旧任务恢复与低内存验证](benchmarks/beta10.md)

[Windows、Python 和 Skill 共享页面复核](skills/ocr-context-corrector/references/shared-review.md)。Python 与 Skill 显式开启，旧调用不变。固定使用 Windows 英语 OCR 时，符合条件的图片批次最多并行处理三张。低资源模式或开启自动保存时按顺序处理。复核会对照不同倍率的读数。请核对关键值。[并行条件与复核说明](skills/ocr-context-corrector/references/batch.md)

**完整版 1.1.0**。运行便携安装程序，安装到新目录后双击 Install.cmd。请先添加图像组件再读图。检测到系统英语 OCR 且无需下载时，点“立即识别图片”，选图后会自动验证引擎并显示结果。也可以选择已有引擎，或点“帮我选择引擎”查看下载量。

单张与批量均支持单帧 PNG、JPEG、BMP、WebP 和 TIFF。浏览器不能预览 TIFF 时，请打开原文件核对。点“修改文字”可以更改数字或编号，换图前请复制。这些修改不会写入项目词库。展开“逐词校对与项目学习”可确认词条。待复核数量只统计触发提醒的结果，重要数字仍要核对。

[早期测试版的升级和回退记录](BETA.md) · [Earlier beta upgrade notes](BETA.md#english-notes)

首次启动可直接校对文字。图像预处理需先添加图像组件。若要识别图片，先看“使用现有 OCR”。需要建议时点“帮我选择引擎”，查看下载量后再决定安装。学习记录可在“项目学习”中备份。退出前如需保留批次，暂停后点“保存任务副本”，重启后打开 `.ocrjob`。项目备份和任务副本均为明文。

已有 RapidOCR、EasyOCR 或 Umi-OCR 时，先在“使用现有 OCR”中核对路径，再点“固定使用”。Umi-OCR 需要你已启用的本机 HTTP 服务。未找到环境时，可在原 Python 环境中启动本程序。[复用指南](skills/ocr-context-corrector/references/existing.md)

一次处理多份文件时，进入**批处理**。选择图片或已有文字，再导入文件夹。标准答案可以后补。需要防止意外关闭时，导入后点击**开启自动保存**。恢复副本包含未加密的原文件和答案，需手动删除。完成后导出 ZIP，关闭窗口前请确认下载成功。[批处理指南](skills/ocr-context-corrector/references/batch.md)

启动时，程序会检查可用的处理器和内存。如果最多能用 4 个逻辑处理器、总内存不超过 8 GiB，或者当前可用内存低于 2 GiB，窗口上方会显示“低资源模式”。也可从安装目录运行 `Install.cmd --low-resource`。这个选项只影响本次启动，不会更换已选引擎或降低图片分辨率。系统较忙时，可先暂停其他批次。

Windows OCR 会根据表头和文字框的位置判断列对齐方式。预览按行重排时，漏读的位置会保留为空。请对照原件核实空位。原始读数保留。请逐列检查数值和单位，尤其注意右对齐、空白单元格或换行的表格。

固定 Windows OCR 后，符合条件的小字区域会用同一引擎额外读取最多 4 次。出现多次读图提示时，展开“模型原始读数”并核对原图。[十字体测试与耗时](benchmarks/windows-multifont.md) 只想保存处理后的图片时，在“图像预处理”选择 Windows 模式。[13 px 实测及限制](benchmarks/windows-13px.md)

校对或读图后，展开**阶段评估**。填入标准答案可以检查哪些阶段减少或增加了错误。固定使用 Windows OCR、原生 Tesseract、Tesseract.js 或 PP-OCRv5 时，选图前可勾选原图对照。只有点击“确认对照并学习”才会记录效果。可在“项目学习”中暂停或撤回。升级前另行备份 local-data/processing.sqlite3。[操作与实测](skills/ocr-context-corrector/references/processing.md)

只需图像优化时，直接打开**图像预处理**并保存 PNG。只需文字校对时，直接粘贴已有结果。这两项都不要求安装 OCR。[Pipeline 示例](skills/ocr-context-corrector/references/pipeline.md#中文使用说明)

以下仅适用于另行构建的 Windows 便携包。[源码安装方法](README.zh-CN.md#快速开始)。下方旧版截图仅供参考。

1. 运行便携安装程序，选择可写的文件夹。此版本适用于 Windows x64。
2. 双击 **Install.cmd**。保留打开的控制台，向导会在默认浏览器中打开本机页面。若没有自动弹出，请打开控制台显示的本机地址。请勿转发这个临时地址。
3. **文字校对**可以直接离线使用。打开示例，选“校对文字”，检查 `arqument` 是否变为 `argument`。无需另装 Python。
4. 先在**设置 → 使用现有 OCR** 中核对检测结果，点击**固定使用**或**沿用上次设置**完成验证。找不到时点击“重新检测”。如果需要安装其他引擎，可选择固定引擎或智能自动。固定引擎只用指定的一种。智能自动会先推荐组合，你可以取消勾选或自定义，再确认预计下载量。已验证的组件会被复用。
5. 打开**图片识别**，选择、拖入或粘贴图片 即默认开始识别。可用[样图](examples/first-page.png)试读。设置中可关闭自动读取。单张图片限 20 MB、1,600 万像素。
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

运行时数据和缓存保存在安装目录的 `local-data` 中，不改系统 PATH。图片只经本机回环地址传递，临时图片用完即清理。手动配置的学习数据库可能包含明文记录。请勿把使用过的整个目录打包分享，只分发原始安装程序并保留许可说明。

已有三个视觉模型的配套 GGUF 文件时，可在首次配置前放入根目录的 `models` 文件夹。文件名和校验值见 [模型清单](skills/ocr-context-corrector/references/vision-models.json)。也可以在终端使用 `Install.cmd --models "D:\MyModels"` 指向原有目录。PP-OCRv5 的两份模型分别放在该目录下的 `PP-OCRv5_mobile_det` 和 `en_PP-OCRv5_mobile_rec` 文件夹。已存在但校验不符的用户模型不会被覆盖。

如果遇到 Windows 拦截，保留保护设置并核实来源。若引擎文件损坏，退出后将 `local-data` 重命名留存，再打开向导重新安装。更新时安装到新文件夹，先备份自有数据。卸载时先退出，确认没有保存在本文件夹内的自有数据，再移除安装目录。

## Quick start for Windows x64

Run the portable setup, add image tools and open Install.cmd in the new folder. If Windows English OCR is available offline, choose **Choose and read an image**. Single and batch input support single-frame PNG, JPEG, BMP, WebP and TIFF. Open the original TIFF to verify it. Use **Edit text** to fix an ID or number, then copy before changing images. These edits are temporary and do not train the project. Check important values even if the review queue is empty.

Review text immediately. Add the image tools before preparing an image. For OCR, select an existing reader or choose **Help me choose** to preview download size. Back up a project under **Learning**. To resume a batch after restarting, pause it, choose **Save progress** and reopen the `.ocrjob` file. Both kinds of backup are unencrypted.

For RapidOCR, EasyOCR and Umi-OCR, check the source under **Use existing OCR** before selecting **Use only**. Umi-OCR requires its local HTTP service. [Reader guide](skills/ocr-context-corrector/references/existing.md#english-guide)

Low resource mode activates at startup with at most four available logical CPUs, at most 8 GiB of installed RAM or less than 2 GiB available. Run `Install.cmd --low-resource` to request it for one session. This keeps your reader and image resolution. For Windows OCR tables, check the row preview against the raw reading and verify each value and unit.

Select **Batch** to process images or existing OCR exports from a folder. Choose **Enable autosave** for crash recovery. The local copy includes unencrypted inputs and answers. Delete it when no longer needed. Download the results before closing the window. [Batch guide](skills/ocr-context-corrector/references/batch.md#english-guide)

Fixed Windows OCR can reread a small-text region up to four times. Check the original image and raw reading before using the preview. [Results and timing](benchmarks/windows-multifont.md#english-notes) Use Windows mode in **Prepare image** to export the processed image. [13 px results and limits](benchmarks/windows-13px.md#english-notes)

Open **Stage evaluation** after a review. Supply reference text to see which stages fixed or introduced errors. In supported fixed modes, opt in before choosing an image to compare methods. Only **Confirm comparison & learn** records results. Pause or undo under **Learning**. Back up local-data/processing.sqlite3 before upgrading. [Guide](skills/ocr-context-corrector/references/processing.md#english-guide)

Open **Prepare image** to save a processed image or **Review text** to paste existing OCR output. Neither step needs a reader. [Pipeline examples](skills/ocr-context-corrector/references/pipeline.md)

[Choose components by workflow](README.md#quickstart). Screenshots below show the earlier interface.

1. Use the installer to create a new folder in a writable location. Double-click **Install.cmd**. Keep the console open. The setup page opens in your default browser on this computer. Use the address in the console if needed. Keep that temporary address private.
2. Choose **Review text** to try English correction offline. The portable Python runtime is included.
3. Open **Settings → Use existing OCR** first. Check the detected location and choose **Use only** next to a reader or **Use previous settings**. Keep the original files in place. Fixed reader uses one engine without fallback. Automatic suggests a set and selects among verified readers for each region. Adjust the selection before saving. Windows OCR needs the English OCR language feature. Vision models require Vulkan support.
4. In **Read image**, select, drop or paste an image up to 20 MiB and 16 million pixels. Reading starts automatically unless disabled in Settings. Check important values against the original.
5. Use **Exit** to close the local service. Open **Install.cmd** again to use your verified readers.

Try [examples/first-page.png](examples/first-page.png) in the installed folder. The first line should read `Adaptive OCR example`.

![Engine selection](installer/guide/setup-en.png)

![Example result](installer/guide/read-en.png)

Use **Review text → Learning example** to confirm a spelling. Manage terms and undo labels under **Learning**. Back up the unencrypted local-data/learning.sqlite3 database before upgrading.

The package includes the library, wheel, Skill, source, examples and installer. Large models download on demand. After a failed download, retry to reuse verified files. Setup stores private dependencies in `local-data` beside the app. Images stay on the computer. Share only the original installer under the included terms. Keep your working folder private. For existing model pairs, use the `models` directory or start with `Install.cmd --models "D:\MyModels"`. See [sources and licenses](installer/README.md) and [feedback backup](skills/ocr-context-corrector/references/release.md).

If Windows blocks a file, keep protection enabled and verify its source. For a clean retry, exit and move the old local-data folder aside. Install updates in a new folder. To remove the application, exit, preserve your own files and remove the installed folder.

[中文 README](README.zh-CN.md) · [English README](README.md) · [License](LICENSE)
