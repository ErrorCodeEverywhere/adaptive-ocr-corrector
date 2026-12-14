"""Optional offline English predictor with length-normalized WordPiece checks."""
from pathlib import Path
from hashlib import sha256

REVISION = "5d73105e39e322b779ff7a8fcd11530fa579165b"
FILES = {"tokenizer.json":"d241a60d5e8f04cc1b2b3e9ef7a4921b27bf526d9f6050ab90f9267a1f9e5c66",
         "model_quantized.onnx":"52ff4db0aaa896d9af790a1464373a77923dcd27d0479859f429598c888d8b09"}


class MaskedEnglish:
    """Predict from a blank, then score the actual spelling and nearby alternatives."""
    def __init__(self, directory):
        import numpy as np
        import onnxruntime as ort
        from tokenizers import Tokenizer
        root = Path(directory)
        for name, expected in FILES.items():
            if sha256((root/name).read_bytes()).hexdigest() != expected:
                raise ValueError(f"Unexpected {name}. Expected revision {REVISION}")
        self.np = np
        opts = ort.SessionOptions()
        opts.intra_op_num_threads = 3
        opts.inter_op_num_threads = 1
        self.session = ort.InferenceSession(str(root/"model_quantized.onnx"), opts,
                                            providers=["CPUExecutionProvider"])
        self.tokenizer = Tokenizer.from_file(str(root/"tokenizer.json"))
        self.tokenizer.no_padding()
        self.tokenizer.no_truncation()
        self.mask = self.tokenizer.token_to_id("[MASK]")
        self.known = frozenset(self.tokenizer.get_vocab())
        self.passes = 0

    def _context(self, left, right):
        def encode(words):
            return self.tokenizer.encode(" ".join(words), add_special_tokens=False).ids
        before, after = encode(left[-24:])[-36:], encode(right[:24])[:36]
        if self.mask in before or self.mask in after:
            return None
        return ([self.tokenizer.token_to_id("[CLS]"), *before],
                [*after, self.tokenizer.token_to_id("[SEP]")])

    def _weights(self, sequences, positions):
        np = self.np
        ids = np.array(sequences, dtype=np.int64)
        self.passes += 1
        scores = self.session.run(None, {"input_ids": ids, "attention_mask": np.ones_like(ids)})[0]
        scores = scores[np.arange(len(positions)), positions]
        weights = np.exp(scores - scores.max(axis=1, keepdims=True))
        return weights / weights.sum(axis=1, keepdims=True)

    def predict(self, left, right):
        context = self._context(left, right)
        if not context:
            return []
        before, after = context
        weights = self._weights([before + [self.mask] + after], [len(before)])[0]
        top = self.np.argpartition(-weights, 63)[:64]
        ordered = top[self.np.argsort(-weights[top])]
        return [(self.tokenizer.id_to_token(int(i)), float(weights[i])) for i in ordered]

    def score_whole(self, left, word, right):
        """Mask the entire word so adjacent pieces cannot disclose the answer."""
        context = self._context(left, right)
        ids = self.tokenizer.encode(word, add_special_tokens=False).ids
        if (not context or not 1 <= len(ids) <= 6 or self.mask in ids
                or self.tokenizer.token_to_id("[UNK]") in ids):
            return None
        before, after = context
        # One model pass for the whole span, irrespective of piece count.
        np = self.np
        inputs = np.array([before + [self.mask] * len(ids) + after], dtype=np.int64)
        self.passes += 1
        logits = self.session.run(None, {"input_ids":inputs, "attention_mask":np.ones_like(inputs)})[0]
        scores = logits[0, len(before):len(before)+len(ids)]
        weights = np.exp(scores - scores.max(axis=1, keepdims=True))
        probs = weights[np.arange(len(ids)), ids] / weights.sum(axis=1)
        return float(np.exp(np.log(probs.clip(1e-30)).mean()))

    def score_word(self, left, word, right):
        """Mask each piece in turn, average log scores, return a relative score."""
        context = self._context(left, right)
        ids = self.tokenizer.encode(word, add_special_tokens=False).ids
        if (not context or not 1 <= len(ids) <= 6 or self.mask in ids
                or self.tokenizer.token_to_id("[UNK]") in ids):
            return None
        before, after = context
        sequences = [before + ids[:i] + [self.mask] + ids[i+1:] + after
                     for i in range(len(ids))]
        weights = self._weights(sequences, [len(before)+i for i in range(len(ids))])
        probs = weights[self.np.arange(len(ids)), ids]
        return float(self.np.exp(self.np.log(probs.clip(1e-30)).mean()))
