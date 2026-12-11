"""Embedding generation for document chunks (sentence-transformers)."""

from __future__ import annotations

import hashlib
import math
import re
from functools import lru_cache
from typing import TYPE_CHECKING

from app.config import settings

if TYPE_CHECKING:
    from sentence_transformers import SentenceTransformer

# Small batches are faster on CPU and keep memory flat.
EMBED_BATCH_SIZE = 32

_TOKEN_RE = re.compile(r"\w+")


@lru_cache(maxsize=1)
def _get_model() -> "SentenceTransformer":
    """Load the model once per process (loading takes several seconds)."""
    from sentence_transformers import SentenceTransformer

    hf_token = settings.HF_TOKEN.get_secret_value() or None
    model = SentenceTransformer(
        settings.embedding_model,
        device=settings.embedding_device,
        token=hf_token,
    )
    # Must match the chunk size used in chunking.py (256 for all-MiniLM-L6-v2).
    model.max_seq_length = settings.embedding_max_seq_length
    return model


def _hash_embed(text: str, dims: int) -> list[float]:
    """Deterministic feature-hashing embedding. For tests only, not semantic."""
    vec = [0.0] * dims
    for token in _TOKEN_RE.findall(text.lower()):
        digest = hashlib.blake2b(token.encode("utf-8"), digest_size=8).digest()
        value = int.from_bytes(digest, "big")
        sign = 1.0 if (value >> 63) & 1 else -1.0
        vec[value % dims] += sign
    norm = math.sqrt(sum(x * x for x in vec))
    if norm > 0:
        vec = [x / norm for x in vec]
    return vec


def embed_texts(
    texts: list[str], *, batch_size: int = EMBED_BATCH_SIZE
) -> list[list[float]]:
    if not texts:
        return []

    if settings.embedding_provider == "hash":
        dims = settings.embedding_dim_hash
        return [_hash_embed(text, dims) for text in texts]

    expected_dims = settings.embedding_dimensions
    model = _get_model()

    actual_dims = model.get_sentence_embedding_dimension()
    if actual_dims != expected_dims:
        raise ValueError(
            f"{settings.embedding_model} outputs {actual_dims} dimensions, "
            f"but EMBEDDING_DIMENSIONS is {expected_dims}"
        )

    embeddings = model.encode(
        texts,
        batch_size=batch_size,
        normalize_embeddings=settings.normalize_embeddings,
        convert_to_numpy=True,
        show_progress_bar=False,
    )
    return embeddings.tolist()