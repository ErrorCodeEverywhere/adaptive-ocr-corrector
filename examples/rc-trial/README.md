# First-use trial / 首次试用

From the source root run `python examples/rc-trial/try_release.py`. It uses artificial examples in a temporary folder, starts each step in a new Python process and removes the trial data on exit. Expect five checks followed by PASS. It exercises suggestion, protection, ambiguity, confirmation, reopening, backup, retraction and restoration. It uses no image engine, network connection or pre-existing feedback.

在源码根目录执行 `python examples/rc-trial/try_release.py`。它会在临时目录用示例文字练习校对、确认、重新打开数据库、备份、撤回和恢复。每一步都启动新的 Python 进程。最后应出现 PASS，退出时清理试用数据。不会连接网络或访问旧数据库。

[How to try your own examples safely / 使用自己的材料](../../skills/ocr-context-corrector/references/release.md) · [Candidate scope / 候选版范围](../../RELEASE.md)
