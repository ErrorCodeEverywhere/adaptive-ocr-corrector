"""Bounded local OCR discovery. Never import or run a discovered reader here."""
import json
import os
from pathlib import Path
import subprocess
from itertools import islice

from assets import VISION, LOCK, digest


def local_path(raw):
    if not isinstance(raw, (str, Path)) or not raw:
        return None
    path = Path(raw)
    if not path.is_absolute() or str(path).startswith(("\\\\", "//")):
        return None
    return path


def windows_english():
    """Ask the OS about its own language feature, without recognizing an image."""
    if os.name != "nt":
        return False
    system = Path(os.environ["SystemRoot"])/"System32/WindowsPowerShell/v1.0/powershell.exe"
    command = (
        "$null=[Windows.Media.Ocr.OcrEngine,Windows.Foundation,ContentType=WindowsRuntime];"
        "$null=[Windows.Globalization.Language,Windows.Foundation,ContentType=WindowsRuntime];"
        "if([Windows.Media.Ocr.OcrEngine]::IsLanguageSupported("
        "[Windows.Globalization.Language]::new('en-US'))){exit 0};exit 1"
    )
    try:
        check = subprocess.run([str(system), "-NoProfile", "-NonInteractive", "-Command", command],
                               capture_output=True, timeout=8, creationflags=subprocess.CREATE_NO_WINDOW)
        return check.returncode == 0
    except (OSError, subprocess.TimeoutExpired):
        return False


def _registry_dirs():
    if os.name != "nt":
        return
    import winreg
    for hive in (winreg.HKEY_CURRENT_USER, winreg.HKEY_LOCAL_MACHINE):
        for key in (r"SOFTWARE\Tesseract-OCR", r"SOFTWARE\WOW6432Node\Tesseract-OCR"):
            try:
                with winreg.OpenKey(hive, key) as handle:
                    yield winreg.QueryValueEx(handle, "InstallDir")[0]
            except OSError:
                continue


def find_native(env):
    """Inspect absolute local locations only. Do not execute --version on a PATH hit."""
    candidates = [env.get("TESSERACT_CMD")]
    folders = env.get("PATH", "").split(os.pathsep) + list(_registry_dirs())
    for name in ("ProgramFiles", "ProgramFiles(x86)", "LOCALAPPDATA"):
        parent = local_path(env.get(name))
        if parent:
            folders.extend([parent/"Tesseract-OCR",parent/"Programs/Tesseract-OCR"])
    for folder in folders:
        directory = local_path(str(folder).strip('"'))
        if directory:
            candidates.append(directory/"tesseract.exe")
    for raw in candidates:
        try:
            exe = local_path(raw)
            if not exe or exe.name.lower() != "tesseract.exe" or not exe.is_file():
                continue
            actual = local_path(exe.resolve())
            if not actual or actual.suffix.lower() != ".exe":
                continue
            data = local_path(env.get("TESSDATA_PREFIX")) or actual.parent/"tessdata"
            return dict(kind="native", path=str(actual), sha256=digest(actual), tessdata=str(data))
        except (OSError, RuntimeError, ValueError):
            continue


def find_paddle(env, models, extra_prefixes=()):
    """Match an active Windows Python environment and complete local mobile models."""
    roots = [models]
    for key in ("PADDLE_PDX_CACHE_HOME", "PADDLE_HOME"):
        base = local_path(env.get(key))
        if base:
            roots.extend((base/"official_models", base))
    roots.append(Path.home()/".paddlex/official_models")
    prefixes = [local_path(env.get(key)) for key in ("VIRTUAL_ENV", "CONDA_PREFIX")]
    prefixes.extend(extra_prefixes)
    for part in env.get("PATH", "").split(os.pathsep):
        folder = local_path(part.strip('"'))
        if folder and folder.name.lower() == "scripts":
            prefixes.append(folder.parent)
        elif folder and folder.name.lower().startswith(("python", "anaconda", "miniconda")):
            prefixes.append(folder)
    for prefix in dict.fromkeys(prefixes):
        if not prefix:
            continue
        try:
            lib = prefix/"Lib/site-packages"
            if not all((lib/name/"__init__.py").is_file() for name in ("paddleocr","paddle","cv2","numpy")):
                continue
            if not any(lib.glob("paddleocr-3.*.dist-info")):
                continue
            exe = prefix/"Scripts/python.exe" if (prefix/"pyvenv.cfg").is_file() else prefix/"python.exe"
            if not exe.is_file():
                continue
            for directory in [*roots, prefix/"models"]:
                if all((directory/f).is_file() and (directory/f).stat().st_size == spec["size"]
                       for f,spec in LOCK["models"]["paddle"].items()):
                    return dict(kind="python", path=str(exe), models=str(directory),
                                sha256=digest(exe))
        except (ValueError,OSError):
            continue


