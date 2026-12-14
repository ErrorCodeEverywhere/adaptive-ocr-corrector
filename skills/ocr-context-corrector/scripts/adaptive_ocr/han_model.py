"""Optional offline Chinese character ranking using a pinned ONNX graph."""
from hashlib import sha256
from pathlib import Path

REVISION = "18b8e1c8e40928dbaa1f7e7f49a4c64c94f6785b"
FILES = {
    "model_quantized.onnx": "918f5023c235d9667f543c81fe00f6a324c5c41b8c5e335db2ce7ed6e249b739",
    "tokenizer.json": "48cea5d44424912a6fd1ea647bf4fe50b55ab8b1e5879c3275f80e339e8fae26",
}


class ChineseBert:
    """Score one masked Han character at a time. Scores are not OCR probabilities."""

    def __init__(self, directory):
        root = Path(directory)
        for name, expected in FILES.items():
            digest = sha256()
            with (root/name).open("rb") as stream:
                for chunk in iter(lambda: stream.read(1024 * 1024), b""):
                    digest.update(chunk)
            if digest.hexdigest() != expected:
                raise ValueError(f"Unexpected {name}. Check bert-base-chinese {REVISION}")
        import numpy as np
        import onnxruntime as ort
        from tokenizers import Tokenizer
        self.np = np
        self.tokens = Tokenizer.from_file(str(root/"tokenizer.json"))
        options = ort.SessionOptions()
        options.intra_op_num_threads = 3
        options.inter_op_num_threads = 1
        self.session = ort.InferenceSession(str(root/"model_quantized.onnx"), options,
                                            providers=["CPUExecutionProvider"])
        self.mask = self.tokens.token_to_id("[MASK]")

    def predict_char(self, left, raw, right):
        np = self.np
        def encode(text):
            return self.tokens.encode(text, add_special_tokens=False).ids
        prefix, suffix = encode(left[-16:]), encode(right[:16])
        if self.mask in prefix or self.mask in suffix:
            return None
        ids = np.array([[self.tokens.token_to_id("[CLS]"), *prefix, self.mask,
                         *suffix, self.tokens.token_to_id("[SEP]")]], dtype=np.int64)
        scores = self.session.run(None, {"input_ids": ids, "attention_mask": np.ones_like(ids),
                                         "token_type_ids": np.zeros_like(ids)})[0][0, 1+len(prefix)]
        weights = np.exp(scores - scores.max())
        weights /= weights.sum()
        winner = int(weights.argmax())
        original = self.tokens.token_to_id(raw)
        return (self.tokens.id_to_token(winner), float(weights[winner]),
                float(weights[original]) if original is not None else None)
