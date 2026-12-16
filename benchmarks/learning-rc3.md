# RC3 · Does project feedback help? / 项目学习的实际效果

[How to use the interface / 图文教程](../installer/LEARNING.md) · [Counts / 计数](learning-rc3.csv)

**The measured gain was small and depended on repeated mistakes.** The smart Tesseract.js path corrected one additional character on 96 new sentences. Windows OCR showed no gain. Retraction restored the pre-learning previews. A separate replay revealed a risk of changing valid words. RC3 now holds those suggestions for confirmation.

**学习效果取决于错拼能否重现。** Tesseract.js 按需模式在第一组 96 张新句子上少错 1 个字符，Windows OCR 持平。撤回后预览恢复到学习前。另一次回放发现误改正确单词的风险，因此保留这类建议供确认。

## New rendered images / 新图实测

Two sets each use 48 names, with one teaching sentence, two different evaluation sentences and one full-size control per name. Windows OCR and Tesseract.js each read all 384 images directly and in smart mode. The first set was rendered at 45%, 50% or 55% for each name. The second used 60%, 65% or 70% with different names. Controls used the original dimensions. These are synthetic screenshots with real engine outputs. They deliberately test repeated vocabulary. They do not measure naturally occurring error frequency.

The teaching script used source text to simulate a person's confirmation. It required an identifiable error of one to three character edits between intact context anchors. Confirmation never used a test sentence. The same engine readings were passed to the UI service before learning, after reopening the saved project and after undoing all confirmations. Character scoring removes whitespace and preserves case and symbols. A direct reading that returns no text counts as a deletion of the whole reference.

| First set / 第一组 | Confirmations | Errors before → after → undo | Accuracy before → after | Improved / worse images |
|---|---:|---:|---:|---:|
| Windows OCR direct | 0 | 3,502 → 3,502 → 3,502 | 0% → 0% | 0 / 0 |
| Windows OCR smart | 1 | 100 → 100 → 100 | 97.144% → 97.144% | 0 / 0 |
| Tesseract.js direct | 5 | 81 → 79 → 81 | 97.687% → 97.744% | 2 / 0 |
| Tesseract.js smart | 1 | 13 → 12 → 13 | 99.629% → 99.657% | 1 / 0 |

At the smallest sizes Windows direct returned empty strings on the 96 evaluation images. The project cannot correct missing text. For Tesseract.js direct, repeated errors included `Quilbrook` and `Cloudiine`. In smart mode the corrected word was `Illusion`. In the second set no teaching image had an eligible target error. Its unchanged results provide no evidence about learning. No control image regressed in either set.

两组各 48 个名称，每个名称用一张教学图、两张不同语句的测试图和一张原尺寸对照图。实际调用两个本地引擎的原图和按需模式，共 384 张生成图片。第一组名称对应 45%、50% 或 55% 尺寸。第二组使用新名称和 60%、65% 或 70% 尺寸。教学图的原文用于模拟确认，必须有完整上下文锚点和可辨认的单词错误。没有用测试句做确认。固定同一批 OCR 读数，对比学习前、重新打开项目后和撤回后的预览。

第一组 Windows 原图直读在 96 张低清测试图片上均为空读，缺失的文字无法靠本次学习恢复。第二组没有符合规则的教学错词，因而无法衡量新收益。两组原尺寸对照图均无退步。这些是受控测试，不能代表长期真实用户体验。

## Transfer checks / 跨段落验证

For the earlier 900 prose images, we split the original 300 regions by passage within each source group. The three sizes stayed together. The teaching side used 360 images and evaluation used 540. A simulated reviewer confirmed isolated spelling differences with an adjacent matching word. The first implementation let single examples override valid words. For example, learning a correction from sensor to sender could change a correct occurrence of sensor near the same cue. On direct GLM-OCR outputs it improved one image and hurt 25, moving from 12,186 to 12,231 edits. We used these failures to add a valid-word guard. With it, both direct and smart modes tied their pre-learning scores, with 12,186 and 349 edits respectively. This is a development replay. It cannot independently validate the guard.

On the 0.41 archive, we grouped matching quotation styles and sizes by the underlying text. Each of six readers used 72 images for simulated confirmation and 72 for evaluation. None gained or lost characters after feedback. Three readers had no eligible labels. No new six-engine inference was performed. The main chart reports the earlier OCR benchmark.

历史正文组按内容切分，同一段的三档尺寸放在一起。360 张用于模拟确认，540 张用于评估。初版在 GLM 原图读数中出现 1 张改善、25 张退步。例如把 sensor 确认为 sender 后，原本正确的 sensor 也可能因共享相同线索被替换。增加常见单词保护后，原图与按需两组的字符错误数分别保持在 12,186 和 349。这批记录参与了修订，不能作为独立泛化证明。

0.41 六引擎存档的 144 张图片按原文分组，同一句的引号及尺寸变体不跨组。每个引擎 72 张用于模拟确认、72 张评估。六组均未出现新增改善或退步，其中三组没有可确认样本。首页六引擎图仍为 0.41 实测。
