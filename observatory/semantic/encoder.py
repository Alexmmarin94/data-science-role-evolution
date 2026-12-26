"""Small pinned sentence encoder. Only model downloads require networking."""

import hashlib
import ssl
import urllib.request
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from tempfile import NamedTemporaryFile

import numpy as np
import onnxruntime as ort
from tokenizers import Tokenizer

REVISION = "1110a243fdf4706b3f48f1d95db1a4f5529b4d41"
BASE = (
    f"https://huggingface.co/sentence-transformers/all-MiniLM-L6-v2/resolve/{REVISION}/"
)
FILES = {
    "tokenizer.json": (
        "tokenizer.json",
        "be50c3628f2bf5bb5e3a7f17b1f74611b2561a3a27eeab05e5aa30f411572037",
    ),
    "model.onnx": (
        "onnx/model_quint8_avx2.onnx",
        "b941bf19f1f1283680f449fa6a7336bb5600bdcd5f84d10ddc5cd72218a0fd21",
    ),
}


def asset(root, name):
    path = root / name
    source, expected = FILES[name]
    if path.exists():
        with path.open("rb") as f:
            if hashlib.file_digest(f, "sha256").hexdigest() != expected:
                raise ValueError(f"Checksum mismatch: {path}")
        return path
    root.mkdir(exist_ok=True, parents=True)
    with urllib.request.urlopen(
        BASE + source, timeout=100, context=ssl.create_default_context()
    ) as req:
        payload = req.read()
    if hashlib.sha256(payload).hexdigest() != expected:
        raise ValueError(f"Unexpected download for {name}")
    with NamedTemporaryFile(dir=root, delete=False) as tmp:
        tmp.write(payload)
    Path(tmp.name).replace(path)
    return path


class Encoder:
    def __init__(self, root=Path("data/minilm")):
        self.tokenizer = Tokenizer.from_file(str(asset(root, "tokenizer.json")))
        self.tokenizer.no_padding()
        self.tokenizer.enable_truncation(max_length=128)
        ort.disable_telemetry_events()
        opts = ort.SessionOptions()
        opts.intra_op_num_threads = 1
        opts.inter_op_num_threads = 1
        self.session = ort.InferenceSession(
            str(asset(root, "model.onnx")), opts, providers=["CPUExecutionProvider"]
        )

    def encode(self, text):
        # One unpadded sentence per call keeps quantization independent of peers.
        ids = np.asarray([self.tokenizer.encode(text).ids], dtype=np.int64)
        states = self.session.run(
            None,
            {
                "input_ids": ids,
                "attention_mask": np.ones_like(ids),
                "token_type_ids": np.zeros_like(ids),
            },
        )[0]
        vector = states[0].mean(axis=0)
        return vector / np.linalg.norm(vector)

    def batch(self, texts):
        with ThreadPoolExecutor(max_workers=3) as pool:
            return np.stack(list(pool.map(self.encode, texts)))
