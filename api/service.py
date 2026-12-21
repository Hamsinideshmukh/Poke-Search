"""SearchService: loads the index and models once, and answers searches.

All scoring stays in the existing search/ package (fusion_s1: System One on both sides, fused with
SigLIP). This file adds what a server needs around it: one System One reading at a time, timeouts
that fall back to the word reader, caches for the two expensive query encodings, and a warm-up.
"""
import asyncio, hashlib, json, logging, time
from collections import OrderedDict
from dataclasses import dataclass
from typing import Awaitable, Callable

import numpy as np

from api import settings
from api.guardrails import Verdict
from search.baseline import Index
from search.fusion_s1 import Labels, soft_match, top_results, understand
from search.query_reader import QueryReader

log = logging.getLogger("pokesearch")


def by_question(why: dict[str, float]) -> dict[str, float]:
    """fusion_s1's reason keys ("main_colour=yellow", "round_body", "no wings") -> {question: score}."""
    return {key.split("=")[0].removeprefix("no "): score for key, score in why.items()}


def plain(question: str, value: str | None = None) -> str:
    """Words for a chip: ("main_colour", "yellow") -> "yellow", ("wings", "avoids") -> "no wings"."""
    if question in ("main_colour", "element"):
        return value
    if question == "second_colour":
        return f"+ {value}" if not value.startswith("not ") else value
    if question == "looks_like":
        return value if value.startswith("not ") else f"looks like a {value.replace('_', ' ')}"
    name = question.replace("_", " ")
    return f"no {name}" if value == "avoids" else name


class LRU(OrderedDict):
    def __init__(self, size: int):
        super().__init__()
        self.size = size

    def get(self, key):
        if key in self:
            self.move_to_end(key)
            return self[key]
        return None

    def put(self, key, value):
        self[key] = value
        self.move_to_end(key)
        while len(self) > self.size:
            self.popitem(last=False)


def cache_key(query: str) -> str:
    return " ".join(query.lower().split())


@dataclass
class Reading:
    answers: dict                      # {question: {option: weight}}, the soft match's input
    reader: str                        # system_one | words
    degraded_reason: str | None
    cached: bool


