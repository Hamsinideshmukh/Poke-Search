# <img src="docs/pokeball.png" alt="" height="30"> PokéSearch

Describe a Pokémon in plain words. Find it among 7,241 unlabelled images.

[How it works](#how-it-works) · [Engineering notes](#engineering-notes) · [Demo](#demo) · [Evaluation](#evaluation) · [Run it](#run-it) · [API](#api)

PokéSearch is a search engine for an image collection that has no labels. The [Kaggle Pokémon dataset](https://www.kaggle.com/datasets/djilax/pkmn-image-dataset) is 7,241 pictures with file names like `Pkmn_img1002.JPG`: no species, no colours, no tags. You type what you remember, such as *a round yellow pokemon* or *a blue turtle*, and the app finds the pictures that fit.

A free **System One** vision-language model ([Valen-Decision-1.5](https://huggingface.co/Valen-Team)) does the classification. It labels every image once, offline, and reads every query at search time. **SigLIP 2** adds overall visual similarity. One FastAPI process serves the API and a React page.

## The idea

A model can't name a Pokémon it was never told about, but it can describe one. So instead of guessing names, System One answers the same **22 questions** about every image: main and second colour, what it looks like, its element, and 18 yes/no traits such as *round body*, *wings* or *shell*.

At search time the same model answers the same 22 questions about the query. Search then becomes a comparison of two sets of answers, in one shared vocabulary, rather than a match between free text and pixels.

## How it works

<img src="docs/architecture.png" alt="Architecture: offline, Valen 2B and SigLIP 2 build an index from the images; online, each query passes a guardrail, is read by Valen 0.8B and SigLIP 2, scored against the index, and merged by rank fusion" width="100%">

<br>

**1. Build the index, once.** A Kaggle notebook cleans the images (exact duplicates dropped, transparency flattened, resized to 384 px). SigLIP 2 turns every image into a 768-number vector. Valen 2B then answers the 22 questions for every image, split into two shards that run on the two GPUs at once. Labelling writes each finished image straight to disk, so a stopped run picks up where it left off. The output is a small `index/` folder: a SQLite database of answers, a NumPy matrix of vectors and thumbnails.

**2. Check the query.** A guardrail cleans the text before any model, cache or log sees it.

**3. Read the query two ways.** Valen 0.8B answers the 22 questions about the query, and only confident answers count. A small word reader answers them too and wins where the two disagree, which keeps negations like *without wings* exact. In parallel, SigLIP 2 encodes the query into the same space as the images.

**4. Score and merge.** Every image gets two scores: how well its answers match the query's, and how close its vector is to the query's. The two rankings are merged by position, and near-identical pictures are folded into one result (*+3 similar*). Each result carries its reasons, which the page shows as bars.

## Engineering notes

- **One vocabulary for images and queries.** Both are asked the same 22 questions, so search compares answers with answers instead of text with pixels.
- **Probabilities, not labels.** Every answer is stored with its probability. Images are scored by mean log-probability with a floor, so a single wrong answer lowers an image but can't bury it.
- **Rank fusion, not score blending.** The two rankings are merged with reciprocal rank fusion (k = 60), which uses positions only, so there are no weights to tune.
- **Vectorised scoring.** Answers are loaded from SQLite into NumPy matrices at startup. Ranking all 7,241 images takes a few matrix products, about 0.2 s at p95.
- **Concurrency.** Model calls run one at a time behind an async lock. Identical queries in flight share one result, and an LRU cache answers repeats in about 15 ms.
- **Input guardrail.** Each query is normalised, has secrets and personal data redacted, and is checked for prompt injection before it reaches the model. The rules are a YAML policy, versioned by hash, logged with every decision and covered by tests.
- **API contract.** A typed OpenAPI schema, strict parameter validation, integer-only image IDs, one error format with request IDs, per-client rate limiting and a strict Content-Security-Policy.
- **Evaluation without labels.** DINOv2 links each image to a species, and attribute queries are graded against public Pokédex data.

## Demo

▶ **[Watch the demo](DRIVE_LINK_HERE)**
<!-- Replace DRIVE_LINK_HERE with the Google Drive link to the demo video. -->

## Evaluation

| System | Precision@10, attribute queries | Hand-written queries passed |
| --- | :---: | :---: |
| SigLIP 2 only | 20.3% | 14 / 20 |
| System One labels only | 30.1% | 15 / 20 |
| **SigLIP 2 + System One** | 27.1% | **16 / 20** |

The two models cover each other. System One is the stronger judge of plain attributes, and SigLIP carries the queries the 22 questions can't express. Together they pass the most hand-written queries, which include typos (*a yelow electric mouse*), shouting (*PIKACHU!!*) and negation (*yellow pokemon without wings*). For the assignment's example, *a round yellow pokemon*, only the combination brings Pikachu into the top 10.

## Run it

The app needs `index/`: the System One answers, the SigLIP vectors and the thumbnails (about 180 MB). It is too large for git, so it is published as a release file instead. Download it and unzip it into `index/`:

```bash
curl -LO https://github.com/Hamsinideshmukh/Poke-Search/releases/latest/download/pokesearch_index.zip
unzip pokesearch_index.zip -d index
```

To build it yourself, run [`notebooks/kaggle_build_index_v3.ipynb`](notebooks/kaggle_build_index_v3.ipynb) on a free Kaggle GPU.

**With Docker.** The first start downloads SigLIP 2 and Valen (about 3.5 GB) into a volume.

```bash
docker compose up --build
# open http://localhost:8000
```

**Without Docker.** Python 3.12+ and Node 20+.

```bash
python -m venv .venv && . .venv/bin/activate
pip install -r requirements.txt --extra-index-url https://download.pytorch.org/whl/cpu
cd web && npm install && npm run build && cd ..
uvicorn api.main:app --port 8000 --no-access-log
# open http://localhost:8000
```

For frontend work, also run `cd web && npm run dev` and open http://localhost:5173; Vite forwards API calls to port 8000. Set `POKESEARCH_FAST=1` to skip System One on queries, which helps on slow machines.

## API

Interactive docs are served at `/v1/docs`.

| Endpoint | Returns |
| --- | --- |
| `GET /v1/search?q=…&limit=20` | Ranked results, what System One understood, per-result reasons, the guardrail decision and timings |
| `GET /v1/images/{id}` | The image thumbnail |
| `GET /v1/images/{id}/labels` | System One's answers to all 22 questions for one image |
| `GET /readyz` · `GET /healthz` | Readiness (models, warm-up, versions) and liveness |

## Tests

```bash
python -m pytest -q tests     # 53 tests, about 10 s, no model download needed
```

The suite covers search quality, caching, parameter limits, image-ID safety, the rate limit, every guardrail rule with its probes, and System One being slow or busy (using a fake model), including two identical searches sharing one reading.

<details>
<summary><b>Project layout</b></summary>

```
api/          FastAPI service: routes, middleware, guardrail, search service, settings
search/       ranking: word reader, soft match, rank fusion, duplicate folding
models/       SigLIP 2 text encoder and the System One query reader
eval/         Pokédex-based evaluation and the DINOv2 species linker
tests/        API and guardrail tests
web/          React 19 + TypeScript + Vite + Tailwind page
notebooks/    Kaggle notebook that builds index/
docs/         the architecture diagram
```

</details>

## Built with

Python · FastAPI · NumPy · SQLite · PyTorch · Hugging Face Transformers · React · TypeScript · Vite · Tailwind CSS · Docker

Models: [Valen-Decision-1.5](https://huggingface.co/Valen-Team) (System One, 2B for images, 0.8B for queries) · [SigLIP 2](https://huggingface.co/google/siglip2-base-patch16-384) · [DINOv2](https://huggingface.co/facebook/dinov2-small) (evaluation only). Images from the [Kaggle Pokémon image dataset](https://www.kaggle.com/datasets/djilax/pkmn-image-dataset). Pokédex data from [PokéAPI](https://github.com/PokeAPI/pokeapi).

## Acknowledgements

This project stands on open work. Thanks to the Valen team for releasing [Valen-Decision-1.5](https://huggingface.co/Valen-Team), the System 1 model behind every label. The ranking follows Cormack, Clarke and Büttcher's [reciprocal rank fusion](https://dl.acm.org/doi/10.1145/1571941.1572114) (SIGIR 2009). The evaluation would not exist without the community-maintained [PokéAPI](https://github.com/PokeAPI/pokeapi) data, and the images come from the [Kaggle Pokémon image dataset](https://www.kaggle.com/datasets/djilax/pkmn-image-dataset).

<br>

<p align="center"><sub>Built by <a href="https://github.com/Hamsinideshmukh">Hamsini Deshmukh</a></sub></p>
