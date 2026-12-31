"""Run the existing PaddleOCR environment in isolation. No package installation."""
from pathlib import Path
import base64
import contextlib
from dataclasses import asdict
import json
import sys


def serve(models):
    sys.path.insert(0, str(Path(__file__).resolve().parents[1]/"skills/ocr-context-corrector/scripts"))
    import cv2
    import numpy as np
    from adaptive_ocr import OCR
    from adaptive_ocr.paddle_layout import paddle_lines
    from adaptive_ocr.paddle_retry import recognize

    with OCR.from_local(models/"PP-OCRv5_mobile_det", models/"en_PP-OCRv5_mobile_rec",
                        mode="direct", enable_mkldnn=False) as reader:
        for line in sys.stdin.buffer:
            single = line.startswith(b"line:")
            raw = base64.b64decode((line[5:] if single else line).strip(), validate=True)
            frame = cv2.imdecode(np.frombuffer(raw, np.uint8), cv2.IMREAD_COLOR)
            if frame is None or frame.shape[0]*frame.shape[1] > 16_000_000:
                raise ValueError("Invalid input image")
            if single:
                payload = [recognize(reader, frame)]
            else:
                result, = reader.engine.predict(input=frame)
                payload = [asdict(word) for word in paddle_lines(result)]
            print(json.dumps(payload, ensure_ascii=True), file=sys.__stdout__, flush=True)


if __name__ == "__main__":
    with contextlib.redirect_stdout(sys.stderr):
        serve(Path(sys.argv[1]))
