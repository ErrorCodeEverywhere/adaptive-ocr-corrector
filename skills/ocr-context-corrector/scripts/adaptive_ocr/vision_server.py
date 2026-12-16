"""Optional lifecycle for a trusted local llama-server and a pair of GGUF files."""
from contextlib import contextmanager
from http.client import HTTPConnection, HTTPException
from pathlib import Path
import os
import secrets
import socket
import subprocess
import time


WEIGHTS = {
    "glm-ocr": ("GLM-OCR-Q8_0.gguf", "mmproj-GLM-OCR-Q8_0.gguf"),
    "qwen3-vl": ("Qwen3-VL-2B-Instruct-Q8_0.gguf", "mmproj-Qwen3-VL-2B-Instruct-Q8_0.gguf"),
    "paddleocr-vl": ("PaddleOCR-VL-1.8-GGUF.gguf", "PaddleOCR-VL-1.8-GGUF-mmproj.gguf"),
}


SERVER_NAMES = ("llama-server", "llama-server.exe", "llama.exe")


def _launch_prefix(exe):
    """The official single-file Windows client exposes the server as a subcommand."""
    if exe.name.lower() == "llama.exe":
        return [str(exe), "serve"]
    return [str(exe)]


def _files(engine, server, model_dir):
    if engine not in WEIGHTS:
        raise ValueError("Unknown local vision profile")
    exe = Path(server).resolve()
    directory = Path(model_dir).resolve()
    if not exe.is_file() or exe.name.lower() not in SERVER_NAMES:
        raise ValueError("Supply a trusted llama-server or llama.exe path")
    pair = [directory / name for name in WEIGHTS[engine]]
    for f in pair:
        if not f.is_file():
            raise ValueError(f"Missing local file {f.name}")
        with f.open("rb") as stream:
            if stream.read(4) != b"GGUF":
                raise ValueError(f"Invalid GGUF header in {f.name}")
    return exe, pair[0], pair[1]


def _ready(port, key):
    conn = HTTPConnection("127.0.0.1", port=port, timeout=2)
    try:
        conn.request("GET", "/health", headers={"Authorization": "Bearer " + key})
        return conn.getresponse().status == 200
    except (HTTPException, OSError):
        return False
    finally:
        conn.close()


@contextmanager
def managed_ocr(cls, engine, *, server, model_dir, mode, timeout, max_tokens):
    """Start a private local worker and always stop the process we created."""
    exe, model, projector = _files(engine, server, model_dir)
    with socket.socket() as s:
        s.bind(("127.0.0.1", 0))
        port = s.getsockname()[1]
    key = secrets.token_hex(32)
    reader = cls.vision(engine, port=port, api_key=key, mode=mode, timeout=timeout,
                        max_tokens=max_tokens)
    env = {k: v for k, v in os.environ.items() if not k.upper().startswith("LLAMA_")}
    env["LLAMA_API_KEY"] = key
    command = [*_launch_prefix(exe), "-m", str(model), "--mmproj", str(projector),
               "--alias", engine, "--host", "127.0.0.1", "--port", str(port),
               "--offline", "--no-webui", "--parallel", "1", "--no-warmup",
               "--ctx-size", str(max(4096, max_tokens + 2048)), "--reasoning", "off"]
    proc = subprocess.Popen(command, cwd=exe.parent, env=env, stdin=subprocess.DEVNULL,
                            stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
                            creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0))
    try:
        deadline = time.monotonic() + timeout
        while proc.poll() is None:
            if _ready(port, key) and proc.poll() is None:
                with reader:
                    yield reader
                return
            if time.monotonic() >= deadline:
                raise RuntimeError("Local model startup timed out")
            time.sleep(.2)
        if proc.returncode & 0xffffffff == 0xc0e90002:
            raise RuntimeError("Windows blocked a runtime component. Check its publisher "
                               "and use a verified, signed llama.exe with --server. "
                               "Keep Windows protection enabled.")
        raise RuntimeError(f"{exe.name} exited during startup ({proc.returncode}). "
                           "Check the server version, GGUF pair and available memory.")
    finally:
        if proc.poll() is None:
            proc.terminate()
            try:
                proc.wait(timeout=10)
            except subprocess.TimeoutExpired:
                proc.kill()
                proc.wait()