class SearchService:
    def __init__(self, use_system_one: bool = settings.USE_SYSTEM_ONE):
        started = time.time()
        folder = settings.INDEX_DIR
        self.manifest = json.loads((folder / "manifest.json").read_text())
        questions = folder / "questions.yaml"
        if hashlib.sha256(questions.read_bytes()).hexdigest() != self.manifest["questions_sha256"]:
            raise SystemExit("index/questions.yaml does not match the labels in index.db; rebuild the index")
        import yaml
        self.question_version = int(yaml.safe_load(questions.read_text())["version"])
        self.index = Index(folder)
        self.labels = Labels(self.index, questions)
        self.row_of = {int(i): r for r, i in enumerate(self.index.image_ids)}
        self.words = QueryReader(questions)

        from models.embedder import Embedder
        self.embedder = Embedder(self.index.siglip_model)
        self.vectors = LRU(settings.CACHE_SIZE)
        self.readings = LRU(settings.CACHE_SIZE)

        self.system_one, self.system_one_error = None, None
        if use_system_one:
            try:
                from models.system_one_reader import SystemOne
                self.system_one = SystemOne(questions)
            except Exception as error:     # e.g. missing torchvision, no memory: still serve, degraded
                self.system_one_error = f"{type(error).__name__}: {error}"
                log.warning("System One unavailable, every search will be degraded: %s", self.system_one_error)
        self.lock = asyncio.Lock()         # one System One reading at a time: it uses every CPU core
        self.in_flight: dict[str, asyncio.Future] = {}
        self.users_waiting = 0
        self.warm_up_state, self.warmed = ("off", 0)
        log.info(json.dumps({"event": "startup", "images": len(self.index.image_ids),
                             "label_version": self.manifest.get("label_version"),
                             "question_version": self.question_version,
                             "system_one": self.system_one is not None, "seconds": round(time.time() - started, 1)}))

    # ---- query side ------------------------------------------------------------------------------
    def is_cached(self, verdict: Verdict) -> bool:
        key = cache_key(verdict.query)
        reading_ready = (not self.system_one or not verdict.system_one_allowed or key in self.readings)
        return reading_ready and key in self.vectors

    async def siglip_vector(self, query: str) -> np.ndarray:
        key = cache_key(query)
        vector = self.vectors.get(key)
        if vector is None:
            vector = await asyncio.to_thread(self.embedder.text, query)
            self.vectors.put(key, vector)
        return vector

    async def read(self, verdict: Verdict, still_wanted: Callable[[], Awaitable[bool]] | None = None,
                   warm_up: bool = False) -> Reading:
        """System One reads the query; the word reader is the safety net and wins where both answer."""
        words = self.words.read(verdict.query)
        if not verdict.system_one_allowed:
            return Reading(words, "words", None, False)          # the guardrail kept this text from the model
        if self.system_one is None:
            return Reading(words, "words", "System One is not loaded", False)
        key = cache_key(verdict.query)
        deep = self.readings.get(key)
        if deep is not None:
            return Reading(deep | words, "system_one", None, True)
        job = self.in_flight.get(key)
        if job is None:                                           # nobody is reading this query yet
            if not warm_up:
                self.users_waiting += 1                           # warm-up steps aside while a user waits
            try:
                await asyncio.wait_for(self.lock.acquire(), settings.LOCK_WAIT_S)
            except TimeoutError:
                return Reading(words, "words", "System One was busy", False)
            finally:
                if not warm_up:
                    self.users_waiting -= 1
            if still_wanted and not await still_wanted():         # the user already searched again
                self.lock.release()
                return Reading(words, "words", "cancelled", False)
            deep = self.readings.get(key)                         # finished by someone else while we waited
            if deep is not None:
                self.lock.release()
                return Reading(deep | words, "system_one", None, True)
            job = self._start_reading(key, verdict.query)
        try:                                                      # same query twice at once: share one reading
            deep = await asyncio.wait_for(asyncio.shield(job), settings.READ_TIMEOUT_S)
        except TimeoutError:
            return Reading(words, "words", "System One was too slow", False)
        except Exception:
            return Reading(words, "words", "System One failed on this query", False)
        return Reading(deep | words, "system_one", None, False)

    def _start_reading(self, key: str, query: str) -> asyncio.Future:
        """Run one System One reading in a thread. The lock is held until the thread really ends."""
        started = time.perf_counter()
        job = asyncio.ensure_future(asyncio.to_thread(self.system_one.confident, query))
        self.in_flight[key] = job

        def finished(task: asyncio.Future):
            self.in_flight.pop(key, None)
            self.lock.release()                                   # only when the CPU is really free
            ms = round((time.perf_counter() - started) * 1000)
            if not task.cancelled() and task.exception() is None:
                self.readings.put(key, task.result())             # a slow reading still helps next time
                log.info(json.dumps({"event": "system_one_read", "ms": ms}))
            elif not task.cancelled():
                log.warning("System One failed on a query after %d ms: %r", ms, task.exception())
        job.add_done_callback(finished)
        return job

    # ---- search ----------------------------------------------------------------------------------
    async def search(self, verdict: Verdict, limit: int, still_wanted=None) -> dict:
        took, t0 = {}, time.perf_counter()
        was_cached = self.is_cached(verdict)
        vector = await self.siglip_vector(verdict.query)
        t1 = time.perf_counter(); took["siglip"] = round((t1 - t0) * 1000)
        reading = await self.read(verdict, still_wanted)
        t2 = time.perf_counter(); took["reader"] = round((t2 - t1) * 1000)
        ranked = await asyncio.wait_for(asyncio.to_thread(self._rank, vector, reading.answers, limit),
                                        settings.RANKING_TIMEOUT_S)
        took["ranking"] = round((time.perf_counter() - t2) * 1000)
        wanted_system_one = self.system_one_wanted(verdict)
        degraded = wanted_system_one and reading.reader == "words"
        return {"query": verdict.query, "reader": reading.reader, "cached": was_cached,
                "degraded": degraded, "degraded_reason": reading.degraded_reason if degraded else None,
                "guardrail": {"action": verdict.action, "rules": verdict.rules, "policy_version": verdict.policy_version},
                "took_ms": took, **ranked}

    def system_one_wanted(self, verdict: Verdict) -> bool:
        """System One is meant to read every query, unless the app runs words-only or the guardrail
        kept the query away from it. Only a missed reading it was meant to do counts as degraded."""
        return settings.USE_SYSTEM_ONE and verdict.system_one_allowed

    def _rank(self, vector: np.ndarray, answers: dict, limit: int) -> dict:
        siglip = self.index.vectors @ vector
        u = understand(answers, self.labels)
        match = soft_match(u, self.labels)
        results = top_results(self.index, self.labels, u, siglip, match, limit)
        weak = True
        if results:
            top = self.row_of[results[0].image_id]
            # agreement: geometric mean of how well the top image fits each asked-for attribute
            weak = bool(np.exp(match[top]) < settings.WEAK_MATCH) if match is not None else False
        understood = [{"question": q, "value": v, "label": plain(q, v)} for q, v in u.summary().items()]
        return {"understood_as": understood, "weak_matches": weak, "results": [
            {"image_id": r.image_id, "rank": n, "similar_count": len(r.similar), "similar_ids": r.similar[:12],
             "why": [{"label": c["label"], "score": by_question(r.why).get(c["question"], 0.0)} for c in understood],
             "ranks": r.ranks} for n, r in enumerate(results, 1)]}

    # ---- images ----------------------------------------------------------------------------------
    def image_labels(self, image_id: int) -> list[dict] | None:
        row = self.row_of.get(image_id)
        if row is None:
            return None
        out = []
        for q, options in self.labels.options.items():
            probs = self.labels.p[q][row]
            best = int(np.argmax(probs))
            out.append({"question": q, "answer": options[best], "p": round(float(probs[best]), 3)})
        for q in self.labels.traits:
            p = float(self.labels.p[q][row])
            out.append({"question": q, "answer": "yes" if p >= 0.5 else "no", "p": round(max(p, 1 - p), 3)})
        return out

    # ---- warm-up ---------------------------------------------------------------------------------
    async def warm_up(self, guardrail, queries: list[str]):
        """Fill the caches with the example and evaluation queries, one System One reading at a time,
        so a reviewer's first clicks answer at once. It never starts a reading while a user is waiting,
        so a real search waits behind at most the one warm-up reading already running."""
        self.warm_up_state = "running"
        for q in queries:
            while self.users_waiting or self.lock.locked():
                await asyncio.sleep(0.2)
            try:
                verdict = guardrail.check(q)
                await self.siglip_vector(verdict.query)
                if self.system_one and verdict.system_one_allowed and cache_key(verdict.query) not in self.readings:
                    await self.read(verdict, warm_up=True)
                self.warmed += 1
            except Exception:
                log.exception("warm-up failed on %r", q)
        self.warm_up_state = "done"
        log.info(json.dumps({"event": "warm_up_done", "queries": self.warmed}))
