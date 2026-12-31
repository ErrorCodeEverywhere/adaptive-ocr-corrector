# Adaptive OCR Corrector 1.1.0b10 · 右对齐表格与版本兼容

[English notes](#english-notes) · [逐图结果](right-tables.csv) · [共享复核](../skills/ocr-context-corrector/references/shared-review.md) · [升级和回退](../BETA.md)

## Windows 英文 OCR 表格

原先只要某一行缺一个值，整张表就可能退回按列输出。现在程序按每列稳定的左边缘或右边缘匹配表头，再根据数字的位置确定行。空缺保留为空，不用相邻列的数补齐。只有第一列的文字标签可以跨两行，两个独立数字不会合成一个数。原始读数保留，重排后的页面带有 `check-table-order` 提示。请对照列标题核验金额、正负号和单位。

### 已参与调试的回归组

| 版式 | 张数 | b4 | b9 | b10 | b10 整页全对 |
| --- | ---: | ---: | ---: | ---: | ---: |
| 数字右对齐 | 60 | 58.55% | 58.55% | **99.00%** | 31 |
| 左对齐 | 60 | 94.07% | 94.07% | 98.22% | 32 |
| 三栏正文 | 60 | 98.96% | 98.96% | 98.98% | 45 |

右对齐组的 9,187 个参考字符中，错误数由 3,808 降至 92。27 张改善，33 张持平。另修复了复读结果可能重复添加前缀的问题，例如把 `col lection` 改成 `col collection`。无法确认的读数继续保留供核对。

### 冻结表格规则后生成的独立截图

| 版式 | 张数 | b4 | b9 | b10 | 改善 / 持平 / 退步（相对 b4） | b10 整页全对 |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| 数字右对齐 | 120 | 85.00% | 85.00% | **97.46%** | 19 / 101 / 0 | 84 |
| 含空位和负数的右对齐表格 | 40 | 25.04% | 25.04% | **97.45%** | 39 / 1 / 0 | 24 |
| 左对齐 | 40 | 96.13% | 96.13% | 96.75% | 1 / 39 / 0 | 26 |
| 三栏正文 | 40 | 97.47% | 97.47% | 97.47% | 0 / 40 / 0 | 32 |

这组是合成的浏览器截图，采用 8 种字体、14 至 18 px 文字和 3 至 6 列。每一版使用相同图像，参考答案只用于评分。表格逻辑冻结后调整过英文拼写复核，重跑已核对这 240 个结果均未改变。

120 张常规右对齐表格有 19,130 个参考字符，错误数从 2,869 降至 486。**整页全对率为 70%**。未重排的 3 张（screen-001、screen-092、screen-100）合计占 340 个错误，都有复核提醒。三栏正文均未被重排。原始识别文本在所有对照中一致，改善主要来自按行排列。该结果不能说明所有数字均正确，也不覆盖合并单元格或任意实拍表格。

按每张图的输出和参考文本分别做 NFC 规范化并去掉空白，保留大小写、数字和标点。字符正确率为 1 减去同一类别的编辑距离总和除以参考字符总数。整页全对要求该页编辑距离为零。空白不计分，因此数值落在哪个空白单元格需另行检查。所列数据为未人工编辑的最终预览，没有跨组平均。

## 复测

在已有 Playwright 和 Chrome 的环境中，从源码根目录执行第一条命令，在新目录生成固定种子的测试截图和参考文件。使用已启用英文识别的 Windows OCR 和已安装图像依赖的 Python 运行后两条。参考文件不作为图片输入，批处理需使用全新的输出路径。

~~~bat
node benchmarks\right_tables.cjs samples
python skills\ocr-context-corrector\scripts\pipeline.py batch samples results.json --engine windows --review-policy shared
python benchmarks\score_right_tables.py samples\truth.json results.json
~~~

## 版本整合

这个本地包合并了 b4 的低资源模式与自动保存，以及独立 b5 至 b9 的首次读图、多格式导入、批处理并行、共享复核、小字复读与字段证据。低资源模式或自动保存启用时仍会按顺序处理。Python 和 Skill 的旧调用继续采用原有默认策略，需要桌面复核时显式选 `shared`。

- 以同一个五页暂停任务为基础，分别用 b4 至 b9 的任务写入代码保存。b10 拒绝损坏副本，能恢复并续跑六份正常文件，保留人工确认、编辑和答案。
- b9 的 70 份技术资料按原尺寸和 75% 各测一遍。新旧导出的 140 条记录除计时外一致。另有 509 份混合样本的结果与 b9 一致，包括原文、预览、警告和复核证据。已核对单图和批处理的字段定位、确认与撤销。
- 桌面、Python wheel 和 Skill 在 240 份新截图与 140 个技术资料输入上使用相同的 Windows 复核方式，原文、读数、预览、最终文字、警告、复核标记和证据一致。
- 早期版本的 12 小时长测只适用于 [b3 与 b4](beta4.md)，本次没有把它作为 b10 长测结果。既有字段复核仍可能漏报。升级前请保存旧版目录、项目备份和任务副本。

## 低内存设备

**4–8 GiB Windows 实体机待验。** 现有电脑报告物理内存总量约 31.8 GiB。补充验证在同一台电脑上把识别测试进程组限为 2 个逻辑处理器和 1 GiB 提交内存，不含浏览器。[Windows 作业对象的内存上限](https://learn.microsoft.com/en-us/windows/win32/api/winnt/ns-winnt-jobobject_extended_limit_information)只限制该组进程的提交量。在该限制下，240 份新截图和 509 份混合样本的结果分别与未限内存的运行一致，峰值提交量约为 221 和 561 MiB。该测试无法模拟低内存电脑上的操作系统、浏览器和磁盘竞争。

在目标机器完整解压后，可用以下命令检查自动识别低资源模式、重复读图和坏图恢复。只用包内示例、临时配置和已有系统英文 OCR。报告不包含图片、文件路径或识别文本。建议先关闭其他测试实例。

~~~bat
runtime\python.exe -I -B -X utf8 benchmarks\device_check.py device-result.json
~~~

`passed` 表示示例流程通过。还需核实机器本身、`physical_memory_mib`、`low_resource`、`offered_lanes` 和实际使用体验。物理内存容量不能单独证明是真实低配设备。

## English notes

On 120 fresh synthetic screenshots with right-aligned numbers, final-text character accuracy rose from 85.00% to 97.46%. Exactly 84 of 120 pages matched after whitespace removal. Three pages retained column order and accounted for 340 of the 486 remaining character errors. Always check values against the original headings. The original 60 screenshots used for development scored 99.00% and are reported separately.

The build preserves the earlier default Python and Skill behavior. Select shared review explicitly to reproduce desktop checks. Recovery files written with b4 through b9 were tested on b10. A process memory limit on the development machine is only a supplemental check. Validation on a physical 4–8 GiB Windows PC remains pending. This candidate has not been published.
