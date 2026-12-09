"""Sentence Transformers query embedding for live retrieval."""

from __future__ import annotations

from functools import lru_cache

from sentence_transformers import SentenceTransformer

from app.config import settings


@lru_cache(maxsize=1)
def _get_model() -> SentenceTransformer:
    model_name = getattr(settings, "sentence_transformer_model", "all-MiniLM-L6-v2")
    device = getattr(settings, "embedding_device", None)
    return SentenceTransformer(model_name, device=device)


def embed_query(text: str) -> list[float]:
    model = _get_model()
    expected_dims = getattr(settings, "embedding_dimensions", None)
    normalize = getattr(settings, "normalize_embeddings", True)

    raw_embedding = model.encode(
        text,
        convert_to_numpy=True,
        normalize_embeddings=normalize,
        show_progress_bar=False,
    )

    vector = raw_embedding.tolist()

    if expected_dims is not None and len(vector) != expected_dims:
        raise ValueError(
            f"Expected embedding dimension {expected_dims}, got {len(vector)}"
        )

    return vector