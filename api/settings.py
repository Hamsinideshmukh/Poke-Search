"""Every limit and path in one place. Override any of them with an environment variable."""
import os
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
INDEX_DIR = Path(os.environ.get("POKESEARCH_INDEX", ROOT / "index"))
WEB_DIR = Path(os.environ.get("POKESEARCH_WEB", ROOT / "web" / "dist"))  # the built page (npm run build)

USE_SYSTEM_ONE = os.environ.get("POKESEARCH_FAST") != "1"   # POKESEARCH_FAST=1: word reader only, for tests
WARM_UP = os.environ.get("POKESEARCH_WARMUP", "1") == "1"

MAX_QUERY = 200            # characters, after the guardrail cleans the query
MAX_LIMIT, DEFAULT_LIMIT = 50, 20
# System One reads every query. These limits only catch a stuck model, so they are generous: on a
# slow laptop CPU one reading can take 15-25 s, and a search may wait for one reading ahead of it.
LOCK_WAIT_S = float(os.environ.get("POKESEARCH_LOCK_WAIT", 60))     # wait for System One to be free
READ_TIMEOUT_S = float(os.environ.get("POKESEARCH_READ_TIMEOUT", 60))  # give up on one reading
RANKING_TIMEOUT_S = 2.0
NEW_SEARCHES_PER_MIN = 10  # per IP; cached queries do not count
CACHE_SIZE = 512
WEAK_MATCH = 0.35          # top result's System One agreement below this: "nothing matched well"

EXAMPLES = ["a round yellow pokemon", "a blue turtle", "yellow pokemon without wings"]
