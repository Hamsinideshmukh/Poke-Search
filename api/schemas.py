"""Response shapes. FastAPI turns these into the OpenAPI contract at /v1/openapi.json,
which is also what the web page's types.ts mirrors."""
from typing import Literal
from pydantic import BaseModel, Field


class Guardrail(BaseModel):
    action: Literal["allow", "redacted", "model_skipped"]
    rules: list[str] = Field(description="ids of the policy rules that fired")
    policy_version: str


class Chip(BaseModel):
    question: str = Field(description="one of the 22 System One questions, e.g. main_colour")
    value: str = Field(description="what the query asked for, e.g. yellow, wants, avoids")
    label: str = Field(description="plain words for the page, e.g. yellow, round body, no wings")


class Reason(BaseModel):
    label: str
    score: float = Field(description="how strongly System One's labels for this image agree, 0-1")


class Result(BaseModel):
    image_id: int
    rank: int
    similar_count: int = Field(description="near-identical images folded under this one")
    similar_ids: list[int]
    why: list[Reason] = Field(description="one entry per understood_as chip, same order")
    ranks: dict[str, int] = Field(description="this image's position in the SigLIP and System One rankings before fusion")


class SearchResponse(BaseModel):
    query: str = Field(description="the query as searched, after the guardrail cleaned it")
    reader: Literal["system_one", "words"] = Field(description="who read the query")
    understood_as: list[Chip]
    degraded: bool = Field(description="System One should have read the query but was busy, slow or unavailable")
    degraded_reason: str | None = None
    weak_matches: bool
    cached: bool
    guardrail: Guardrail
    took_ms: dict[str, int]
    results: list[Result]


class Answer(BaseModel):
    question: str
    answer: str
    p: float


class ImageLabels(BaseModel):
    image_id: int
    labels: list[Answer]


class Ready(BaseModel):
    ready: bool
    images: int
    system_one: bool
    warm_up: Literal["off", "running", "done"]
    warmed_queries: int
    label_version: str
    question_version: int
    guardrail_policy: str


class ErrorBody(BaseModel):
    code: str
    message: str
    request_id: str


class Error(BaseModel):
    error: ErrorBody
