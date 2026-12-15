# 0.28.0a1 · How much can a short review recover?

Ranking changes the order in which a person sees suggestions. It neither changes the OCR engine nor accepts a correction. A useful suggestion exactly repairs a previously wrong aligned word and reduces alphanumeric edit distance without damaging another aligned word. The simulation assumes a reviewer accepts only verified fixes. It does not measure human reading time or the effect of retraining.

## One size per panel

To test how much the result depends on repeated images, we ran a separate control after the pooled trial. Each draw picked one size per new panel, with 40 originals, 40 at 75% and 40 at 50%. These are 30 seeded reassignments of the same 120 panels. Averages describe those draws. They are not independent studies. Both engines used the same size assignment and ranked within their own project, then shared a single review budget.

| Checks | Input order | Random expectation | Ranked | Ranked range |
|---:|---:|---:|---:|---:|
| 5 | 0.33 | 0.42 | 2.83 | 0–5 |
| 10 | 0.33 | 0.84 | 3.57 | 2–6 |
| 20 | 2.13 | 1.69 | 8.53 | 5–10 |

Across draws, an average of 13.4 out of 158.6 candidates were useful. The first 20 checks found about four times as many useful proposals as the original order. For separate 20-item queues, GLM-OCR averaged 3.67 useful proposals and Tesseract.js averaged 6.07. Each separate queue gets its own budget, so those numbers cannot be added for a shared budget.

## Pooled replay

| Set | Useful / pending | First 5 | First 10 | First 20 | Of those 20, useful edits withheld by the stricter gate |
|---|---:|---:|---:|---:|---:|
| 0.27 panels | 37 / 486 | 5 | 10 | 18 | 7 of 12 |
| New panels | 41 / 476 | 5 | 10 | 18 | 8 of 17 |

The original manifest puts the cleanest images first. It found zero useful proposals at all three budgets in both pooled batches. This makes it a weak comparison. Uniform random sampling would yield 1.52 and 1.72 useful suggestions in 20 checks. Repeated sizes let a clearer reading of the same text support another reading. With only the 50% images, 20 ranked checks found 10 useful proposals on each set, compared with 6 and 5 in input order.

## Protocol and limits

* We reused the saved 0.27 readings. We froze the ranking weights before scoring a new batch of 120 synthetic panels rendered at three sizes. The new batch changes names, regions, order and some fonts. It shares the generator, familiar names and 500 simulated corrections per engine. This tests a related distribution.
* Each engine read the new images after bicubic 2× enlargement and a 32-pixel white border. The strict project text remained unchanged by ranking. Reference strings entered only after prediction. No answer key, image size or OCR ground truth enters the rank score.
* The strongest signal is another record containing the proposed spelling between the same two nearby words. Consistent raw readings count against a change. Other signals include a catalog entry, previous feedback, rarity and the share of unfamiliar words. Repeated spellings with different surroundings remain separate. Earlier items win ties in input order, while ranked ties use record ID, offset and engine. Random expectation equals budget × useful fraction.
* The primary counts compare fixed and incorrect word positions against the enlarged reading. A word suggested by an older weak rule may also be useful. Only a subset came from the additional 0.27 gate. A verifier who knows the reference is an optimistic proxy for a human reviewer.
* On this machine the median of three warm runs on 360 new images took 0.517 s for GLM-OCR text review and 0.541 s including ranking. For Tesseract.js the corresponding times were 0.382 s and 0.410 s. OCR, database setup and human review were excluded.

[Aggregate counts](queue28.json) · [Python and Skill usage](../skills/ocr-context-corrector/references/queue.md)

## 中文说明

每张新面板只选一个尺寸，按原尺寸、75%、50% 各 40 张分配，重复抽样 30 次。两款引擎各自计算优先级，再合并为一个队列。前 20 条平均找到 8.53 条有效建议，按输入顺序为 2.13 条。约四倍的提升指相同复核次数下能找到的有效建议数。排序没有改变自动识别文字，测试也没有测量真人阅读时间。

合并三个尺寸时，清晰版本可能提供同一名称的正确拼写。原始列表又恰好按清晰度从高到低排列，前 20 条没有有效建议。因此同时报告随机期望和单尺寸抽样对照。旧面板前 20 条能改对 18 处，其中 7 处属于 0.27 额外拦下的 12 处正确修改。新面板的 18 处中有 8 处来自额外拦下的 17 处。新旧数据共用合成模板和训练历史，真实项目仍需验证。
