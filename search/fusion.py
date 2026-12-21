"""Step 6 of the build plan: System One labels + SigLIP, merged by rank.
The images were labelled offline by System One (Valen); the query is read by search/query_reader.py.

    python -m search.fusion "a round yellow pokemon" --html
    python -m search.fusion "a round yellow pokemon" --understood '{"main_colour": "yellow", "round_body": "wants"}'
        (the second form states the reading directly, for quick tests)
"""
import argparse, json, sqlite3, time
from dataclasses import dataclass, field
from pathlib import Path
import numpy as np, yaml

from search.baseline import INDEX, Index, write_html

FLOOR = 0.05       # one model mistake can't bury an image completely
RRF_K = 60         # standard reciprocal rank fusion constant
SAME_IMAGE = 0.85  # SigLIP image similarity above which results are folded together (tested: groups
                   # are mostly one species, and Pikachu moves from #24 to #10 for "a round yellow pokemon")


class Labels:
    """System One answers for every image, as one matrix per question (rows = vector rows)."""

    def __init__(self, index: Index, questions_file: Path):
        config = yaml.safe_load(Path(questions_file).read_text(encoding="utf-8"))
        self.options = {name: list(q["options"]) for name, q in config["choice"].items()}
        self.traits = list(config["yes_no"])
        row = {int(i): r for r, i in enumerate(index.image_ids)}
        self.p = {name: np.zeros((len(row), len(opts)), np.float32) for name, opts in self.options.items()}
        self.p |= {name: np.zeros(len(row), np.float32) for name in self.traits}
        db = sqlite3.connect(index.folder / "index.db")
        for image_id, question, option, p in db.execute("SELECT image_id, question, option, p FROM answers"):
            if question in self.options:
                self.p[question][row[image_id], self.options[question].index(option)] = p
            elif question in self.p:
                self.p[question][row[image_id]] = p
        db.close()


@dataclass
class Understood:
    """What the query asks for: per question, the wanted options and their weights."""
    choices: dict[str, dict[str, float]] = field(default_factory=dict)
    traits: dict[str, float] = field(default_factory=dict)      # 1.0 = wants, 0.0 = avoids
    readable: dict[str, str] = field(default_factory=dict)

    def summary(self) -> dict:
        return self.readable


def understand(answers: dict[str, dict[str, float]], labels: Labels) -> Understood:
    """Turn the query reader's answers into what the soft match needs."""
    u = Understood()
    for q, weights in answers.items():
        if "wants" in weights:
            u.traits[q] = weights["wants"]
            u.readable[q] = "wants" if weights["wants"] >= 0.5 else "avoids"
        else:
            u.choices[q] = weights
            missing = [o for o in labels.options[q] if o not in weights and o not in ("none", "other", "unclear")]
            u.readable[q] = next(iter(weights)) if len(weights) == 1 else "not " + ", ".join(missing)
    return u


def from_reading(reading: dict[str, str], labels: Labels) -> Understood:
    """Build an Understood by hand, e.g. {"main_colour": "yellow", "round_body": "wants"}."""
    return understand({q: {"wants": 1.0 if v == "wants" else 0.0} if v in ("wants", "avoids") else {v: 1.0}
                       for q, v in reading.items()}, labels)


def soft_match(u: Understood, labels: Labels) -> np.ndarray | None:
    """Per image: the average log of how well it matches each mentioned attribute. None if nothing mentioned."""
    parts = []
    for q, wanted in u.choices.items():
        weights = np.array([wanted.get(o, 0.0) for o in labels.options[q]], np.float32)
        parts.append(labels.p[q] @ weights)
    for q, w in u.traits.items():
        p = labels.p[q]
        parts.append(w * p + (1 - w) * (1 - p))
    if not parts:
        return None
    return np.mean([np.log(np.maximum(m, FLOOR)) for m in parts], axis=0)


