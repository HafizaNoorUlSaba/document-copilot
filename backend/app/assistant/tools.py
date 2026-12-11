
"""Bounded agent tools over the retrieval layer."""

from __future__ import annotations

import asyncio
import functools
import time
from uuid import UUID

from pydantic_ai import RunContext

from app.assistant.deps import DocumentAgentDeps
from app.assistant.progress import report_progress
from app.assistant.status import emit_tool_start
from app.config import settings
from app.database.documents import (
    get_chunk_with_document,
    get_chunks_by_ids,
    get_surrounding_chunks,
)
from pydantic import BaseModel, Field
from app.database.models import DocumentChunk, SourceDocument
from app.database.session import get_session
from app.retrieval.types import (
    RetrievedPassage,
    SearchFilters,
    format_passages_for_agent,
    MAX_PASSAGES_PER_SEARCH,
)


# ---------------------------------------------------------
# Helpers
# ---------------------------------------------------------


def _passage_from_chunk(
    chunk: DocumentChunk,
    document: SourceDocument,
    *,
    fusion_score: float = 0.0,
) -> RetrievedPassage:
    """Convert a database chunk into a RetrievedPassage."""

    return RetrievedPassage(
        chunk_id=chunk.id,
        document_id=chunk.document_id,
        chunk_index=chunk.chunk_index,
        text=chunk.text,
        page=chunk.page,
        section=chunk.section,
        fusion_score=fusion_score,
        ticker=document.ticker,
        company_name=document.company_name,
        form=document.form,
        filing_date=document.filing_date,
        fiscal_year=document.fiscal_year,
        accession_number=document.accession_number,
        neighbors=[],
    )


def _parse_fiscal_years(raw: str | None) -> list[int] | None:
    """Parse comma-separated fiscal years."""

    if not raw:
        return None

    try:
        years = [
            int(part.strip())
            for part in raw.split(",")
            if part.strip()
        ]
    except ValueError:
        raise ValueError(
            "fiscal_years must contain comma-separated integers."
        )

    return years or None


# ---------------------------------------------------------
# Synchronous database / retrieval operations
# ---------------------------------------------------------


def _search_sync(
    deps: DocumentAgentDeps,
    query: str,
    *,
    ticker: str | None = None,
    form: str | None = None,
    fiscal_years: str | None = None,
) -> list[RetrievedPassage]:
    """Execute retrieval synchronously."""

    filters = SearchFilters(
        ticker=ticker,
        form=form,
        fiscal_years=_parse_fiscal_years(fiscal_years),
    )

    return deps.retriever.search(
        query,
        filters=filters,
    )


def _read_chunk_sync(
    chunk_id: UUID,
) -> RetrievedPassage | None:
    """Read one chunk from the database."""

    with get_session() as session:
        result = get_chunk_with_document(session, chunk_id)

        if result is None:
            return None

        chunk, document = result

        if document is None:
            return None

        return _passage_from_chunk(chunk, document)


def _read_chunks_sync(
    chunk_ids: list[UUID],
) -> list[RetrievedPassage]:
    """Read multiple chunks in one database session."""

    with get_session() as session:
        chunks_by_id = get_chunks_by_ids(
            session,
            chunk_ids,
        )

        passages: list[RetrievedPassage] = []

        # Preserve the order requested by the agent.
        for chunk_id in chunk_ids:
            chunk = chunks_by_id.get(chunk_id)

            if chunk is None or chunk.document is None:
                continue

            passages.append(
                _passage_from_chunk(
                    chunk,
                    chunk.document,
                )
            )

        return passages


def _read_surrounding_sync(
    chunk_id: UUID,
    radius: int,
) -> list[RetrievedPassage]:
    """Read an anchor chunk and its neighboring chunks."""

    with get_session() as session:
        anchor = get_chunk_with_document(
            session,
            chunk_id,
        )

        if anchor is None:
            return []
        
        if anchor is None:
            return []

        anchor_chunk, anchor_document = anchor

        if anchor_document is None:
            return []

        neighbor_chunks = get_surrounding_chunks(
            session,
            chunk_id,
            radius,
        )

        passages = [
            _passage_from_chunk(anchor_chunk, anchor_document)
        ]

        for neighbor_chunk in neighbor_chunks:
            if neighbor_chunk.document is None:
                continue

            if neighbor_chunk.id == anchor_chunk.id:
                continue

            passages.append(
                _passage_from_chunk(
                    neighbor_chunk,
                    neighbor_chunk.document,
                )
            )

        passages.sort(key=lambda passage: passage.chunk_index)

        return passages


