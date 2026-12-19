"""Isolated bridge to an explicitly verified local Python OCR environment."""
import base64
import contextlib
from dataclasses import asdict
import json
import os
from pathlib import Path
import sys
import tempfile


def offline(event, args):
    if event in ("socket.connect","socket.getaddrinfo","socket.sendto","socket.gethostbyname"):
        raise PermissionError("External OCR adapter is offline")


def create(source, temporary):
    package=source["package"]
    folder=Path(source["models"])
    paths={k:str(folder/name) for k,name in source["files"].items()}
    if not all(Path(file).is_file() for file in paths.values()):
        raise ValueError("Missing local OCR weights")
    if package=="easyocr":
        import easyocr
        return easyocr.Reader(source["languages"],gpu=False,download_enabled=False,
                              model_storage_directory=str(folder),user_network_directory=str(temporary),
                              verbose=False)
    if package=="rapidocr_onnxruntime":
        from rapidocr_onnxruntime import RapidOCR
        return RapidOCR(det_model_path=paths["det"],cls_model_path=paths["cls"],
                        rec_model_path=paths["rec"])
    if package!="rapidocr":
        raise ValueError("Unexpected OCR package")
    from rapidocr import RapidOCR
    params={stage.title()+".model_path":path for stage,path in paths.items()}
    params.update({"Global.log_level":"error","Global.model_root_dir":str(folder),
                   "EngineConfig.onnxruntime.intra_op_num_threads":2,
                   "EngineConfig.onnxruntime.inter_op_num_threads":1})
    return RapidOCR(params=params)


def serve(source):
    sys.addaudithook(offline)
    os.environ.update(HF_HUB_OFFLINE="1",TRANSFORMERS_OFFLINE="1",TORCH_FORCE_WEIGHTS_ONLY_LOAD="1")
    sys.path[:0]=[str(Path(__file__).resolve().parents[1]/"skills/ocr-context-corrector/scripts"),
                   source["library"]]
    import cv2
    import numpy as np
    from adaptive_ocr.external import ExistingReader
    with tempfile.TemporaryDirectory() as tmp:
        key="easyocr" if source["package"]=="easyocr" else "rapidocr"
        backend=ExistingReader(key,create(source,tmp))
        for line in sys.stdin.buffer:
            raw=base64.b64decode(line.strip(),validate=True)
            image=cv2.imdecode(np.frombuffer(raw,np.uint8),cv2.IMREAD_COLOR)
            if image is None or image.shape[0]*image.shape[1]>16_000_000:
                raise ValueError("Invalid image")
            words=[asdict(word) for word in backend.read_lines(image)]
            print(json.dumps(words,ensure_ascii=True),file=sys.__stdout__,flush=True)


if __name__=="__main__":
    with contextlib.redirect_stdout(sys.stderr):
        serve(json.loads(sys.argv[1]))