def ranks(scores: np.ndarray) -> np.ndarray:
    """Rank of every image, 1 = best."""
    r = np.empty(len(scores), np.int64)
    r[np.argsort(-scores, kind="stable")] = np.arange(1, len(scores) + 1)
    return r


def fuse(siglip_scores: np.ndarray, match_scores: np.ndarray | None) -> np.ndarray:
    """Reciprocal rank fusion: positions only, so the two scales never need comparing."""
    fused = 1.0 / (RRF_K + ranks(siglip_scores))
    if match_scores is not None:
        fused = fused + 1.0 / (RRF_K + ranks(match_scores))
    return fused


@dataclass
class Result:
    image_id: int
    score: float
    ranks: dict
    why: dict
    similar: list = field(default_factory=list)


def top_results(index: Index, labels: Labels, u: Understood, siglip_scores, match_scores, k=20) -> list[Result]:
    fused = fuse(siglip_scores, match_scores)
    s_rank, m_rank = ranks(siglip_scores), ranks(match_scores) if match_scores is not None else None
    results, kept_rows = [], []
    for r in np.argsort(-fused):
        twin = next((n for n, kr in enumerate(kept_rows) if index.vectors[r] @ index.vectors[kr] > SAME_IMAGE), None)
        if twin is not None:                                   # nearly the same picture: fold it under the first
            results[twin].similar.append(int(index.image_ids[r]))
            continue
        why = {f"{q}={u.readable.get(q, max(w, key=w.get))}": round(float(labels.p[q][r] @ np.array([w.get(o, 0) for o in labels.options[q]])), 2)
               for q, w in u.choices.items()}
        why |= {q if w >= 0.5 else f"no {q}": round(float(labels.p[q][r] if w >= 0.5 else 1 - labels.p[q][r]), 2)
                for q, w in u.traits.items()}
        results.append(Result(int(index.image_ids[r]), float(fused[r]),
                              {"siglip": int(s_rank[r])} | ({"system_one": int(m_rank[r])} if m_rank is not None else {}), why))
        kept_rows.append(r)
        if len(results) == k:
            break
    return results


if __name__ == "__main__":
    p = argparse.ArgumentParser()
    p.add_argument("query")
    p.add_argument("-k", type=int, default=20)
    p.add_argument("--html", action="store_true")
    p.add_argument("--understood", help="JSON reading to use instead of reading the query")
    a = p.parse_args()

    from models.embedder import Embedder
    started = time.time()
    index = Index()
    questions_file = INDEX / "questions.yaml"
    labels = Labels(index, questions_file)
    embedder = Embedder(index.siglip_model)
    reader = None
    if not a.understood:                               # a stated reading needs no query reader
        from search.query_reader import QueryReader
        reader = QueryReader(questions_file)
    print(f"loaded in {time.time() - started:.1f} s")

    took = {}
    t = time.time()
    siglip_scores = index.vectors @ embedder.text(a.query)
    t2 = time.time(); took["siglip"] = t2 - t
    u = from_reading(json.loads(a.understood), labels) if a.understood else understand(reader.read(a.query), labels)
    t3 = time.time(); took["read_query"] = t3 - t2
    match_scores = soft_match(u, labels)
    results = top_results(index, labels, u, siglip_scores, match_scores, a.k)
    took["ranking"] = time.time() - t3

    print("understood as:", u.summary() or "nothing; SigLIP ranks alone")
    print("took (ms):", {k: round(v * 1000) for k, v in took.items()}, "\n")
    for n, r in enumerate(results, 1):
        more = f"  (+{len(r.similar)} similar)" if r.similar else ""
        print(f"{n:3}  image {r.image_id:5}  ranks {r.ranks}  {r.why}{more}")
    if a.html:
        from search.baseline import Hit
        out = INDEX.parent / "results.html"
        write_html(index, a.query, [Hit(r.image_id, r.score, "") for r in results], out)
        print(f"\nsee the pictures: python -m http.server 8000  then open http://localhost:8000/results.html")
