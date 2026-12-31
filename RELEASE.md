# Adaptive OCR Corrector 1.1.0

**Full edition.** Active development has ended. Start with the [Python quickstart](README.md#quickstart) or the [standalone Skill](skills/ocr-context-corrector/SKILL.md). For the separate, unsigned Windows x64 installer, follow the [portable setup guide](WINDOWS-START.md). Only the EXE contains the Python runtime. No release asset includes external OCR engines, third-party OCR models or optional image wheels.

## Choose a file

- **Windows desktop** — `Adaptive-OCR-1.1.0-Setup-x64.exe` runs the portable setup. It has no MSIX package identity. Test Windows OCR locally before relying on it.
- **Python** — `adaptive_ocr_corrector-1.1.0-py3-none-any.whl` installs the library and command-line tools in an existing Python 3.9+ environment.
- **Source and Skill** — `adaptive-ocr-corrector-1.1.0-source.zip` contains the reviewed project, tests, data notices and [setup build instructions](installer/BUILD.md). Use this ZIP to rebuild the Windows package. GitHub's automatically generated archives can have a different directory layout and checksum.

The SHA256SUMS.txt file covers the named release assets. Check downloads before opening them. A matching hash only verifies agreement with that list. It does not identify the publisher.

## What changed for distribution

Version 1.1.0 uses the reviewed b22 distribution with new release metadata, installation paths and documentation. The charts retain their original test version. No new six-engine run is claimed.

The Python recognition code and ten local image filters are unchanged from the evaluated b22 build. Two numeric tables for PP-OCRv5 identifier review were regenerated from open font inputs. The tables can affect short labels and IDs. Always compare them with the original. Historical measurements made with earlier tables describe those builds only. See [third-party notices and reproduction steps](THIRD-PARTY.md).

The [six-engine comparison](results/Benchmark.md) describes 48 English pages at three sizes. [Historical evaluations](HISTORY.md) and the [Windows beta notes](BETA.md) cover different versions, tasks and environments. Archive links identify historical measurements. The corresponding commits, licensed test documents and original development history are outside this source snapshot.

## Installation and data

Install from the source root in a fresh environment. The package and the Skill use the same library. The standalone Skill requires its complete directory. Optional image features and OCR engines have separate requirements. See [setup](START-HERE.md), [adapter guidance](skills/ocr-context-corrector/references/adapters.md) and [backup and recovery](skills/ocr-context-corrector/references/release.md). Keep a separate backup before trying an existing project. SQLite state and recovery copies may contain unencrypted inputs.

## License

Original work uses [MITNC-1.0](LICENSE). Retain the notices and the Section 2 restrictions. Earlier copies distributed under MIT retain their original terms. See [third-party materials](THIRD-PARTY.md).

## 中文说明

这是 Adaptive OCR Corrector 1.1.0 完整版。首页图表保留 b22 的实测数据。源码和 Skill、Python wheel 及 [Windows 便携安装包](WINDOWS-START.md#中文说明)分别提供，均不捆绑外部识别引擎或大型模型。两份用于编号复核的字形表已用开放字体重新生成。请对照原图核验编号。[中文入口](README.zh-CN.md)
