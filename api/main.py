"""The search API, and the built web page, from one process.

    uvicorn api.main:app --port 8000                     # System One reads every query
    POKESEARCH_FAST=1 uvicorn api.main:app --port 8000   # word reader only (tests, slow machines)

Run one worker: each worker would load its own copy of the models.
"""
import asyncio, json, logging, time, uuid
from contextlib import asynccontextmanager

from fastapi import Depends, FastAPI, Path, Query, Request
from fastapi.exceptions import RequestValidationError
from fastapi.responses import FileResponse, JSONResponse
from fastapi.staticfiles import StaticFiles
from starlette.exceptions import HTTPException as StarletteHTTPException

from api import settings
from api.guardrails import Guardrail, QueryRejected
from api.schemas import Error, ImageLabels, Ready, SearchResponse

logging.basicConfig(level=logging.INFO, format="%(message)s")
log = logging.getLogger("pokesearch")
logging.getLogger("httpx").setLevel(logging.WARNING)      # model downloads log every HTTP call at INFO


class ApiError(Exception):
    def __init__(self, status: int, code: str, message: str, headers: dict | None = None):
        self.status, self.code, self.message, self.headers = status, code, message, headers or {}


class RateLimiter:
    """Token bucket per client IP. Only new searches spend a token; cached ones are free."""

    def __init__(self, per_minute: int):
        self.rate, self.capacity, self.buckets = per_minute / 60.0, float(per_minute), {}

    def take(self, client: str) -> float:
        """0 if allowed, else seconds until the next token."""
        now = time.monotonic()
        tokens, last = self.buckets.get(client, (self.capacity, now))
        tokens = min(self.capacity, tokens + (now - last) * self.rate)
        if tokens >= 1:
            self.buckets[client] = (tokens - 1, now)
            return 0.0
        self.buckets[client] = (tokens, now)
        return (1 - tokens) / self.rate


def warm_up_queries() -> list[str]:
    from eval.run_eval import NAMED, NEGATION                   # the 20 hand-written evaluation queries
    return list(dict.fromkeys([*settings.EXAMPLES, *NAMED, *NEGATION]))


@asynccontextmanager
async def lifespan(app: FastAPI):
    from api.service import SearchService
    app.state.guardrail = Guardrail(max_length=settings.MAX_QUERY)
    app.state.service = await asyncio.to_thread(SearchService)
    app.state.limiter = RateLimiter(settings.NEW_SEARCHES_PER_MIN)
    task = None
    if settings.WARM_UP:
        task = asyncio.create_task(app.state.service.warm_up(app.state.guardrail, warm_up_queries()))
    yield
    if task:
        task.cancel()


app = FastAPI(title="Pokémon search", version="1.0", lifespan=lifespan,
              docs_url="/v1/docs", redoc_url=None, openapi_url="/v1/openapi.json",
              responses={422: {"model": Error}, 429: {"model": Error}, 500: {"model": Error}, 503: {"model": Error}})

SECURITY_HEADERS = {
    "Content-Security-Policy": "default-src 'self'; img-src 'self' data:; style-src 'self' 'unsafe-inline'; "
                               "script-src 'self'; frame-ancestors 'none'",
    "X-Content-Type-Options": "nosniff",
    "Referrer-Policy": "no-referrer",
}


@app.middleware("http")
async def request_context(request: Request, call_next):
    request.state.id = uuid.uuid4().hex[:12]
    request.state.log = {}
    started = time.perf_counter()
    try:
        response = await call_next(request)
    except Exception:                                         # never send a traceback to the browser
        log.exception("unhandled error, request %s", request.state.id)
        response = error_response(request, 500, "internal_error", "Something went wrong on our side.")
    response.headers["X-Request-ID"] = request.state.id
    for k, v in SECURITY_HEADERS.items():
        response.headers.setdefault(k, v)
    if request.url.path.startswith("/v1/") or request.url.path in ("/healthz", "/readyz"):
        log.info(json.dumps({"request_id": request.state.id, "method": request.method, "path": request.url.path,
                             "status": response.status_code, "ms": round((time.perf_counter() - started) * 1000),
                             **request.state.log}))
    return response


def error_response(request: Request, status: int, code: str, message: str, headers: dict | None = None):
    rid = getattr(request.state, "id", "")
    return JSONResponse({"error": {"code": code, "message": message, "request_id": rid}}, status, headers=headers)


