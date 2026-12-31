"""Read local installation metadata only. Discovery never imports a candidate."""
from itertools import islice
import json
import os
from pathlib import Path
import re
import subprocess

from assets import digest
from discovery import local_path

REUSE = ("rapidocr", "easyocr", "umi")
EASY_MODELS = {"zh_sim_g2.pth":["ch_sim","en"],"english_g2.pth":["en"],
               "zh_tra_g1.pth":["ch_tra","en"]}
RAPID_MODELS = [
    ("PP-OCRv6_det_small.onnx","PP-OCRv6_rec_small.onnx"),
    ("PP-OCRv6_det_medium.onnx","PP-OCRv6_rec_medium.onnx"),
    *((f"ch_PP-OCRv{v}_det_{size}.onnx", f"{lang}_PP-OCRv{v}_rec_{size}.onnx")
      for v in (5,4) for size in ("mobile","server") for lang in ("ch","en")),
    ("ch_PP-OCRv4_det_infer.onnx","ch_PP-OCRv4_rec_infer.onnx")]
CLASSIFIERS=("ch_ppocr_mobile_v2.0_cls_mobile.onnx","ch_ppocr_mobile_v2.0_cls_infer.onnx")


def _children(parent, pattern="*"):
    try:
        return sorted(islice(parent.glob(pattern),48))
    except (OSError,RuntimeError,ValueError):
        return []


def _small(path):
    try:
        if path.is_file() and path.stat().st_size<=256*1024:
            return path.read_text(encoding="utf-8-sig",errors="replace")
    except (OSError,ValueError):
        pass
    return ""


def _registry_python():
    if os.name!="nt":
        return
    import winreg
    for hive in (winreg.HKEY_CURRENT_USER,winreg.HKEY_LOCAL_MACHINE):
        try:
            with winreg.OpenKey(hive,r"Software\Python\PythonCore") as key:
                for i in range(min(24,winreg.QueryInfoKey(key)[0])):
                    try:
                        with winreg.OpenKey(key,winreg.EnumKey(key,i)+r"\InstallPath") as install:
                            yield winreg.QueryValueEx(install,None)[0]
                    except OSError:
                        continue
        except OSError:
            continue


def python_roots(root, env, extra=None):
    """Windows venv/Conda, common local roots and bounded adjacent engine folders."""
    home=local_path(env.get("USERPROFILE")) or Path.home()
    raw=[env.get("ADAPTIVE_OCR_PYTHON"),extra,env.get("VIRTUAL_ENV"),env.get("CONDA_PREFIX")]
    parent=local_path(extra)
    if parent:
        raw.extend([parent/".venv",parent/"venv",parent/"env"])
    raw.extend(part.strip('"') for part in env.get("PATH","").split(os.pathsep))
    raw.extend(_registry_python())
    raw.extend(_small(home/".conda/environments.txt").splitlines()[:48])
    raw.extend((home/"anaconda3",home/"miniconda3",home/"miniforge3"))
    folders=[home/".virtualenvs",home/".venvs",home/"anaconda3/envs",home/"miniconda3/envs",home/"miniforge3/envs",
             home/"AppData/Local/Programs/Python"]
    folders.extend(p for p in map(local_path,env.get("CONDA_ENVS_PATH","").split(os.pathsep)) if p)
    for parent in folders:
        if parent.parent!=parent:
            raw.extend(_children(parent))
    for parent in list(root.parents)[:3]:
        if parent.parent==parent:
            continue
        raw.extend((parent/".venv",parent/"venv"))
        for folder in _children(parent/"engines"):
            raw.extend((folder,folder/"env",folder/".venv"))
    raw.extend([root/".venv",root/"venv"])
    seen=set()
    for value in raw:
        path=local_path(value)
        if not path:
            continue
        if path.name.lower()=="python.exe":
            path=path.parent
        if path.name.lower()=="scripts":
            path=path.parent
        if path in seen or path.parent==path or path.name.casefold()=="windowsapps":
            continue
        seen.add(path)
        try:
            if path.is_dir():
                yield path
        except (OSError,ValueError):
            continue


