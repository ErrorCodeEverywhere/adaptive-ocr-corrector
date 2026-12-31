# Project learning / 项目学习

> These instructions describe a separately built Windows app. The screenshots show earlier RC2 and RC4 interfaces where marked. See the [source installation](../README.md#quickstart).

## 项目备份与恢复 / Project backup and restore

在“项目学习”中按改词或保留记录筛选，点击“备份当前项目”下载 JSON。备份含手动词条、仍有效的确认记录、处理方式对照和暂停状态。它不含图片、整段文字、待核记录、其他项目或引擎安装文件。文件含词语、线索和图片指纹，请按敏感资料保管。

点击“打开备份”，先核对项目名和记录数，再输入未使用的项目名并点“恢复为新项目”。不会覆盖已有项目。只接受可信的本程序备份，最大 16 MiB。要保留所有项目和待核记录，请先退出程序，再备份两个数据库。

Under **Learning**, filter confirmed corrections or kept words. **Back up project** downloads the active project’s terms, active confirmations, processing comparisons and pause settings as unencrypted JSON. Keep this file private. It includes words, cues and image fingerprints, but excludes original images, full passages and pending records. Open a trusted backup up to 16 MiB, verify its counts and restore into an unused name. For all projects and pending records, close the app and keep both databases.

[处理方式学习与实测 / Learning processing choices](../skills/ocr-context-corrector/references/processing.md)

[中文说明](#用自己的词校对) · [Evaluation / 测试结果](../benchmarks/learning-rc3.md)

## Teach a spelling

1. Open **Install.cmd** from the Windows Full Package. Choose **Review text**, then **New project**. Give it a short name, such as **Kitchen**.
2. Click **Learning example**. Select `MISQ` and type `MISO`. Leave `soybean` in the cue field. Choose **Confirm & learn**.
3. Replace the text with `Check the soybean MISQ recipe.` and choose **Review text**. The proposed result should contain `MISO`. The original stays visible.
4. Try `Check the MISQ label.` or switch projects. The soybean example alone should no longer apply.
5. Open **Learning → Learning history**, select **Undo learning**, and confirm. Check the first sentence again. Other terms or examples can still support a suggestion.

![Review and teach a word](guide/review-en.png)

After reading a PNG, use the same controls below the image result. Click a word in the reader preview, even if it has no suggestion. The project preview is separate from the original model reading. Check the image before saving a label. **Apply once** and **Dismiss** change only the current preview. **Remember original** saves a choice to keep the spelling for matching cues. Choosing an already confirmed suggestion does not add another copy.

A cue matches up to two words on either side of a word, within the same row. Wide gaps, protected tokens and line breaks stop matching. Enter cues separated by commas. Any matching cue can activate the example. Choose specific nearby words and avoid generic ones. A previously learned change to a valid word can appear for manual review while the original remains in the preview. Conflicting answers also require review. Protected numbers, paths and identifiers are excluded. This interface learns individual words. It does not retrain the OCR model.

## Manage a dictionary

Under **Learning**, add an intended word and its context cues, such as `LUMEN` with cue `lamp` and variant `LUMEM`. Aliases and exclusion cues are optional. Edit or delete a manual term independently of learned labels. Search the dictionary or history by spelling or cue. Each dictionary supports up to 500 terms within 180 KB of stored JSON. Use **Export terms** to save only manual entries. Import into a selected project merges compatible entries. A conflict cancels the import. Check the destination project first.

![Dictionary and feedback history](guide/library-en.png)

The UI keeps spelling feedback in a local, unencrypted SQLite database at `local-data/learning.sqlite3`. Confirmations store the occurrence ID, source, observed spelling, chosen spelling and cues. Undo removes the confirmed label and leaves the original word pending. Text and images are processed locally. The learning database stores only the selected words, cues and manual terms, along with feedback metadata. It excludes the full passage and image. Exported dictionaries can still be sensitive. Processing comparisons use a separate file, `local-data/processing.sqlite3`. To back up the spelling database, close the app and use [the database tools](../skills/ocr-context-corrector/references/release.md). Keep your original working folder separate from the ZIP you distribute.

## 用自己的词校对

1. 解压 Windows 完整版，双击 **Install.cmd**。打开**文字校对**，新建项目，例如“厨房”。
2. 点击**学习示例**，选中 `MISQ`，把正确拼写填成 `MISO`，匹配关键词保留 `soybean`，点击**确认并记住**。
3. 换成 `Check the soybean MISQ recipe.` 再校对，预览应出现 `MISO`，原文仍可查看。
4. 改成 `Check the MISQ label.` 或切换到其他项目。这条记录本身不会触发纠错。
5. 打开**项目学习 → 学习记录 → 撤回学习**，确认后重新检查第 3 步的句子。如果还有其他规则或词条支持该建议，它可能继续出现。

![点词后修改拼写并检查关键词](guide/review-zh-CN.png)

图片读完后，也可在结果下方点选单词。即使没有高亮，也可以手动纠错。项目校对预览与模型原始读数分开显示。请对照原图再确认。

| 操作 | 效果 |
|---|---|
| 确认并记住 | 保存原词、目标词和所选关键词。相同记录不会重复计数。 |
| 保留并记住 | 保存保留原拼写的选择，避免相同线索下再次误改。 |
| 仅本次修改 | 只改当前预览，重新校对时不使用该修改。 |
| 忽略建议 | 本次保留原词，不写入历史。 |
| 撤回学习 | 确认内容不再参与建议，原词恢复为待核记录。 |

在同一行内检查目标词左右各两个词。换行、宽间隔和受保护内容会阻断匹配。多个线索用逗号分隔，任一命中都有可能触发。请选择靠近目标词且有区分度的关键词。遇到原拼写也是合法英文词、词义可能改变或记录冲突时，应人工确认。数字、编号、路径等受保护内容不能学习。目前以单词为单位，不会重新训练 OCR 模型。

## 词库和记录

打开**项目学习**，可添加、编辑、搜索或删除手动词条。例如正确拼写填 `LUMEN`，常见误读填 `LUMEM`，关键词填 `lamp`。可另设关联词和排除词。词库上限为 500 条且存储的 JSON 不超过 180 KB。导出只包含手动词条，导入时合并到当前项目，同名冲突会取消整次操作。删除词条与撤回学习互相独立。

![项目词库和学习记录](guide/library-zh-CN.png)

项目数据以明文保存在解压目录的 `local-data/learning.sqlite3`。确认时保存记录编号、来源、原词、目标词与关键词。学习库不写入整段文字或图片。完整备份包括各项目的学习记录，先退出再使用[数据库工具](../skills/ocr-context-corrector/references/release.md#升级和恢复)。请分享原始 ZIP，保管好个人词库文件和已使用的目录。


## RC4 · Cross-word suggestions

1. Create a fresh project and review `Quilbrook registry`. Select `Quilbrook`, type `Quillbrook`, use the cue `registry` and choose **Confirm & learn**.
2. Try `speling registry`. The preview should suggest `spelling`. Without the cue, this rule stays silent. English matching requires a unique dictionary completion of a missing double letter, an unrecognized lowercase spelling of at least six letters and a matching cue.
3. For a fixed roster, add `Willowbrook` to the project dictionary with cue `registry`. Review `Open the Wilowbrook registry now.` Turn on **Complete list mode** only if all intended names are present. The suggested spelling changes to `Willowbrook`. Undo the confirmation to remove its support.
4. Switching projects or changing manual terms resets this option. Keep it off for ordinary prose. A new name just one character away from a listed name may be changed incorrectly.

![Complete list example](guide/catalog-en.png)

## RC4 跨词建议

1. 新建项目，校对 `Quilbrook registry`，选中 `Quilbrook`，正确拼写填 `Quillbrook`，关键词填 `registry`，点**确认并记住**。
2. 试试 `speling registry`，预览会建议 `spelling`。去掉关键词，这条规则就不会触发。默认只给至少六个字母、英文词典未收录的全小写拼写尝试补回双写字母，并要求词典候选唯一。
3. 如果使用固定名单，在项目词库添加 `Willowbrook`，关键词为 `registry`。校对 `Open the Wilowbrook registry now.`。确认名单完整后勾选**完整名单模式**，预览应出现 `Willowbrook`。撤回第 1 步的学习记录，这条建议就会消失。
4. 普通文章或可能出现新名称时请保持关闭。名单外的正确名称可能被误改。切换项目或修改手动词库会关闭该选项。

![完整名单示例](guide/catalog-zh-CN.png)

[RC4 测试结果与限制 / Results and limitations](../benchmarks/learning-rc4.md)
