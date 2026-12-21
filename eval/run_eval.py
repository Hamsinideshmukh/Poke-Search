"""Scores the search engine against Pokedex facts, with no hand labels.

    python -m eval.run_eval                 # SigLIP only, System One labels only, both together
    python -m eval.run_eval --with-valen    # also System One 0.8B reading every query (about 8 s each)

Grading uses eval/data/species_links.csv (made by eval.link_species with DINOv2, not SigLIP).
Precision uses confident links only; an unlinked image in the top 10 is skipped, not counted wrong.
Named queries check every image's best-guess species, because one right Pokemon is enough there.
"""
import argparse, csv, time
from collections import defaultdict
from pathlib import Path
import numpy as np

from search.baseline import INDEX, Index
from search.fusion import Labels, understand, soft_match, top_results
from search.query_reader import QueryReader

DATA = Path(__file__).resolve().parent / "data"
K = 10
SHAPES = {"ball": "round", "quadruped": "four-legged", "wings": "with wings", "squiggle": "long thin",
          "tentacles": "with tentacles"}
# Hand-written queries with the species that should appear in the top 10 (Pokedex numbers).
NAMED = {
    "a round yellow pokemon": [25],
    "a yellow electric mouse": [25, 26, 172],
    "a blue turtle": [7, 8, 9],
    "a fire dog": [58, 59, 228, 229],
    "a pink round fairy": [35, 36, 39, 40, 174, 173],
    "a green dinosaur with a plant bulb": [1, 2, 3],
    "an orange fire lizard": [4, 5, 6],
    "a purple ghost": [92, 93, 94],
    "a yellow duck": [54],
    "a blue water fish": [129, 118, 119, 349, 350],
    "a pink egg-shaped pokemon": [113, 242, 440],
    "a white snow fox": [37, 38],                    # Alolan Vulpix and Ninetales share these numbers
    # harder wording
    "a yelow electric mouse": [25, 26, 172],         # typo
    "PIKACHU!!": [25],                               # capitals and punctuation
    "a small green turtle": [387, 388, 389],
    "a scary black dog": [228, 229, 261, 262],
    "a purple bat": [41, 42, 169],
    "a pink jellyfish": [592, 593],
}
# Negation: none of the judged top-10 Pokemon may have the excluded fact.
NEGATION = {
    "yellow pokemon without wings": ("shape", {"wings", "bug-wings"}),
    "a pokemon that is not red": ("colour", {"red"}),
}


def read_csv(name):
    with open(DATA / name, newline="", encoding="utf-8") as f:
        return list(csv.DictReader(f))


def pokedex():
    colours = {r["id"]: r["identifier"] for r in read_csv("pokemon_colors.csv")}
    shapes = {r["id"]: r["identifier"] for r in read_csv("pokemon_shapes.csv")}
    types = {r["id"]: r["identifier"] for r in read_csv("types.csv")}
    species = {int(r["id"]): {"colour": colours.get(r["color_id"]), "shape": shapes.get(r["shape_id"]), "types": set()}
               for r in read_csv("pokemon_species.csv")}
    for r in read_csv("pokemon_types.csv"):             # default forms only (pokemon_id == species id)
        if int(r["pokemon_id"]) in species:
            species[int(r["pokemon_id"])]["types"].add(types[r["type_id"]])
    return species


def build_queries(species, linked_species):
    """Attribute queries: every species with those Pokedex facts is a correct answer."""
    groups = defaultdict(set)
    for s in linked_species:
        facts = species[s]
        for t in facts["types"]:
            groups[f"a {facts['colour']} {t} pokemon"].add(s)
        if facts["shape"] in SHAPES:
            groups[f"a {SHAPES[facts['shape']]} {facts['colour']} pokemon"].add(s)
    return {q: s for q, s in sorted(groups.items()) if len(s) >= 3}


def main():
    p = argparse.ArgumentParser()
    p.add_argument("--with-valen", action="store_true")
    a = p.parse_args()

    from models.embedder import Embedder
    index = Index()
    questions = INDEX / "questions.yaml"
    labels, reader, embedder = Labels(index, questions), QueryReader(questions), Embedder(index.siglip_model)
    valen = None
    if a.with_valen:
        from models.system_one_reader import SystemOne
        valen = SystemOne(questions)

    rows = read_csv("species_links.csv")
    link = {int(r["image_id"]): int(r["species_id"]) for r in rows if r["confident"] == "1"}
    guess = {int(r["image_id"]): int(r["species_id"]) for r in rows}
    species = pokedex()
    attribute_queries = build_queries(species, set(link.values()))
    print(f"{len(link)} images linked to {len(set(link.values()))} species; "
          f"{len(attribute_queries)} attribute queries, {len(NAMED) + len(NEGATION)} hand-written queries\n")

    systems = ["SigLIP only", "System One labels only", "SigLIP + System One (words)"]
    if valen:
        systems.append("SigLIP + System One (0.8B reads query)")
    score = {s: defaultdict(list) for s in systems}

    def run(system, query):
        started = time.time()
        siglip = index.vectors @ embedder.text(query)
        answers = reader.read(query)
        if system.endswith("reads query)"):
            answers = valen.confident(query) | answers
        u = understand(answers, labels)
        match = soft_match(u, labels)
        if system == "SigLIP only" or match is None:
            results = top_results(index, labels, u, siglip, None, K)
        elif system == "System One labels only":
            results = top_results(index, labels, u, match, None, K)
        else:
            results = top_results(index, labels, u, siglip, match, K)
        return results, time.time() - started

    for system in systems:
        for query, correct in attribute_queries.items():
            results, took = run(system, query)
            judged = [link[r.image_id] for r in results if r.image_id in link]
            if judged:
                score[system]["precision"].append(np.mean([s in correct for s in judged]))
            score[system]["ms"].append(took * 1000)
        for query, targets in NAMED.items():
            results, took = run(system, query)
            shown = {guess.get(i) for r in results for i in [r.image_id, *r.similar]}
            score[system]["named"].append(bool(shown & set(targets)))
            score[system]["ms"].append(took * 1000)
            if query == "a round yellow pokemon":
                spots = [n + 1 for n, r in enumerate(results) if any(guess.get(i) == 25 for i in [r.image_id, *r.similar])]
                score[system]["pikachu"] = spots[0] if spots else "not in top 10"
        for query, (fact, excluded) in NEGATION.items():
            results, took = run(system, query)
            judged = [species[link[r.image_id]] for r in results if r.image_id in link]
            score[system]["named"].append(bool(judged) and not any(s[fact] in excluded for s in judged))
            score[system]["ms"].append(took * 1000)
        print(f"done: {system}", flush=True)

    print(f"\n| System | Precision@10, attribute queries | Hand-written queries passed | Pikachu for 'a round yellow pokemon' | p95 time |")
    print("| --- | --- | --- | --- | --- |")
    for system in systems:
        s = score[system]
        print(f"| {system} | {np.mean(s['precision']):.1%} | {sum(s['named'])}/{len(NAMED) + len(NEGATION)} | {s['pikachu']} "
              f"| {np.percentile(s['ms'], 95) / 1000:.2f} s |")


if __name__ == "__main__":
    main()