def _record(path):
    try:
        if not path.is_file() or path.stat().st_size > 16384:
            return {}
        value = json.loads(path.read_bytes())
        return value if isinstance(value, dict) else {}
    except (OSError, ValueError):
        return {}


def data_roots(root, data, env, extra=None):
    """Look beside the application and under standard user folders, never walk a drive."""
    home = Path.home()
    parents = [root.parent, root.parent/"engines", home/"Downloads", home/"Desktop",
               home/"Documents", home/"Documents/Codex"]
    for parent in list(root.parents)[:3]:
        if parent.parent != parent:
            parents.append(parent/"engines")
    for var in ("LOCALAPPDATA", "ProgramFiles"):
        path = local_path(env.get(var))
        if path:
            parents.extend([path, path/"Adaptive OCR"])
    for raw in (extra, env.get("ADAPTIVE_OCR_HOME")):
        path = local_path(raw)
        if path:
            yield path if (path/"state").is_dir() else path/"local-data"
    seen = set()
    found = []
    for parent in parents:
        if parent in seen or parent.parent == parent:
            continue
        seen.add(parent)
        try:
            for child in islice(parent.glob("Adaptive-OCR-*"), 40):
                folder = child/"local-data"
                if folder.is_dir() and folder.resolve() != data:
                    settings = folder/"settings.json"
                    stamp = settings.stat().st_mtime if settings.is_file() else 0
                    found.append((stamp, child.name, folder))
        except (OSError, RuntimeError):
            continue
    for _, _, folder in sorted(found, reverse=True):
        yield folder


def valid_reference(key, source, version):
    """Lightweight presence check. The worker verifies code and models before use."""
    if not isinstance(source, dict):
        return False
    kind = source.get("kind")
    if key in ("rapidocr","easyocr","umi"):
        from existing import valid_external
        return valid_external(key,source)
    if kind == "system":
        return key == "windows" and os.name == "nt"
    path = local_path(source.get("path"))
    if not path:
        return False
    if kind == "native":
        return (key == "native" and path.name.lower() == "tesseract.exe"
                and path.is_file() and bool(source.get("sha256")))
    if kind == "python":
        models = local_path(source.get("models"))
        return (key == "paddle" and path.name.lower() == "python.exe" and path.is_file()
                and bool(source.get("sha256")) and bool(models)
                and all((models/f).is_file() and (models/f).stat().st_size == spec["size"]
                        for f,spec in LOCK["models"]["paddle"].items()))
    if kind != "portable" or key not in (*VISION,"paddle","tess"):
        return False
    group = "vision" if key in VISION else key
    component = path/"packages"/(group+"-"+version)
    if not component.is_dir():
        return False
    if key == "tess":
        return (component/"node.exe").is_file() and (component/"node_modules/tesseract.js/package.json").is_file()
    if key in VISION and not (component/"llama.exe").is_file():
        return False
    if key == "paddle" and not (component/"paddleocr/__init__.py").is_file():
        return False
    models = local_path(source.get("models"))
    return bool(models) and all((models/file).is_file() and (models/file).stat().st_size == item["size"]
                                for file,item in LOCK["models"][key].items())


def scan(installation, root, version, extra=None):
    from setup_core import validate_settings
    candidates = {}
    preferences = None
    if windows_english():
        candidates["windows"] = dict(kind="system", path="Windows OCR · en-US")
    native = find_native(os.environ)
    if native:
        candidates["native"] = native
    from existing import python_roots, python_options, find_umi
    roots=list(python_roots(root,os.environ,extra))
    paddle = find_paddle(os.environ, installation.existing, roots)
    if paddle:
        candidates["paddle"] = paddle
    alternatives, missing = python_options(roots, os.environ)
    umi=find_umi(root,os.environ,extra)
    if umi:
        alternatives["umi"]=[umi]
    installation.alternatives=alternatives
    installation.incomplete=missing
    for key,options in alternatives.items():
        if options:
            candidates[key]=options[0]
    for data in data_roots(root, installation.data, os.environ, extra):
        try:
            if not (data/"state"/version).is_dir():
                continue
            for key in ("tess","paddle",*VISION):
                if key in candidates:
                    continue
                cfg = _record(data/"state"/version/(key+".json"))
                if cfg.get("version") != version or cfg.get("engine") != key:
                    continue
                source = cfg.get("source",dict(kind="portable", path=str(data), models=cfg.get("models")))
                # Do not inherit arbitrary executable paths from another app's
                # metadata. Native programs must be found on this machine.
                if isinstance(source, dict) and source.get("kind") == "portable" and valid_reference(key,source,version):
                    candidates[key] = source
            if preferences is None:
                saved = _record(data/"settings.json")
                try:
                    value = validate_settings(saved.get("mode"),saved.get("engines"),saved.get("autoRead"))
                    if all(k in candidates or installation.is_ready(k) for k in value["engines"]):
                        preferences = value
                except ValueError:
                    pass
        except (OSError, TypeError, ValueError):
            continue
    return candidates, preferences