def _interpreter(prefix):
    cfg=_small(prefix/"pyvenv.cfg")
    exe=prefix/"Scripts/python.exe" if cfg else prefix/"python.exe"
    if not exe.is_file():
        return None
    version=re.search(r"(?im)^version(?:_info)?\s*=\s*3\.(\d+)",cfg)
    if version:
        if int(version[1]) < 9:
            return None
        return exe,"cp3"+version[1]
    for dll in _children(prefix,"python3*.dll"):
        tag=re.fullmatch(r"python(3\d{1,2})\.dll",dll.name,re.I)
        if tag:
            if int(tag[1][1:])<9:
                return None
            return exe,"cp"+tag[1]
    return exe,None


def python_libraries(roots):
    """Pair loose packages only with an interpreter matching their native ABI."""
    interpreters={}
    loose=[]
    for prefix in roots:
        runtime=_interpreter(prefix)
        if runtime:
            exe,tag=runtime
            if tag:
                interpreters.setdefault(tag,exe)
            yield exe,prefix/"Lib/site-packages",prefix
        packages=prefix if prefix.name.lower()=="packages" else prefix/"packages"
        if (packages/"rapidocr").is_dir() or (packages/"easyocr").is_dir() or (packages/"rapidocr_onnxruntime").is_dir():
            loose.append(packages)
    for lib in dict.fromkeys(loose):
        for wheel in _children(lib,"numpy-*.dist-info"):
            tag=re.search(r"(?m)^Tag:\s*(cp3\d+)-cp3\d+-win_amd64\s*$",_small(wheel/"WHEEL"))
            if tag and tag[1] in interpreters:
                yield interpreters[tag[1]],lib,lib.parent
                break


def _models(package, folder):
    if package=="easyocr":
        det="craft_mlt_25k.pth"
        for rec,langs in EASY_MODELS.items():
            if all((folder/name).is_file() for name in (det,rec)):
                yield {"det":det,"rec":rec},langs
        return
    for det,rec in RAPID_MODELS:
        if not (folder/det).is_file() or not (folder/rec).is_file():
            continue
        if package=="rapidocr_onnxruntime" and "_infer." not in det:
            continue
        for cls in CLASSIFIERS:
            if (folder/cls).is_file():
                yield {"det":det,"rec":rec,"cls":cls},[]
                break


def _entries(source):
    lib=local_path(source["library"])
    exe=local_path(source["path"])
    models=local_path(source["models"])
    package=source["package"]
    if not lib or not models or not exe or exe.name.lower()!="python.exe":
        raise ValueError("Invalid local reader path")
    if package not in ("rapidocr","rapidocr_onnxruntime","easyocr"):
        raise ValueError("Unsupported package")
    files=source["files"]
    if not any(files==names and source["languages"]==langs for names,langs in _models(package,models)):
        raise ValueError("Incomplete OCR model set")
    return [exe,lib/package/"__init__.py",*(models/files[k] for k in sorted(files))]


def stamp(source):
    return [[p.stat().st_size,p.stat().st_mtime_ns] for p in _entries(source)]


def hashes(source):
    return [digest(p) for p in _entries(source)]


def valid_external(key,source):
    if key=="umi":
        port=source.get("port")
        return (source.get("kind")=="umi-service" and type(port) is int and 1<=port<=65535
                and source.get("path")==f"http://127.0.0.1:{port}/api/ocr")
    try:
        if source.get("kind")!="external-python" or key not in ("rapidocr","easyocr"):
            return False
        if (source["package"]=="easyocr") != (key=="easyocr"):
            return False
        required=("numpy","cv2","torch","torchvision") if key=="easyocr" else ("numpy","cv2","onnxruntime")
        if not all((Path(source["library"])/k/"__init__.py").is_file() for k in required):
            return False
        return source["stamp"]==stamp(source)
    except (KeyError,ValueError,OSError,TypeError,RuntimeError):
        return False


