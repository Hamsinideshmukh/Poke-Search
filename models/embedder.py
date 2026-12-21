"""SigLIP 2 text encoder: turns a search query into a vector that can be compared with the image vectors."""
import numpy as np
import torch
from transformers import AutoModel, AutoTokenizer

SIGLIP = "google/siglip2-base-patch16-384"   # must match the model that made index/siglip.npy


class Embedder:
    def __init__(self, model: str = SIGLIP):
        self.tokenizer = AutoTokenizer.from_pretrained(model)
        self.model = AutoModel.from_pretrained(model, dtype=torch.float32).eval()

    def text(self, query: str) -> np.ndarray:
        # SigLIP was trained on text padded to exactly 64 tokens; other padding gives poor results.
        inputs = self.tokenizer([query], padding="max_length", max_length=64, truncation=True, return_tensors="pt")
        with torch.inference_mode():
            vector = self.model.get_text_features(**inputs)
        vector = getattr(vector, "pooler_output", vector)    # newer transformers return an object
        return torch.nn.functional.normalize(vector, dim=-1)[0].numpy().astype(np.float32)
