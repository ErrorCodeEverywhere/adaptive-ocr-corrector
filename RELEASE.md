# Adaptive OCR Corrector 1.1.0b2

**Beta candidate · 本地候选版，尚未发布**。 [验收范围、已知限制及回退步骤 / Candidate checks and rollback](BETA.md)

This build overlaps Windows OCR startup with image decoding after a user submits a page. It processes batch exports one page at a time and preserves empty processing records when resuming. The public RC4 download is an earlier release.

[长测、内存与首图耗时 / Soak tests, memory and first-read latency](benchmarks/beta-deep.md)

[Windows OCR 同图速度对照 / Windows OCR paired timings](benchmarks/windows-speed.md)

[复用 RapidOCR、EasyOCR 和 Umi-OCR / Reuse local readers](skills/ocr-context-corrector/references/existing.md)

[批量识别、校对、评估与导出 / Batch processing](skills/ocr-context-corrector/references/batch.md)

[1.1.0a8 十字体对照与反馈验证 / Multi-font results](benchmarks/windows-multifont.md)

[Windows OCR 半尺寸小字实测 / Windows OCR 13 px results](benchmarks/windows-13px.md)

[处理方式学习与实测 / Learning processing choices](skills/ocr-context-corrector/references/processing.md)

[阶段评估与实测 / Stage evaluation and results](./skills/ocr-context-corrector/references/evaluation.md)

[导入已有 OCR 文件与本地服务接入 / Import OCR exports and use a local service](./skills/ocr-context-corrector/references/adapters.md)

