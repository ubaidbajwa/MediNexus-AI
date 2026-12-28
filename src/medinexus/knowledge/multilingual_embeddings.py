"""Optional local inference for a pinned multilingual E5 CPU export."""

from hashlib import file_digest
from importlib import import_module
from pathlib import Path
from threading import Lock

_MODEL_SHA256 = "ca456c06b3a9505ddfd9131408916dd79290368331e7d76bb621f1cba6bc8665"
_INT8_SHA256 = "dd476dd0c2514e9b9be83aeb3853fac0763e0bdf4a71645407587d77c48a2d88"
_TOKENIZER_SHA256 = "0b44a9d7b51c3c62626640cda0e2c2f70fdacdc25bbbd68038369d14ebdf4c39"


def _verified_file(directory: Path, name: str, size: int, sha256: str) -> Path:
    path = directory / name
    if path.stat().st_size != size:
        raise ValueError(f"Unexpected embedding artifact size for {name}.")
    with path.open("rb") as stream:
        if file_digest(stream, "sha256").hexdigest() != sha256:
            raise ValueError(f"Unexpected embedding artifact hash for {name}.")
    return path


class MultilingualEmbeddings:
    """Encode queries and passages with local-only, bounded CPU inference."""

    def __init__(self, directory: Path, *, int8: bool = False) -> None:
        size, digest = (
            (118_346_824, _INT8_SHA256) if int8 else (470_268_510, _MODEL_SHA256)
        )
        model = _verified_file(directory, "model.onnx", size, digest)
        tokenizer = _verified_file(
            directory, "tokenizer.json", 17_082_730, _TOKENIZER_SHA256
        )
        self._np = import_module("numpy")
        runtime = import_module("onnxruntime")
        tokenizer_module = import_module("tokenizers")
        self._tokenizer = tokenizer_module.Tokenizer.from_file(str(tokenizer)).compile()
        padding_symbol = "<pad>"
        padding_id = self._tokenizer.token_to_id(padding_symbol)
        if padding_id is None:
            raise ValueError("Embedding tokenizer is missing its padding symbol.")
        self._padding = tokenizer_module.Padding(
            pad_id=padding_id, pad_token=padding_symbol
        )
        self._truncation = tokenizer_module.Truncation(max_length=128)
        options = runtime.SessionOptions()
        options.intra_op_num_threads = 2
        options.inter_op_num_threads = 1
        self._session = runtime.InferenceSession(
            str(model), sess_options=options, providers=["CPUExecutionProvider"]
        )
        self._inputs = {entry.name for entry in self._session.get_inputs()}
        self._lock = Lock()

    def scores(self, question: str, passages: tuple[str, ...]) -> tuple[float, ...]:
        if not passages or len(passages) > 32:
            return ()
        texts = [f"query: {question}", *(f"passage: {text}" for text in passages)]
        with self._lock:
            encodings = self._tokenizer.encode_batch(
                texts, padding=self._padding, truncation=self._truncation
            )
            attention = self._np.asarray(
                [item.attention_mask for item in encodings], dtype=self._np.int64
            )
            feeds = {
                "input_ids": self._np.asarray(
                    [item.ids for item in encodings], dtype=self._np.int64
                ),
                "attention_mask": attention,
            }
            if "token_type_ids" in self._inputs:
                feeds["token_type_ids"] = self._np.zeros_like(attention)
            hidden = self._session.run(["last_hidden_state"], feeds)[0]
            if hidden.shape != (*attention.shape, 384):
                return ()
            mask = attention[..., None]
            pooled = (hidden * mask).sum(axis=1) / mask.sum(axis=1)
            norms = self._np.linalg.norm(pooled, axis=1, keepdims=True)
            if not self._np.isfinite(norms).all() or self._np.any(norms == 0):
                return ()
            vectors = pooled / norms
            return tuple(float(value) for value in vectors[1:] @ vectors[0])
