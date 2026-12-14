"""
STAGE 1 — Document loading.

Reads every .md and .txt file in the data/ folder.
"""

from dataclasses import dataclass
from pathlib import Path

SUPPORTED_EXTENSIONS = {".md", ".txt"}


@dataclass
class Document:
    source: str   # file name, used later to cite sources
    text: str     # the full text of the file


def load_documents(data_dir: Path) -> list[Document]:
    files = sorted(p for p in Path(data_dir).iterdir() if p.suffix.lower() in SUPPORTED_EXTENSIONS)
    if not files:
        raise FileNotFoundError(f"No .md or .txt files found in {data_dir}")
    return [Document(source=p.name, text=p.read_text(encoding="utf-8")) for p in files]
