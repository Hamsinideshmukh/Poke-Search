"""Step 2 of the build plan: SigLIP-only search, the baseline every later idea must beat.

    python -m search.baseline "a round yellow pokemon"
    python -m search.baseline "a round yellow pokemon" --html     # also writes results.html to look at
"""
import argparse, html, json, os, sqlite3, time
from dataclasses import dataclass
from pathlib import Path
import numpy as np

INDEX = Path(__file__).resolve().parent.parent / "index"


@dataclass
class Hit:
    image_id: int
    score: float
    original_path: str


class Index:
    """The image side: vectors and file info, loaded once."""

    def __init__(self, folder: Path = INDEX):
        self.folder = folder
        manifest = json.loads((folder / "manifest.json").read_text())
        self.vectors = np.load(folder / "siglip.npy")
        db = sqlite3.connect(folder / "index.db")
        rows = db.execute("SELECT vector_row, image_id, original_path FROM images ORDER BY vector_row").fetchall()
        db.close()
        assert [r[0] for r in rows] == list(range(len(self.vectors))), "index.db and siglip.npy do not line up"
        assert len(rows) == manifest["images"], "manifest.json does not match the files"
        self.image_ids = np.array([r[1] for r in rows])
        self.paths = [r[2] for r in rows]
        self.siglip_model = manifest["siglip_model"]

    def thumb(self, image_id: int) -> Path:
        return self.folder / "thumbs" / f"{image_id}.jpg"


def search(index: Index, query_vector: np.ndarray, k: int = 20) -> list[Hit]:
    """Cosine similarity: both sides are unit vectors, so it is one matrix product (under 1 ms here)."""
    scores = index.vectors @ query_vector
    top = np.argpartition(-scores, min(k, len(scores) - 1))[:k]
    top = top[np.argsort(-scores[top])]
    return [Hit(int(index.image_ids[r]), float(scores[r]), index.paths[r]) for r in top]


def write_html(index: Index, query: str, hits: list[Hit], path: Path) -> None:
    # Relative to the page, so it works both over http.server and opened directly (browsers block file:// from http).
    thumbs = Path(os.path.relpath(index.folder / "thumbs", path.parent)).as_posix()
    cards = "".join(
        f'<figure><img src="{html.escape(thumbs)}/{h.image_id}.jpg"><figcaption>#{n} '
        f'image {h.image_id}<br>{h.score:.3f}</figcaption></figure>' for n, h in enumerate(hits, 1))
    path.write_text(f"""<!doctype html><meta charset="utf-8"><title>{html.escape(query)}</title>
<style>body{{font-family:sans-serif}} figure{{display:inline-block;width:170px;margin:6px;text-align:center}}
img{{width:160px;height:160px;object-fit:contain;border:1px solid #ddd}}</style>
<h2>{html.escape(query)}</h2>{cards}""", encoding="utf-8")


if __name__ == "__main__":
    p = argparse.ArgumentParser()
    p.add_argument("query")
    p.add_argument("-k", type=int, default=20)
    p.add_argument("--html", action="store_true", help="write results.html with the thumbnails")
    a = p.parse_args()

    from models.embedder import Embedder               # imported here so the search code needs no torch
    started = time.time()
    index = Index()
    embedder = Embedder(index.siglip_model)
    print(f"loaded in {time.time() - started:.1f} s")

    started = time.time()
    hits = search(index, embedder.text(a.query), a.k)
    print(f"searched in {(time.time() - started) * 1000:.0f} ms\n")
    for n, h in enumerate(hits, 1):
        print(f"{n:3}  image {h.image_id:5}  score {h.score:.3f}  {h.original_path}")
    if a.html:
        out = Path("results.html").resolve()
        write_html(index, a.query, hits, out)
        print(f"\nopen {out}")