@app.exception_handler(ApiError)
async def api_error(request: Request, e: ApiError):
    return error_response(request, e.status, e.code, e.message, e.headers)


@app.exception_handler(RequestValidationError)
async def bad_parameter(request: Request, e: RequestValidationError):
    first = e.errors()[0]
    where = ".".join(str(x) for x in first.get("loc", [])[1:]) or "request"
    return error_response(request, 422, "invalid_parameter", f"{where}: {first.get('msg', 'invalid')}")


@app.exception_handler(StarletteHTTPException)
async def http_error(request: Request, e: StarletteHTTPException):
    return error_response(request, e.status_code, "not_found" if e.status_code == 404 else "http_error", str(e.detail))


def only(*allowed: str):
    """FastAPI ignores unknown query parameters; reject them so typos fail loudly."""
    def check(request: Request):
        extra = set(request.query_params) - set(allowed)
        if extra:
            raise ApiError(422, "invalid_parameter", f"unknown parameter: {', '.join(sorted(extra))}")
    return Depends(check)


def service(request: Request):
    svc = getattr(request.app.state, "service", None)
    if svc is None:
        raise ApiError(503, "not_ready", "The search index is still loading.")
    return svc


# ---- routes ------------------------------------------------------------------------------------------
@app.get("/healthz", include_in_schema=False)
def healthz():
    return {"ok": True}


@app.get("/readyz", response_model=Ready)
def readyz(request: Request, svc=Depends(service)):
    return Ready(ready=True, images=len(svc.index.image_ids), system_one=svc.system_one is not None,
                 warm_up=svc.warm_up_state, warmed_queries=svc.warmed,
                 label_version=svc.manifest.get("label_version", ""), question_version=svc.question_version,
                 guardrail_policy=request.app.state.guardrail.version)


@app.get("/v1/search", response_model=SearchResponse, dependencies=[only("q", "limit")])
async def search(request: Request,
                 q: str = Query(..., min_length=1, max_length=2000, description="what to look for, in plain words"),
                 limit: int = Query(settings.DEFAULT_LIMIT, ge=1, le=settings.MAX_LIMIT),
                 svc=Depends(service)):
    try:
        verdict = request.app.state.guardrail.check(q)        # before anything else sees the text
    except QueryRejected as e:
        raise ApiError(422, "invalid_parameter", str(e))
    request.state.log |= {"query": verdict.query, "guardrail": verdict.action, "rules": verdict.rules,
                          "policy": verdict.policy_version}
    if not svc.is_cached(verdict):
        client = request.client.host if request.client else "unknown"
        wait = request.app.state.limiter.take(client)
        if wait:
            raise ApiError(429, "rate_limited", "Too many new searches. Try again shortly.",
                           {"Retry-After": str(int(wait) + 1)})

    async def still_wanted():
        return not await request.is_disconnected()
    try:
        body = await svc.search(verdict, limit, still_wanted)
    except TimeoutError:
        raise ApiError(503, "ranking_timeout", "Ranking took too long. Try again.")
    request.state.log |= {"reader": body["reader"], "degraded": body["degraded"], "cached": body["cached"],
                          "took_ms": body["took_ms"]}
    return body


@app.get("/v1/images/{image_id}", response_class=FileResponse, dependencies=[only()])
def image(image_id: int = Path(..., ge=0), svc=Depends(service)):
    if image_id not in svc.row_of:                            # an integer from the index, never a path
        raise ApiError(404, "not_found", "No such image.")
    file = svc.index.thumb(image_id)
    if not file.is_file():
        raise ApiError(404, "not_found", "Image file missing.")
    return FileResponse(file, media_type="image/jpeg", headers={"Cache-Control": "public, max-age=86400, immutable"})


@app.get("/v1/images/{image_id}/labels", response_model=ImageLabels, dependencies=[only()])
def image_labels(image_id: int = Path(..., ge=0), svc=Depends(service)):
    labels = svc.image_labels(image_id)
    if labels is None:
        raise ApiError(404, "not_found", "No such image.")
    return {"image_id": image_id, "labels": labels}


# The built page (web/dist after `npm run build`), served from the same origin. In development Vite's
# proxy forwards /v1 and /readyz here, so the browser never makes a cross-origin call and no CORS is needed.
if settings.WEB_DIR.is_dir():
    app.mount("/", StaticFiles(directory=settings.WEB_DIR, html=True), name="web")
