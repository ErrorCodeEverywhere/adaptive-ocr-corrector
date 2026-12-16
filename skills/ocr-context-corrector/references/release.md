# 1.0.0rc1 · Trial guide / 候选版试用

[English](#try-it-offline) · [中文](#离线试用)

## Try it offline

Use a fresh folder. The core needs Python 3.9+ with SQLite. You can test the standalone Skill before installing the package. Run these commands in the extracted Skill folder.

~~~sh
python scripts/context.py --version
python scripts/context.py --self-test
~~~

Expect `1.0.0rc1` and JSON containing `"ok": true`. This checks context, protected values, learning, retraction and English review in memory. It does not start an image model or touch your feedback file. For an installed wheel use `python -m adaptive_ocr --self-test`. The image libraries and model files are optional. See [setup](start.md) and [Windows runtime](vision.md#windows-runtime).

### What to try

Use a disposable folder and invented text. Start by reviewing the word `HOM` with the context `火腿`. Expect a suggestion for `HAM`. Verify that the original stays visible, a protected identifier stays unchanged and conflicting context requests review. Then confirm one spelling, close the process, reopen the same database and retract the label. Confirm the count falls again. The sample session in the source archive is in `examples/rc-trial`.

If something fails, note the OS, Python version, exact step, expected result, actual result and whether the problem repeats. Share only redacted examples. Never attach your database, local configuration, private images or unredacted output from `--inspect`.

### Back up before upgrading

One SQLite file may contain **all projects and engine scopes**, in plain text. Keep it private. Close writers first. Substitute the full path to the existing file for `history.sqlite3`. The CLI default is `~/.local/share/ocr-context-corrector/learning.sqlite3`. The Python API defaults to memory and requires a file path for persistence.

~~~sh
python scripts/database.py check history.sqlite3
python scripts/database.py backup history.sqlite3 snapshot.sqlite3
python scripts/database.py restore snapshot.sqlite3 trial.sqlite3
python scripts/database.py check trial.sqlite3
~~~

For an installed package replace `python scripts/database.py` with `adaptive-ocr-db` or `python -m adaptive_ocr.database`. Compare the returned counts. Use the restored **new** file for your first RC run. Both copy commands require a new path, including no leftover SQLite sidecars. They use SQLite's snapshot API rather than copying an open database file. They check the supported table layout, keys, SQLite integrity and record totals. They do not validate the correctness of individual labels or encrypt them. Use a local filesystem supporting atomic file publication. A backup does not include preferences, models, images, code or dependencies.

To roll back, close the candidate and use the previous environment with the untouched original database or a new restore from the pre-upgrade snapshot. Feedback added after that snapshot remains in the trial file. No automatic merge occurs. Keep both files until you verify the result. A database snapshot is not a model or full system backup.

## 离线试用

解压到新目录。核心功能需要带 SQLite 的 Python 3.9 或更新版本。打开 Skill 目录，运行 `python scripts/context.py --version` 和 `python scripts/context.py --self-test`。版本应为 `1.0.0rc1`，自检应返回 `"ok": true`。安装 Python 包后也可运行 `python -m adaptive_ocr --self-test`。自检只用内存示例，不访问原有反馈库，也不启动图像模型。

建议先用虚构文字试一遍。确认在火腿语境下保留原文 HOM 并建议 HAM，受保护的编号不改，线索冲突时提示人工检查。再确认一条错字，关闭程序，重新打开同一份试验数据库并撤回。源码包中的 `examples/rc-trial` 提供可直接运行的示例。

### 升级和恢复

旧数据库可能明文保存多个项目与引擎的记录，备份同样需要保密。先关闭写入程序，按上面的四条数据库命令检查、备份、恢复、复查。已安装的用户可用 `adaptive-ocr-db` 代替 `python scripts/database.py`。把示例路径换成现有文件的完整路径。命令行默认文件位于 `~/.local/share/ocr-context-corrector/learning.sqlite3`，Python API 默认使用内存。

备份和恢复都要求新文件名，同名数据库或日志文件存在时会拒绝写入。使用本地文件系统。核对项目范围数、记录数、已确认数和待核数，再让候选版打开恢复出来的新文件。检查能发现部分数据库损坏和结构不兼容，不能证明标签内容正确。备份不包含偏好设置、模型、图片或程序。

需要回退时，关闭候选版，用旧环境打开原库，或从升级前的快照恢复到另一个新路径。试用期间新增的确认仍留在试验库，不会自动合并。确认结果前请保留各份文件。反馈问题时可提供系统、Python 版本、操作步骤和脱敏结果，不要上传数据库或私人图片。
