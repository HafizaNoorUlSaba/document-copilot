# imports
from transformers import AutoTokenizer
from docling_core.transforms.chunker.tokenizer.huggingface import HuggingFaceTokenizer

from app.config import settings

# BERT-style models add [CLS] and [SEP], which count toward the 512 limit
# but not toward count_tokens(), so leave 2 tokens of headroom.
CHUNK_MAX_TOKENS = settings.embedding_max_seq_length - 2


def build_tokenizer(max_tokens: int = CHUNK_MAX_TOKENS) -> HuggingFaceTokenizer:
    return HuggingFaceTokenizer(
        tokenizer=AutoTokenizer.from_pretrained(settings.sentence_transformer_model),
        max_tokens=max_tokens,
    )