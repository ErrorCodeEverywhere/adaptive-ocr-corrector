# Build the Windows x64 portable installer

The 1.1.0 EXE is a self-contained setup program for a writable folder. It needs no Store identity or certificate installation. The resulting file is unsigned. Use a clean checkout of this snapshot on Windows x64 with Python 3.12 and the .NET Framework 4.x C# compiler.

1. Place the three inputs below in a sibling directory named `inputs`. Use the source ZIP and wheel from the same release. Check them against the release SHA-256 list.
2. Obtain the unmodified [CPython 3.13.17 embedded distribution for Windows x64](https://www.python.org/ftp/python/3.13.17/python-3.13.17-embed-amd64.zip). Its SHA-256 must match the Python entry in [downloads.json](downloads.json).
3. From the source root run the following command in PowerShell. Supply a new output path. Compilation runs locally and does not download dependencies.

```powershell
python -I -B installer/build_setup.py --source ../inputs/adaptive-ocr-corrector-1.1.0-source.zip --python-zip ../inputs/python-3.13.17-embed-amd64.zip --wheel ../inputs/adaptive_ocr_corrector-1.1.0-py3-none-any.whl --output ../output/Adaptive-OCR-1.1.0-Setup-x64.exe
```

The release ZIP uses `adaptive-ocr-corrector/` as its top-level folder. The explicit file list in [MANIFEST.in](../MANIFEST.in) excludes local files and build artifacts. To reconstruct that ZIP from a clean checkout, archive only the paths on its `include` lines under that folder. Build the matching wheel from a second clean copy with `python -m pip wheel . --no-deps --wheel-dir ../inputs`. Preserve file contents and line endings. Compiler metadata and compression can change the EXE digest across builds.

[Setup.cs](Setup.cs) embeds the terms and a checked archive. The setup defaults to offline text review. Image tools require an explicit import or download. Never distribute a used installation or the optional wheel cache. Keep the [runtime conditions](../WINDOWS-NOTICES.txt), [project license](../LICENSE) and [asset notices](../THIRD-PARTY.md) intact. Check both form languages, a fresh install, an existing destination, the text example, image preparation and exit before sharing any build.
