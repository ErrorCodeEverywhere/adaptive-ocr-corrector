# Adaptive OCR Corrector for Windows x64

**Full edition · 1.1.0** · [中文说明](#中文说明) · [Other downloads](RELEASE.md#choose-a-file) · [Terms](WINDOWS-NOTICES.txt)

Choose `Adaptive-OCR-1.1.0-Setup-x64.exe` from the 1.1.0 release assets. The source ZIP is for Python and development. If you already have an installed copy, start with step 3.

## Install and try it

1. **Check the download.** This is an unsigned portable installer. Windows may show an unknown publisher warning. Keep protection enabled. From the download directory, run the command below in PowerShell. Compare its output with the EXE line in `SHA256SUMS.txt` from the same release. If the hashes differ, stop. A matching hash does not prove who published the file.
2. **Run setup.** Review the terms, choose a short, writable parent folder and select the components you want. Setup creates a new `Adaptive-OCR-1.1.0` folder. It will not overwrite an existing copy. Allow 500 MB of free space plus storage for any extra engines. The app uses Windows x64, the system .NET Framework and your default browser. It includes Python 3.13.17 and leaves your system Python and PATH unchanged.
3. **Start the app.** Open the installed folder, double-click `Install.cmd` and keep its console open. The interface runs in your browser on this computer. Keep the temporary address private. Choose **Review text** and run the example. You should see “arqument” change to “argument”. Use **Exit** in the app to stop the local service.

```powershell
Get-FileHash -Algorithm SHA256 .\Adaptive-OCR-1.1.0-Setup-x64.exe
```

## Choose the components you need

- **Text review** works offline immediately. No OCR engine is required.
- **Prepare image** requires three optional image components. Download 65.44 MB from PyPI during setup or import the three original wheel files in [IMAGE-FILES.txt](IMAGE-FILES.txt). To add them later, exit the app, run `Add-Image-Tools.cmd`, then reopen `Install.cmd`. Try [the sample page](examples/first-page.png).
- **Read an image** also needs a compatible OCR engine. Verify a reader in Settings. Engines and models are separate and have their own terms. [Windows OCR](https://learn.microsoft.com/en-us/uwp/api/windows.media.ocr) requires English OCR support for this workflow. Microsoft officially supports desktop use with package identity. This portable EXE has no MSIX identity. If verification fails, use [another compatible reader](installer/README.md#existing-readers). Always check important numbers and identifiers against the original.

## Data and removal

Settings, models, learning and recovery data can include unencrypted content under `local-data`. Imported image wheels are kept under `installer/offline`. Readers you select may have their own data practices. Keep your used installation private. Export work you want to keep, quit and close the app before removing the folder. Setup does not register a system uninstaller. Install any replacement into a separate folder. See the [backup guide](skills/ocr-context-corrector/references/release.md), [project license](LICENSE) and [third-party notices](THIRD-PARTY.md). The installed runtime includes its own license in `runtime/LICENSE.txt`.

## 中文说明

在 1.1.0 发布附件中选择 `Adaptive-OCR-1.1.0-Setup-x64.exe`。源码 ZIP 供 Python 用户和开发者使用。便携版自带 Python，不修改系统 PATH。请预留至少 500 MB 可用空间，额外的识别引擎和模型另计。

1. **核对下载。** 安装程序未签名，Windows 可能提示发布者未知。请保留系统保护设置。在下载目录用 PowerShell 运行上方命令，核对同一版本 `SHA256SUMS.txt` 里的 EXE 校验值。若不一致，请停止安装。校验值一致不能证明发布者身份。
2. **安装和启动。** 阅读条款，选择路径较短、可写的目录。程序会新建文件夹，不覆盖已有版本。安装后双击其中的 `Install.cmd`，保持控制台开启。界面在默认浏览器中运行，请勿分享临时地址。
3. **离线校对。** 选择“文字校对”并载入示例，检查 “arqument” 是否改为 “argument”。这一步无需识别引擎。
4. **处理图片。** 安装时可从 PyPI 下载共 65.44 MB 的三个图像组件，也可按 [文件清单](IMAGE-FILES.txt) 从本地导入。若只安装了文字功能，请先退出，运行 `Add-Image-Tools.cmd` 补装，再重新启动。可用[样图](examples/first-page.png)试做图像预处理。
5. **识别文字。** 还需在设置中选择并验证引擎。安装包不含外部识别引擎或模型。Windows OCR 在此流程中需要系统英语识别功能。便携版没有微软对桌面应用正式支持所要求的 MSIX 包标识，验证失败时请换用其他兼容引擎。重要数字和编号请对照原图核实。

使用后在应用中点击“退出”。学习记录、导出文件和恢复副本可能含明文，切勿分享用过的安装目录。更换版本或卸载前请先导出需要保留的数据，退出后再移除安装目录。
