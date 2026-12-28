"""Download pinned model artifacts during the opt-in Preview build."""

from hashlib import sha256
from pathlib import Path
from urllib.request import urlopen

_ORIGIN = "https://huggingface.co/intfloat/multilingual-e5-small/resolve/"
_REVISION = "614241f622f53c4eeff9890bdc4f31cfecc418b3"
_ARTIFACTS = (
    (
        "onnx/model_qint8_avx512_vnni.onnx",
        "model.onnx",
        118_346_824,
        "dd476dd0c2514e9b9be83aeb3853fac0763e0bdf4a71645407587d77c48a2d88",
    ),
    (
        "tokenizer.json",
        "tokenizer.json",
        17_082_730,
        "0b44a9d7b51c3c62626640cda0e2c2f70fdacdc25bbbd68038369d14ebdf4c39",
    ),
)


def main() -> None:
    directory = (
        Path(__file__).resolve().parents[2] / "src" / "medinexus" / "_preview_e5"
    )
    directory.mkdir(exist_ok=True)
    for source, filename, size, expected in _ARTIFACTS:
        url = f"{_ORIGIN}{_REVISION}/{source}"
        temporary = directory / (filename + ".partial")
        digest = sha256()
        written = 0
        try:
            # The only download URLs are immutable, publisher-pinned HTTPS artifacts.
            with urlopen(url, timeout=30) as response, temporary.open("wb") as output:  # noqa: S310
                if not response.geturl().startswith("https://"):
                    raise ValueError("Invalid embedding artifact transport.")
                while block := response.read(1024 * 1024):
                    written += len(block)
                    if written > size:
                        raise ValueError("Embedding artifact exceeds its pinned size.")
                    digest.update(block)
                    output.write(block)
            if written != size or digest.hexdigest() != expected:
                raise ValueError("Embedding artifact failed integrity checks.")
            temporary.replace(directory / filename)
        finally:
            temporary.unlink(missing_ok=True)


if __name__ == "__main__":
    main()
