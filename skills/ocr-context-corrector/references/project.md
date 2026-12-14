# Project sources and review

Use `python -I -B scripts/project.py scan.txt --project demo --root ./trusted --engine paddle` from the skill directory. The installed command is `adaptive-ocr-project`. It accepts UTF-8 OCR text or stdin via `-`. OCR itself runs upstream. There is no image upload, automatic workspace crawl or automatic training from OCR output.

## Inputs

Choose a project slug and a trusted directory outside the document. The default reads only catalog.json, glossary.json, glossary.csv, glossary.tsv and terms.txt directly in the root. If you specify one or more `--source` options, they replace this list. All source paths are relative to the chosen folder. Hidden paths, symlinks, paths outside the root, unsupported extensions and some sensitive names are rejected. These checks cannot detect all private content. Only use material you have reviewed and are authorized to process.

- JSON takes category-to-name arrays, nested localization strings or objects with term and cues. The keys provide context. Use at least two letters for an informative category.
- CSV and TSV require a term column. Optional category and cues columns provide context.
- TXT takes one name per line, optionally followed by a tab and context words.
- Markdown is opt-in. It extracts repeated alphabetic words and Chinese segments with distinct neighboring contexts. It ignores fenced blocks and lines containing links or common secret markers. Do not supply code, chat logs, entire repositories, personal records or credentials.

The limits are 32 files, 2 MB per file and 8,000 distinct terms. The matcher currently supports short Latin names and Chinese terms. It does not repair numerical IDs, reconstruct missing lines or promise to recognize a term absent from the sources.

## Memory and evidence

With `ProjectContext("map", engine="paddle")` the database exists only during the call. A second positional argument such as `"local/terms.db"` enables plaintext storage. For the CLI this requires `--save-db PATH`. Never publish this file. Use distinct project keys for unrelated roots.

Call `refresh(root, files=None)` to atomically replace that project's file-derived terms and source hashes, without deleting confirmations. Repeated imports do not increase support. File contents do not automatically refresh. An invalid or empty import leaves the last snapshot intact. Use `forget_sources()` to discard the imported vocabulary. Old observations and confirmations remain separate. Source names, terms and nearby cues can be sensitive even without full text.

Project files are shared by engine profiles in that project. Human or image confirmations are isolated by project and engine. After verifying a mistake, call `key = project.learn("Aetherlon", "Aetherion", cues=["district"], source="user")`. To confirm a correct raw reading, set both strings to that reading. Use `project.retract(key)` to withdraw it. Two distinct confirmed target forms can support a related spelling change if local cues also agree. Source replacement never promotes a suggestion to a label.

`project.review(text)` performs project matching followed by ordinary document review. Use `protected_spans` for names or text that must remain exact. The returned raw, project_text and text represent the three steps. Project edit offsets refer to the raw string. Each project edit includes a proposed name, a reason, supporting cues and source files when present. A verified feedback-only match can have no file. The nested review uses project_text. Candidate ties are reported in conflicts. Project cues cannot establish that an unlisted but similar name is wrong. Review uncertain replacements.

`describe()` summarizes counts, relative source names, hashes and an optional domain hint. The hint is heuristic. It does not select a project, open more files or force edits.
