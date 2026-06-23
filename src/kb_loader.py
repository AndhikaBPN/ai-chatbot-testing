from pathlib import Path
import faiss
import numpy as np

_KB_DIR = Path(__file__).parent.parent / "data" / "kb"
_CHUNK_SIZE = 500


class KBLoader:
    def __init__(self):
        self.chunks: list[str] = []
        self.index: faiss.IndexFlatIP | None = None
        self._load()

    def _load(self) -> None:
        raw_chunks = []
        for md_file in sorted(_KB_DIR.glob("*.md")):
            text = md_file.read_text(encoding="utf-8")
            raw_chunks.extend(_split(text, _CHUNK_SIZE))
        if not raw_chunks:
            return
        self.chunks = raw_chunks
        embeddings = _hash_embed(raw_chunks)
        dim = embeddings.shape[1]
        self.index = faiss.IndexFlatIP(dim)
        self.index.add(embeddings)

    def retrieve(self, query: str, k: int = 3) -> str:
        if not self.index or not self.chunks:
            return ""
        q_emb = _hash_embed([query])
        _, indices = self.index.search(q_emb, min(k, len(self.chunks)))
        results = [self.chunks[i] for i in indices[0] if i < len(self.chunks)]
        return "\n\n---\n\n".join(results)


def _split(text: str, size: int) -> list[str]:
    words = text.split()
    return [" ".join(words[i : i + size]) for i in range(0, len(words), size)]


def _hash_embed(texts: list[str]) -> np.ndarray:
    """Character n-gram hash embedding. Good enough for KB retrieval over small docs."""
    dim = 256
    vecs = []
    for t in texts:
        v = np.zeros(dim, dtype=np.float32)
        for ch in t:
            v[ord(ch) % dim] += 1.0
        norm = np.linalg.norm(v)
        if norm > 0:
            v /= norm
        vecs.append(v)
    return np.array(vecs, dtype=np.float32)