[中文说明](#中文说明) · [Setup and backup guide](skills/ocr-context-corrector/references/release.md) · [RC1 results](benchmarks/rc1.md) · [Version history](VERSIONING.md)

The [OCR Pipeline](skills/ocr-context-corrector/references/pipeline.md) lets you prepare a PNG or review text separately and reuse an existing reader. This preview detects compatible local OCR installations, preserves reader settings and supports automatic routing. It retains [cross-word learning](installer/LEARNING.md). A verified missing double letter can help with other lowercase English words near the same cue. Complete list mode extends matching to your project dictionary. Keep it off for ordinary text or incomplete lists. See [measurements and risks](benchmarks/learning-rc4.md). The Windows Full Package includes Python. Optional OCR engines are installed separately. The comparison chart shows the earlier 1.0.0 handoff measurements.

## What to install

- **Full Package** on Windows x64 bundles the application and a portable Python runtime. Double-click `Install.cmd` after extraction. The optional model files remain separate.

- For the standalone Agent Skill, extract its ZIP and run `python scripts/context.py --self-test`.
- For a text-only wheel, create a fresh virtual environment. Run `python -m pip install --no-index ./adaptive_ocr_corrector-1.1.0b2-py3-none-any.whl` inside it, then `python -m adaptive_ocr --self-test`.
- For a source checkout, run `python install_local.py` or `python install_local.py --image`. To install offline from a wheel in the parent folder, run `python install_local.py --offline --wheel ../adaptive_ocr_corrector-1.1.0b2-py3-none-any.whl`. The installer creates its own .venv and refuses to replace an existing one. It uses UTF-8 for captured logs and child processes so non-ASCII directory names remain readable.
- For an upgrade, keep the previous environment available. Before testing with saved labels, [take a snapshot and restore a trial copy](skills/ocr-context-corrector/references/release.md#back-up-before-upgrading). This candidate needs no schema rewrite.

## Proposed compatibility boundary

The following is the proposed supported surface for 1.x. The RC is for testing that surface. A breaking change to a supported name, required field or status meaning after 1.0 will require a new major release. We plan to announce deprecations in documentation and release notes and keep deprecated names available for at least one minor release before removal in a new major version. Minor releases may add optional fields or commands. Clients should ignore unknown output fields and use named attributes. Model predictions, candidate ordering, timing and warning text can change between versions.

| Area | Candidate contract |
|---|---|
| Python | Import `Corrector`, `Result`, `TextResult`, `review_english`, `EnglishResult` and `__version__` from `adaptive_ocr`. Use `Corrector` as a context manager with one connection per thread. |
| Word review | `correct`, `correct_many` and `add_term`. Preserve `raw`, proposed `text`, `status`, `candidates` and `occurrence_id`. Batch results follow input order. |
| English prose | `correct_text` returns `raw`, `text` and `edits`. `review_english` returns `raw`, `text` and `findings`. Offsets are half-open Python string indices in the original input. |
| Feedback | `learn`, `retract` and `inspect` operate within project and optional engine scope. Record a field ID before using it to give feedback, or let `learn` create an ID. Retraction reopens the observation. |
| Console | `adaptive-ocr` reads a UTF-8 JSON file or `-`. Use `--project`, `--engine`, `--db`, `--save`, `--inspect`, `--version`, `--self-test`. `adaptive-ocr-english` reads UTF-8 prose. `adaptive-ocr-db` supports `check`, `backup`, `restore`. A failed command returns nonzero. |
| Field JSON | Top-level `project`, `scope`, `saved`, `confirmed` and `fields` for a field request. Each returned field has `id`, `raw`, `value`, `status` and `candidates`. The proposed Python `text` corresponds to the JSON `value`. |
| Standalone Skill | Use `scripts/context.py`, `scripts/english.py` and `scripts/database.py` from the complete Skill folder. They use the same modules as the wheel. |

| Field status | Meaning |
|---|---|
| `suggestion` | Show the proposed spelling alongside the original for confirmation. |
| `review` | Preserve the original and request a check. |
| `keep` | Keep the spelling selected by the review logic. |
| `protected` | Leave the field unchanged and exclude it from learning. |

English prose review is the primary target. Local image adapters and their JSON details, advanced segmentation, exact numeric extraction, code, Chinese and mixed-language review, semantic models and the strength of learned suggestions remain experimental. Feedback files are private, unencrypted SQLite databases. Use public methods instead of relying on internal tables.

## What remains before 1.0

Review the RC results including formula markup, collect an independent installation and rollback trial, evaluate the proposed compatibility boundary against feedback and resolve any release-blocking defects. The candidate does not imply a stable release, publication on PyPI or a guarantee of OCR correctness.

## 中文说明

[OCR Pipeline](skills/ocr-context-corrector/references/pipeline.md#中文使用说明) 支持独立的图像预处理、文字校对和已有引擎接入。此开发预览版可检测并复用兼容的本机 OCR，记住读图设置并支持自动选择，保留[跨词学习](installer/LEARNING.md#rc4-跨词建议)。默认模式可以根据已确认的双写字母漏识记录，为同一关键词附近的其他英文词提供建议。只在名单完整时开启完整名单模式。[查看实测效果与误改风险](benchmarks/learning-rc4.md)。Windows 完整版内置 Python，引擎按需安装。六引擎图保留 1.0.0 验收包的实测。

1.x 拟承诺兼容的范围是英文文本校对、词条建议、反馈学习与撤回、相应的 Python 接口、命令行和 JSON 字段。具体名称见上表。字段 `raw` 始终保留原文，Python 的 `text` 对应字段 JSON 的 `value`。建议展示后再确认，待核项保留原文，保护项不进入学习记录。文本偏移按原始 Python 字符串的左闭右开区间计算。

正式版后，已承诺接口的破坏性改动将留到新主版本。计划在文档和发布说明中提前公布弃用，并至少保留一个次版本。使用方应按名称访问字段，兼容新增的可选输出字段。具体模型读数、排序、耗时和提示文案可能变化。图像适配、复杂版面、精确数值、代码、中英混排及语义模型仍为试验功能。反馈库为明文，需自行妥善保管。

正式版之前仍需核查公式标记问题，收集首次使用者独立安装、校对、撤回和回退的反馈，并确认是否存在阻碍发布的缺陷。
