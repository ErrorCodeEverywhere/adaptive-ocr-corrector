# 0.35.0a1 · Adaptive routing on single crops

The new option selects a reader from the configured set using the image layout. It does not know the file name, task or reference. It can check the initial reading of a compact line before deciding whether numeric retries apply. [API and CLI examples](../skills/ocr-context-corrector/references/adaptive.md)

## What was measured

We shuffled 2,376 crops using a fixed seed and keyed them by pixel-file digest. This benchmark reuses 400 English passages from the [0.24 study](independent.md), 119 table rows and 273 fields from the [six-engine study](six34.md). Each source occurs at 100%, 75% and 50%. They are matched variants of 792 items. The numeric cohort contains 240 synthetic fields and 33 real cells per scale.

The selector received pixel arrays only. We replayed six fixed-reader configurations, a GLM-OCR and Qwen pair, and a pool of all six readers. For each configuration we used the same crop policy, first-pass enlargement, retry logic and fallback rules. A fixed reader could not fall back to another model. We verified each requested local crop against the saved pixel hash and reading mode. References entered during scoring. First-pass transcripts were reused. This measures routing on a known collection whose prior scores informed the policy. A separate live diagnostic is below.

The first three columns in the homepage chart preserve the old input controls (native, bicubic 2×, then 32 px white margins). The fixed-reader column is a new replay using the 0.35 policy with only that reader enabled. Older Auto columns used different policies, including Paddle line retries.

## Results

| Configuration | Prose | Tables | Exact fields | Warm seconds per 36 |
|---|---:|---:|---:|---:|
| Six readers available | 99.962% | 99.693% | 97.07% | — |
| GLM-OCR and Qwen available | 99.962% | 99.693% | 97.07% | 6.08 |
| GLM-OCR only | 99.962% | 99.693% | 77.29% | 5.42 |
| Qwen3-VL-2B only | 99.952% | 99.665% | 97.07% | 8.53 |
| PP-OCRv5 only | 99.901% | 97.401% | 84.25% | — |

Prose and tables use pooled alphanumeric edit distance, ignoring case and punctuation. Fields require an exact match after NFC normalization and trimming outer whitespace. Alternatives receive no credit. Each of the six-reader and two-reader replays selected GLM-OCR on 1,200 passages and 345 table crops. Qwen handled 12 compact table labels and all 819 numeric crops. Both pools produced identical text. No engine fallback was needed on this batch.

* Prose had 108 edits in 284,544 letters and digits. Tables had 77 in 25,050. On the table set, only 121 crops had strong grid or column evidence, 7 had weak column evidence and 229 were read as text. The accuracy score cannot guarantee correct cell structure.
* The router matched 795 of 819 fields versus 633 for fixed GLM-OCR. It gained 170 exact fields and lost 8. The gain reflects reader selection. The numeric recognizer itself did not change.
* The six-reader route matched the best aggregate fixed score per task. It does not know which reading is correct on a given image. These results do not show a universal best engine.

## Live checks and limits

We timed 12 crops per task with four distinct items per size, rotating configuration order per image over three runs. The table reports median warm batch time. Both models were loaded before timing. Model startup and PNG decoding are excluded. The two-reader route took about 12% longer than GLM-OCR alone and 29% less time than Qwen alone. All 324 live previews matched their replay text. The 36-image CPU-only PP-OCRv5 check also matched replay. Loading both vision models can cost more time and memory for one-off jobs.

On 72 additional generated images (24 items at three sizes), a three-line borderless table label was read out of order at all sizes. We added a weak-column warning after inspecting that case. It now asks for review and retains the wrong order. The table subset scored 90.00% (72 edits in 720 characters). The 24 prose crops scored 100% on 924 letters and digits. The router exactly matched 21 of 24 fields. One negative measurement failed at all sizes, twice due to a hyphen replacing a mathematical minus and once with a changed decimal separator. These probes are development diagnostics and do not enter the headline totals.

[Aggregate scores and times](auto35.json) · [Previous controls](six34.json)

## 中文说明

同一批 2,376 张图分别配置六款可选、双引擎可选和六种单引擎。程序只接收图片像素和可用引擎，评分才读取参考答案。六款可选和仅配置 GLM-OCR、Qwen 的回放输出一致。相对固定 GLM，数值多对 170 张、少对 8 张，净增 162 张。正文和表格总分持平。原始语料已用于之前的开发，不能当成完全独立的新来源。

实机计时比较三种配置，每种跑三轮，排除模型启动和文件解码。自动用时比固定 GLM 高约 12%，比固定 Qwen 少约 29%。读数相同不保证版式正确，特别是无边框表格。额外 72 张诊断图单列，未计入首页。