def python_options(roots, env):
    options={"rapidocr":[],"easyocr":[]}
    missing=set()
    home=local_path(env.get("USERPROFILE")) or Path.home()
    for exe,lib,prefix in python_libraries(roots):
        for package in ("rapidocr","rapidocr_onnxruntime","easyocr"):
            if not (lib/package/"__init__.py").is_file():
                continue
            key="easyocr" if package=="easyocr" else "rapidocr"
            missing.add(key)
            required=("numpy","cv2","torch","torchvision") if key=="easyocr" else ("numpy","cv2","onnxruntime")
            if not all((lib/k/"__init__.py").is_file() for k in required):
                continue
            if key=="easyocr":
                folder=local_path(env.get("EASYOCR_MODULE_PATH") or env.get("MODULE_PATH")) or home/".EasyOCR"
                model_dirs=[local_path(env.get("EASYOCR_MODEL_DIR")),folder/"model",folder,prefix/"models"]
            else:
                model_dirs=[local_path(env.get("RAPIDOCR_MODEL_DIR")),lib/package/"models",prefix/"models"]
            for models in dict.fromkeys(model_dirs):
                if not models or not models.is_dir():
                    continue
                for files,langs in _models(package,models):
                    source=dict(kind="external-python",path=str(exe),library=str(lib),
                                package=package,models=str(models),files=files,languages=langs)
                    try:
                        source["stamp"]=stamp(source)
                        if any(size<=0 for size,_ in source["stamp"]):
                            continue
                        source["sha256"]=digest(exe)
                    except (OSError,ValueError):
                        continue
                    if source not in options[key]:
                        options[key].append(source)
    return options,sorted(k for k in missing if not options[k])


def umi_source(port, location=None):
    src=dict(kind="umi-service",port=port,path=f"http://127.0.0.1:{port}/api/ocr")
    if not valid_external("umi",src):
        raise ValueError("Invalid Umi-OCR port / 端口无效")
    if location:
        src["location"]=str(location)
    return src


def running_umi():
    """Ask Windows only for the path of a running Umi-OCR, without invoking the app."""
    if os.name!="nt":
        return None
    shell=Path(os.environ["SystemRoot"])/"System32/WindowsPowerShell/v1.0/powershell.exe"
    command=("[Console]::OutputEncoding=[Text.UTF8Encoding]::new($false);"
             "Get-Process -Name 'Umi-OCR' -ErrorAction SilentlyContinue | "
             "Select-Object -First 1 -ExpandProperty Path")
    try:
        result=subprocess.run([str(shell),"-NoProfile","-NonInteractive","-Command",command],
                              capture_output=True,timeout=4,creationflags=subprocess.CREATE_NO_WINDOW)
        path=local_path(result.stdout.decode("utf8").strip())
        if path and path.name.casefold()=="umi-ocr.exe":
            return path.parent
    except (OSError,ValueError,subprocess.TimeoutExpired):
        pass
    return None


def find_umi(root,env,extra=None):
    """Read a local install hint or settings without starting Umi-OCR or probing ports."""
    port=env.get("UMI_OCR_PORT","")
    if port.isdecimal() and len(port)<=5 and 0<int(port)<=65535:
        return umi_source(int(port))
    folders=[local_path(extra),local_path(env.get("UMI_OCR_HOME")),root.parent/"Umi-OCR"]
    folders.extend(local_path(part.strip('"')) for part in env.get("PATH","").split(os.pathsep))
    home=local_path(env.get("USERPROFILE")) or Path.home()
    for parent in [root.parent,home/"Desktop",home/"Downloads",home/"AppData/Local/Programs",
                   local_path(env.get("ProgramFiles")),local_path(env.get("LOCALAPPDATA"))]:
        if parent and parent.parent!=parent:
            folders.extend(_children(parent,"Umi-OCR*"))
    for directory in dict.fromkeys(folders):
        if not directory:
            continue
        if directory.name.lower()=="umi-ocr.exe":
            directory=directory.parent
        settings=directory/"UmiOCR-data/.settings"
        pre=directory/"UmiOCR-data/.pre_settings"
        if not (directory/"Umi-OCR.exe").is_file() and not settings.is_file() and not pre.is_file():
            continue
        # Umi-OCR v2.1.5 starts its HTTP listener from this JSON file.
        # The INI setting can lag behind the port actually chosen at startup.
        if pre.is_file():
            try:
                port=json.loads(_small(pre))["server_port"]
                if type(port) is int and 1<=port<=65535:
                    return umi_source(port,directory)
            except (ValueError,KeyError,TypeError,RecursionError):
                pass
        content=_small(settings)
        match=re.search(r"(?im)^\s*(?:http|server|httpserver)[.\\/_-]*port\s*=\s*(\d{1,5})\s*$",content)
        if not match:
            match=re.search(r"(?im)^\[(?:http|server|httpserver)\]\s*\n(?:[^\[\n][^\n]*\n)*?\s*port\s*=\s*(\d{1,5})\s*$",content)
        selected=int(match[1]) if match else 1224
        if 1<=selected<=65535:
            return umi_source(selected,directory)
    return None
