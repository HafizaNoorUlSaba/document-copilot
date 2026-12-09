"""Sentence Transformers embedding generation for document chunks."""

from __future__ import annotations

from functools import lru_cache

from sentence_transformers import SentenceTransformer

from app.config import settings

EMBED_BATCH_SIZE = 32  # 512-token inputs are heavy on CPU; 100 can spike memory

# (query_prefix, document_prefix) per model family
_PREFIXES: dict[str, tuple[str, str]] = {
    "bge": ("Represent this sentence for searching relevant passages: ", ""),
    "e5": ("query: ", "passage: "),
}


def _prefixes_for(model_name: str) -> tuple[str, str]:
    name = model_name.lower()
    for key, prefixes in _PREFIXES.items():
        if key in name:
            return prefixes
    return "", ""


@lru_cache(maxsize=1)
def get_model() -> SentenceTransformer:
    model = SentenceTransformer(
        settings.sentence_transformer_model,
        device=settings.embedding_device,
    )
    model.max_seq_length = settings.embedding_max_seq_length
    return model


def _encode(texts: list[str], batch_size: int) -> list[list[float]]:
    model = get_model()
    raw = model.encode(
        texts,
        batch_size=batch_size,
        convert_to_numpy=True,
        normalize_embeddings=settings.normalize_embeddings,
        show_progress_bar=False,
    )
    vectors = raw.tolist()

    expected = settings.embedding_dimensions or model.get_sentence_embedding_dimension()
    if vectors and len(vectors[0]) != expected:
        raise ValueError(f"Expected embedding dimension {expected}, got {len(vectors[0])}")
    return vectors


def embed_documents(texts: list[str], *, batch_size: int = EMBED_BATCH_SIZE) -> list[list[float]]:
    """Embed chunk text (ChunkRecord.text) at ingest time."""
    if not texts:
        return []
    _, doc_prefix = _prefixes_for(settings.sentence_transformer_model)
    return _encode([doc_prefix + t for t in texts], batch_size)


def embed_query(query: str) -> list[float]:
    """Embed a user question at search time."""
    query_prefix, _ = _prefixes_for(settings.sentence_transformer_model)
    return _encode([query_prefix + query], batch_size=1)[0]


# Backwards compatibility with existing callers
embed_texts = embed_documents