"""Input guardrail: cleans every search query before SigLIP, System One, the cache or the log sees it.

Deterministic and under a millisecond, so it is the first and cheapest layer. It never blocks a
search that is merely odd: secrets are redacted and the rest is searched, and text that tries to
instruct a model is kept away from System One while the word reader and SigLIP still answer.
Rules live in guardrail_policy.yaml; the file's hash is the policy version on every log line.
"""
import hashlib, re, unicodedata
from dataclasses import dataclass, field
from pathlib import Path
import yaml

POLICY_FILE = Path(__file__).with_name("guardrail_policy.yaml")
REDACTED = "[redacted]"
# Characters that change how text looks or is split without being visible: zero-width marks,
# bidirectional overrides (the "Trojan Source" trick), byte-order marks and other format characters.
INVISIBLE = {"Cf", "Cc", "Co", "Cs"}


class QueryRejected(ValueError):
    """The query is empty or too long once cleaned. The API answers 422."""


@dataclass(frozen=True)
class Rule:
    id: str
    action: str
    pattern: re.Pattern
    luhn: bool = False


@dataclass
class Verdict:
    query: str                                   # the cleaned query: the only text that goes further
    action: str = "allow"                        # allow | redacted | model_skipped
    rules: list[str] = field(default_factory=list)
    policy_version: str = ""

    @property
    def system_one_allowed(self) -> bool:
        return self.action != "model_skipped"


def _luhn_ok(digits: str) -> bool:
    nums = [int(d) for d in digits if d.isdigit()]
    if not 13 <= len(nums) <= 19:
        return False
    total = 0
    for i, n in enumerate(reversed(nums)):
        if i % 2:
            n = n * 2 - 9 if n > 4 else n * 2
        total += n
    return total % 10 == 0


class Guardrail:
    def __init__(self, policy_file: Path = POLICY_FILE, max_length: int = 200):
        raw = policy_file.read_bytes()
        self.version = hashlib.sha256(raw).hexdigest()[:12]
        policy = yaml.safe_load(raw)
        self.rules = [Rule(r["id"], r["action"], re.compile(r["pattern"]), bool(r.get("luhn")))
                      for r in policy["rules"]]
        unknown = {r.action for r in self.rules} - {"redact", "skip_model"}
        if unknown:
            raise ValueError(f"unknown guardrail actions in {policy_file.name}: {unknown}")
        self.max_length = max_length

    @staticmethod
    def normalise(text: str) -> str:
        """NFKC folds look-alike forms (fullwidth letters, ligatures) into plain ones; invisible and
        control characters are removed; runs of whitespace become one space."""
        text = unicodedata.normalize("NFKC", text)
        text = "".join(" " if c in "\t\n\r" else c for c in text if unicodedata.category(c) not in INVISIBLE
                       or c in "\t\n\r")
        return " ".join(text.split())

    def check(self, raw: str) -> Verdict:
        text = self.normalise(raw)
        if len(text) > self.max_length:
            raise QueryRejected(f"q must be 1 to {self.max_length} characters")
        verdict = Verdict(text, policy_version=self.version)
        for rule in self.rules:
            if rule.action == "redact":
                def swap(m, rule=rule):
                    if rule.luhn and not _luhn_ok(m.group(0)):
                        return m.group(0)
                    if rule.id not in verdict.rules:
                        verdict.rules.append(rule.id)
                    return REDACTED
                text = rule.pattern.sub(swap, text)
        for rule in self.rules:                   # injection checks run on the redacted text
            if rule.action == "skip_model" and rule.pattern.search(text):
                verdict.rules.append(rule.id)
        verdict.query = " ".join(text.split())
        if not verdict.query.replace(REDACTED, "").strip():
            raise QueryRejected("q must contain something to search for")
        if any(r.action == "skip_model" and r.id in verdict.rules for r in self.rules):
            verdict.action = "model_skipped"
        elif verdict.rules:
            verdict.action = "redacted"
        return verdict