# ---------------------------------------------------------
# Async execution wrapper
# ---------------------------------------------------------


async def _run_tool(
    deps: DocumentAgentDeps,
    name: str,
    detail: str,
    fn,
    /,
    *args,
    **kwargs,
):
    """Execute blocking retrieval/database operations in a thread."""

    emit_tool_start(deps, name, detail)

    started = time.perf_counter()

    result = await asyncio.to_thread(
        functools.partial(fn, *args, **kwargs)
    )

    elapsed = time.perf_counter() - started

    if isinstance(result, list):
        summary = f"{len(result)} results"
    elif result is None:
        summary = "not found"
    else:
        summary = "1 result"

    report_progress(
        f"tool {name} done ({summary}) in {elapsed:.2f}s"
    )

    return result


# ---------------------------------------------------------
# Pydantic AI tools
# ---------------------------------------------------------


async def search_filings(
    ctx: RunContext[DocumentAgentDeps],
    query: str,
    ticker: str | None = None,
    form: str | None = None,
    fiscal_years: str | None = None,
) -> str:
    """Search SEC filings using hybrid retrieval."""

    filter_bits = [
        bit
        for bit in (
            f"ticker={ticker}" if ticker else None,
            f"form={form}" if form else None,
            f"fiscal_years={fiscal_years}" if fiscal_years else None,
        )
        if bit
    ]

    detail = ", ".join(filter_bits) if filter_bits else "no filters"

    try:
        passages = await _run_tool(
            ctx.deps,
            "search_filings",
            detail,
            _search_sync,
            ctx.deps,
            query,
            ticker=ticker,
            form=form,
            fiscal_years=fiscal_years,
        )
    except ValueError as exc:
        return f"Error: {exc}"

    ctx.deps.registry.register_many(passages)

    return format_passages_for_agent(passages)


async def read_chunk(
    ctx: RunContext[DocumentAgentDeps],
    chunk_id: str,
) -> str:
    """Read a specific document chunk by UUID."""

    try:
        parsed_id = UUID(chunk_id)
    except ValueError:
        return f"Error: invalid chunk_id {chunk_id!r}."

    passage = await _run_tool(
        ctx.deps,
        "read_chunk",
        f"chunk_id={chunk_id}",
        _read_chunk_sync,
        parsed_id,
    )

    if passage is None:
        return f"Error: chunk {chunk_id} not found."

    ctx.deps.registry.register(passage)

    return format_passages_for_agent([passage])


async def read_chunks(
    ctx: RunContext[DocumentAgentDeps],
    chunk_ids: list[str],
) -> str:
    """Read multiple document chunks in one call."""

    parsed_ids: list[UUID] = []

    for chunk_id in chunk_ids:
        try:
            parsed_ids.append(UUID(chunk_id))
        except ValueError:
            return f"Error: invalid chunk_id {chunk_id!r}."

    if not parsed_ids:
        return "Error: chunk_ids must include at least one UUID."

    passages = await _run_tool(
        ctx.deps,
        "read_chunks",
        f"count={len(parsed_ids)}",
        _read_chunks_sync,
        parsed_ids,
    )

    if not passages:
        return "Error: none of the requested chunks were found."
    passages = passages[:MAX_PASSAGES_PER_SEARCH]
    ctx.deps.registry.register_many(passages)

    return format_passages_for_agent(passages)


async def read_surrounding_chunks(
    ctx: RunContext[DocumentAgentDeps],
    chunk_id: str,
    radius: int | None = None,
) -> str:
    """Read a chunk and surrounding chunks from the same filing."""

    try:
        parsed_id = UUID(chunk_id)
    except ValueError:
        return f"Error: invalid chunk_id {chunk_id!r}."

    resolved_radius = (
        radius
        if radius is not None
        else settings.retrieval_neighbor_radius
    )

    if resolved_radius < 1:
        return "Error: radius must be 1 or greater."

    passages = await _run_tool(
        ctx.deps,
        "read_surrounding_chunks",
        f"chunk_id={chunk_id} radius={resolved_radius}",
        _read_surrounding_sync,
        parsed_id,
        resolved_radius,
    )
    # Limit context sent back to the LLM.
    passages = passages[:2]

    if not passages:
        return f"Error: chunk {chunk_id} not found."

    ctx.deps.registry.register_many(passages)

    return format_passages_for_agent(passages)
