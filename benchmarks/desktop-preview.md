# 1.1.0b9 本地体验版

b8 针对已标记复核的英文小字，按图中可见行数和相同词组对照现有三倍读数。只在条件满足时把较完整的行放入预览。程序不读取文件名中的缩放比例、标准答案或样本名单。原始读数继续保留，出现 zoom-line-preview 时请对照原图。数字、编号、单位或否定词存在差异时，不应依赖自动预览。


b7 新增[可选的共享页面复核](../skills/ocr-context-corrector/references/shared-review.md)。下文沿用 b6 的桌面处理范围，旧版耗时不能作为 b7 实测成绩。

这是基于 b5 的本地 Windows 体验版，未公开发布。固定 Windows 英语 OCR 且关闭自动保存时，符合条件的批次最多可并行处理三张。此前的低资源测试针对 b4，不是本版验收数据。使用新目录试用，保留原目录和学习备份。

固定 Windows OCR 时，程序会在合适的英文单区块上额外放大三倍核对一次。已做多视图小字恢复的部分、表格、多栏和超出尺寸预算的页面可跳过这一步。当多处读数一致时，程序还可以放大四倍核对紧凑标签。额外读数只用于提示和保守的预览调整，不能确认数字真实无误。标准答案只用于单独评分。手动修改后先复制，项目学习仍需明确确认。

## English notes

The b8 shared Windows review can restore an English line from an existing 3× observation. The preview retains the original review requirement and adds zoom-line-preview. Check the raw reading and the image before accepting it. The rule uses estimated ink height and line structure, never a filename or reference answer.

This Windows preview builds on b5. Eligible Windows batches use up to three workers when autosave is off. Earlier low-resource figures refer to b4. Use a fresh folder and keep your previous installation and project backup. Fixed Windows OCR can inspect a short text block at 3× scale. Matching readings for a compact label can also trigger a 4× check. A disagreement may trigger review or a spelling preview. Verify IDs and measurements against the source, even when readings agree. Copy one-off edits before switching images. Project learning still requires explicit confirmation.
