"""Pinned assets for the portable Windows build. No system-wide package manager."""
import hashlib
import json
import os
from pathlib import Path
import shutil
import subprocess
import tarfile
import tempfile
import time
from urllib.parse import urlparse
import urllib.request
import zipfile

HERE = Path(__file__).resolve().parent
LOCK = json.loads((HERE / "downloads.json").read_bytes())
BASE = ("numpy", "pillow", "opencv-contrib-python")
VISION = ("glm", "qwen", "vl")
HOSTS = {"files.pythonhosted.org", "huggingface.co", "registry.npmjs.org", "nodejs.org"}


def digest(path, algo="sha256"):
    result = hashlib.new(algo)
    with path.open("rb") as f:
        for block in iter(lambda: f.read(1024*1024), b""):
            result.update(block)
    return result.hexdigest()


class Cancelled(Exception):
    pass


def identity(spec):
    for key in ("sha256", "sha512"):
        if key in spec:
            return key, spec[key]
    raise ValueError("Missing package checksum")


def matches(path, spec):
    algo, expected = identity(spec)
    return (path.is_file() and not path.is_symlink() and
            ("size" not in spec or path.stat().st_size == spec["size"]) and
            digest(path, algo) == expected)


def tree_digest(root):
    """Fingerprint regular files and their relative paths before reusing code."""
    result = hashlib.sha256()
    for folder, dirs, files in os.walk(root, onerror=_raise_walk_error):
        for name in dirs + files:
            p = Path(folder)/name
            if p.is_symlink() or getattr(p, "is_junction", lambda: False)():
                raise ValueError("Unexpected link in OCR runtime")
        dirs.sort()
        for name in sorted(files):
            p = Path(folder)/name
            if not p.is_file():
                raise ValueError("Expected a regular runtime file")
            result.update(p.relative_to(root).as_posix().encode("utf8")+b"\0")
            result.update(bytes.fromhex(digest(p)))
    return result.hexdigest()


def _raise_walk_error(exc):
    raise exc


class HTTPSOnly(urllib.request.HTTPRedirectHandler):
    def redirect_request(self, req, fp, code, msg, headers, newurl):
        if urlparse(newurl).scheme != "https":
            raise ValueError("An asset redirect did not use HTTPS")
        return super().redirect_request(req, fp, code, msg, headers, newurl)


def transfer(spec, target, progress, stop):
    """Stage into a unique temporary file. Publish only after a complete verification."""
    url = spec["url"]
    if urlparse(url).scheme != "https" or urlparse(url).hostname not in HOSTS:
        raise ValueError("Unexpected distribution host")
    algo, expected = identity(spec)
    if stop():
        raise Cancelled
    if matches(target, spec):
        return target
    target.parent.mkdir(exist_ok=True, parents=True)
    for attempt in range(3):
        tmp = None
        try:
            # One alternative download route for transient hub/CDN failures.
            # The expected digest is always the same, regardless of route.
            source = url
            if attempt == 1 and urlparse(url).hostname == "huggingface.co" and "/resolve/" in url and "?" not in url:
                source += "?download=true"
            req = urllib.request.Request(source, headers={"User-Agent":"AdaptiveOCR-Setup/1.0"})
            with urllib.request.build_opener(HTTPSOnly).open(req, timeout=60) as r:
                total = int(spec.get("size") or r.headers.get("Content-Length") or 0)
                if total and shutil.disk_usage(target.parent).free < total + 32*1024**2:
                    raise ValueError("Insufficient disk space")
                h = hashlib.new(algo)
                got = 0
                with tempfile.NamedTemporaryFile(dir=target.parent, delete=False, suffix=".part") as f:
                    tmp = Path(f.name)
                    while True:
                        if stop():
                            raise Cancelled
                        block = r.read(1024*512)
                        if not block:
                            break
                        f.write(block)
                        h.update(block)
                        got += len(block)
                        progress(got, total)
            if (total and got != total) or h.hexdigest() != expected:
                raise ValueError("Wrong size or checksum: " + url.rsplit("/",1)[-1])
            if stop():
                raise Cancelled
            tmp.replace(target)
            return target
        except OSError as exc:
            if stop():
                raise Cancelled from exc
            if attempt == 2:
                raise OSError(f"{url.rsplit('/',1)[-1]}: {exc}. Retry to reuse verified files.") from exc
            time.sleep(1+attempt)
        finally:
            if tmp:
                tmp.unlink(missing_ok=True)


def cached(cache, spec, progress, stop):
    return transfer(spec, cache / identity(spec)[1], progress, stop)


def trusted_binary(executable, publishers):
    """Verify Authenticode with Windows before starting a downloaded runtime."""
    ps = Path(os.environ["SystemRoot"]) / "System32/WindowsPowerShell/v1.0/powershell.exe"
    code = (r'Import-Module "$PSHOME\Modules\Microsoft.PowerShell.Security\Microsoft.PowerShell.Security.psd1" -ErrorAction Stop; '
            "$s=Get-AuthenticodeSignature -LiteralPath $env:OCR_SIGNED_PATH; "
            "if ($s.Status -ne 'Valid'){exit 12}; $s.SignerCertificate.Subject")
    check = subprocess.run([str(ps), "-NoProfile", "-NonInteractive", "-Command", code],
                           env=dict(os.environ, OCR_SIGNED_PATH=str(executable)), capture_output=True,
                           timeout=60, creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0))
    subject = check.stdout.decode("utf-8","replace").strip()
    if check.returncode or not any(subject.startswith("CN="+name+",") for name in publishers):
        raise ValueError("The runtime signature or publisher could not be verified. Keep Windows protection on.")
    return subject


def safe_child(root, filename):
    parts = filename.replace("\\","/").split("/")
    if any(not s or s in (".","..") or ":" in s or s.rstrip(". ")!=s for s in parts):
        raise ValueError("Unsafe archive member")
    dest = root.joinpath(*parts)
    if root.resolve() not in dest.resolve().parents:
        raise ValueError("Archive entry left its installation folder")
    return dest


def unpack_wheel(archive, root):
    """Vendor locked wheel libraries. Do not install entry scripts or run build hooks."""
    with zipfile.ZipFile(archive) as package:
        for entry in package.infolist():
            if entry.is_dir():
                continue
            name = entry.filename
            parts = name.split("/")
            if parts[0].endswith(".data"):
                if parts[1] not in ("platlib", "purelib"):
                    continue
                name = "/".join(parts[2:])
            dest = safe_child(root, name)
            dest.parent.mkdir(parents=True, exist_ok=True)
            with package.open(entry) as source, dest.open("wb") as out:
                shutil.copyfileobj(source, out)


def unpack_npm(archive, root):
    """Extract regular files only. No npm install hooks or external links."""
    with tarfile.open(archive, "r:gz") as package:
        for entry in package:
            if entry.isdir():
                continue
            if not entry.isfile() or not entry.name.startswith("package/"):
                raise ValueError("Unexpected npm archive entry")
            dest = safe_child(root, entry.name[8:])
            dest.parent.mkdir(parents=True, exist_ok=True)
            with package.extractfile(entry) as source, dest.open("wb") as out:
                shutil.copyfileobj(source, out)
