"""Grading only: link dataset images to Pokemon species, so search can be scored without hand labels.

Each image is matched to the official PokeAPI artwork of all 1,025 species with DINOv2, an image-only
model. A different model from SigLIP is used so SigLIP does not grade itself. Only confident matches
are marked confident (similarity >= 0.80 and a clear gap to the second-best species); the rest keep
their best guess, used only to check whether a named species appears at all.

    python -m eval.link_species          # writes eval/data/species_links.csv (about 10 min on a CPU)
"""
import csv, sqlite3, urllib.request
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
import numpy as np, torch
from PIL import Image
from transformers import AutoImageProcessor, AutoModel

HERE = Path(__file__).resolve().parent
DATA, INDEX = HERE / "data", HERE.parent / "index"
ART = "https://raw.githubusercontent.com/PokeAPI/sprites/master/sprites/pokemon/other/official-artwork/{}.png"
CSV = "https://raw.githubusercontent.com/PokeAPI/pokeapi/master/data/v2/csv/{}"
SPECIES, MIN_SIM, MIN_GAP = 1025, 0.80, 0.03


def download():
    (DATA / "art").mkdir(parents=True, exist_ok=True)
    def get(url, path):
        if not path.exists() or not path.stat().st_size:
            urllib.request.urlretrieve(url, path)
    jobs = [(ART.format(i), DATA / "art" / f"{i}.png") for i in range(1, SPECIES + 1)]
    jobs += [(CSV.format(f), DATA / f) for f in ("pokemon_species.csv", "pokemon_types.csv", "types.csv",
                                                  "pokemon_colors.csv", "pokemon_shapes.csv")]
    with ThreadPoolExecutor(16) as pool:
        list(pool.map(lambda j: get(*j), jobs))


def on_white(path):
    image = Image.open(path).convert("RGBA")
    image = Image.alpha_composite(Image.new("RGBA", image.size, "white"), image).convert("RGB")
    image.thumbnail((256, 256))
    return image


def embed(paths, processor, model):
    vectors = []
    for start in range(0, len(paths), 32):
        inputs = processor(images=[on_white(p) for p in paths[start:start + 32]], return_tensors="pt")
        with torch.inference_mode():
            h = model(**inputs).last_hidden_state
        vectors.append(torch.nn.functional.normalize(torch.cat([h[:, 0], h[:, 1:].mean(1)], 1), dim=-1).numpy())
        if start % 1600 == 0:
            print(f"  {start}/{len(paths)}", flush=True)
    return np.concatenate(vectors)


if __name__ == "__main__":
    download()
    processor = AutoImageProcessor.from_pretrained("facebook/dinov2-small")
    model = AutoModel.from_pretrained("facebook/dinov2-small").eval()
    print("artwork"); art = embed([DATA / "art" / f"{i}.png" for i in range(1, SPECIES + 1)], processor, model)
    ids = [r[0] for r in sqlite3.connect(INDEX / "index.db").execute("SELECT image_id FROM images ORDER BY vector_row")]
    print("dataset"); images = embed([INDEX / "thumbs" / f"{i}.jpg" for i in ids], processor, model)
    sims = images @ art.T
    order = np.argsort(-sims, axis=1)[:, :2]
    rows = np.arange(len(ids))
    best, second = sims[rows, order[:, 0]], sims[rows, order[:, 1]]
    keep = (best >= MIN_SIM) & (best - second >= MIN_GAP)
    with open(DATA / "species_links.csv", "w", newline="") as f:
        w = csv.writer(f)
        w.writerow(["image_id", "species_id", "similarity", "gap", "confident"])
        for r in rows:
            w.writerow([ids[r], int(order[r, 0]) + 1, round(float(best[r]), 3), round(float(best[r] - second[r]), 3),
                        int(keep[r])])
    print(f"linked {int(keep.sum())} of {len(ids)} images to {len(set(order[keep, 0]))} species")
