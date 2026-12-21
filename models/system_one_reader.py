"""The System One model (Valen) reads a search query and says what it asks for, using the same
question list that labelled the images (questions.yaml). Runs on the laptop CPU."""
from pathlib import Path
import torch, yaml
import transformers.dynamic_module_utils as dmu
from transformers import AutoModel

# Valen's code mentions flash_attn but only uses it when installed; stop transformers demanding it.
_imports = dmu.get_imports
dmu.get_imports = lambda f: [m for m in _imports(f) if m != "flash_attn"]

IMAGE_MODEL = "Valen-Team/Valen-Decision-1.5-2B"   # labelled the images on Kaggle
QUERY_MODEL = "Valen-Team/Valen-Decision-1.5-0.8B" # reads queries on the laptop: about 8 s on a CPU (2B took 18-42 s)
NOT_MENTIONED = "not_mentioned"


def query_questions(config: dict) -> dict:
    """The image questions, turned round to ask what a search query wants.
    Kept short on purpose: on a laptop CPU the time grows with prompt length (about 1,400 tokens, 17-19 s)."""
    questions = {}
    for name, q in config["choice"].items():
        criteria = {option: option.replace("_", " ") for option in q["options"]}
        criteria[NOT_MENTIONED] = "not said"
        questions[name] = {"type": "choice", "criteria": criteria,
                           "instructions": f"Search query: which {name.replace('_', ' ')} does it ask for?"}
    for name in config["yes_no"]:
        questions[name] = {"type": "choice", "instructions": f"Search query: does it ask about {name.replace('_', ' ')}?",
                           "criteria": {"wants": "yes, wants it", "avoids": "wants it absent", NOT_MENTIONED: "not said"}}
    return questions


class SystemOne:
    def __init__(self, questions_file: Path, model: str = QUERY_MODEL):
        self.questions = query_questions(yaml.safe_load(Path(questions_file).read_text(encoding="utf-8")))
        # float32: laptop CPUs are slow or inexact with bfloat16
        self.model = AutoModel.from_pretrained(model, trust_remote_code=True, dtype=torch.float32,
                                               attn_implementation="sdpa").eval()
        self.compiler = self.model.make_compiler(execution="shared_state")

    def read(self, query: str) -> dict[str, dict[str, float]]:
        """{question: {option: probability}} for one query."""
        state = self.compiler.compile({"request": {"questions": self.questions, "state": query}})
        with torch.inference_mode():
            logits = self.model.forward_state_batch([state])[0]
        return {q.qid: dict(zip(q.keys, z.float().softmax(-1).tolist())) for q, z in zip(state.questions, logits)}

    def confident(self, query: str, sure: float = 0.6, silent: float = 0.2) -> dict[str, dict[str, float]]:
        """Only the answers Valen is sure about, in the query reader's format.
        A question counts when 'not said' is below `silent` and the top answer is above `sure`."""
        out = {}
        for q, probs in self.read(query).items():
            if probs.get(NOT_MENTIONED, 1.0) >= silent:
                continue
            best = max((o for o in probs if o != NOT_MENTIONED), key=probs.get)
            if probs[best] < sure or best in ("none", "other", "unclear"):
                continue
            out[q] = {"wants": 1.0 if best == "wants" else 0.0} if best in ("wants", "avoids") else {best: 1.0}
        return out
