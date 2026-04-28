"""
Router FastAPI para el módulo RAG.

Expone los endpoints de consulta RAG y gestión de indexación.

Endpoints:
    POST /api/v1/rag/query   → Consulta RAG en lenguaje natural.
    GET  /api/v1/rag/status  → Estado del vectorstore y LLM.
    POST /api/v1/rag/reindex → Re-ejecutar indexación (admin).
"""

from __future__ import annotations

import logging
import os
from typing import Any

from fastapi import APIRouter, HTTPException
from pydantic import BaseModel, Field

from src.rag.indexer import RAGIndexer
from src.rag.rag_chain import RAGChain
from src.rag.vectorstore_manager import VectorStoreManager

logger = logging.getLogger(__name__)

router = APIRouter(prefix="/api/v1/rag", tags=["RAG"])

# ── Modelos Pydantic para request/response ──────────────────────────


class RAGQueryRequest(BaseModel):
    """Modelo de solicitud para consulta RAG.

    Attributes:
        question: Pregunta en lenguaje natural.
        country: Filtro opcional por país (BR, MX, CO).
        dimension: Filtro opcional por dimensión (IT, TC, GR, IA).
    """

    question: str = Field(
        ...,
        min_length=3,
        max_length=500,
        description="Pregunta en lenguaje natural sobre el modelo de madurez.",
        examples=["¿Cuál es el estado de la regulación de IA en Brasil?"],
    )
    country: str | None = Field(
        default=None,
        description="Código de país para filtrar (BR, MX, CO).",
        examples=["BR"],
    )
    dimension: str | None = Field(
        default=None,
        description="Código de dimensión para filtrar (IT, TC, GR, IA).",
        examples=["GR"],
    )


class RAGQueryResponse(BaseModel):
    """Modelo de respuesta de consulta RAG.

    Attributes:
        answer: Respuesta generada por el LLM.
        sources: Fuentes utilizadas para la respuesta.
        confidence: Score de confianza promedio (0-1).
    """

    answer: str
    sources: list[dict[str, Any]] = Field(default_factory=list)
    confidence: float = Field(ge=0.0, le=1.0)


class RAGStatusResponse(BaseModel):
    """Estado del módulo RAG."""

    ollama_available: bool
    ollama_model: str
    vectorstore_documents: int
    collection_name: str
    embedding_model: str


class ReindexResponse(BaseModel):
    """Resultado de re-indexación."""

    success: bool
    total_documents: int
    total_chunks: int
    duration_seconds: float
    error: str = ""


# ── Singleton lazy para componentes RAG ─────────────────────────────

_rag_chain: RAGChain | None = None
_rag_indexer: RAGIndexer | None = None


def _get_project_root() -> str:
    """Determina la raíz del proyecto desde variables de entorno o CWD."""
    return os.getenv("PROJECT_ROOT", os.getcwd())


def _get_indexer() -> RAGIndexer:
    """Retorna la instancia singleton del RAGIndexer."""
    global _rag_indexer
    if _rag_indexer is None:
        root = _get_project_root()
        _rag_indexer = RAGIndexer(
            excel_dir=os.path.join(root, "data", "raw", "excel"),
            gold_dir=os.path.join(root, "data", "gold"),
            persist_dir=os.getenv(
                "CHROMA_PERSIST_DIR",
                os.path.join(root, "data", "vectorstore"),
            ),
            embedding_model=os.getenv("EMBEDDING_MODEL", "all-MiniLM-L6-v2"),
        )
    return _rag_indexer


def _get_rag_chain() -> RAGChain:
    """Retorna la instancia singleton de RAGChain."""
    global _rag_chain
    if _rag_chain is None:
        indexer = _get_indexer()
        _rag_chain = RAGChain(
            vectorstore_manager=indexer.vectorstore_manager,
        )
    return _rag_chain


# ── Endpoints ───────────────────────────────────────────────────────


@router.post(
    "/query",
    response_model=RAGQueryResponse,
    summary="Consulta RAG en lenguaje natural",
    description=(
        "Recibe una pregunta sobre el modelo de madurez IA y retorna "
        "una respuesta fundamentada en los datos del proyecto, incluyendo "
        "las fuentes utilizadas y un score de confianza."
    ),
)
async def rag_query(request: RAGQueryRequest) -> RAGQueryResponse:
    """Endpoint principal de consulta RAG.

    Args:
        request: RAGQueryRequest con la pregunta y filtros opcionales.

    Returns:
        RAGQueryResponse con respuesta, fuentes y confianza.

    Raises:
        HTTPException 503: Si Ollama no está disponible.
        HTTPException 500: Si ocurre un error interno.
    """
    try:
        chain = _get_rag_chain()

        if request.country or request.dimension:
            response = chain.query_with_filter(
                question=request.question,
                country=request.country,
                dimension=request.dimension,
            )
        else:
            response = chain.query(request.question)

        return RAGQueryResponse(
            answer=response.answer,
            sources=response.sources,
            confidence=response.confidence,
        )

    except ConnectionError as exc:
        logger.error("Ollama no disponible: %s", exc)
        raise HTTPException(
            status_code=503,
            detail=(
                "El servidor LLM (Ollama) no está disponible. "
                "Ejecute 'ollama serve' para iniciarlo."
            ),
        ) from exc

    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc

    except Exception as exc:
        logger.error("Error en consulta RAG: %s", exc, exc_info=True)
        raise HTTPException(
            status_code=500,
            detail=f"Error procesando la consulta: {exc}",
        ) from exc


@router.get(
    "/status",
    response_model=RAGStatusResponse,
    summary="Estado del módulo RAG",
    description="Retorna el estado del vectorstore, modelo LLM y embeddings.",
)
async def rag_status() -> RAGStatusResponse:
    """Endpoint de verificación de salud del módulo RAG."""
    try:
        chain = _get_rag_chain()
        health = chain.health_check()

        vs_stats = health.get("vectorstore_stats", {})

        return RAGStatusResponse(
            ollama_available=health.get("ollama_available", False),
            ollama_model=health.get("ollama_model", "unknown"),
            vectorstore_documents=vs_stats.get("total_documents", 0),
            collection_name=vs_stats.get("collection_name", ""),
            embedding_model=vs_stats.get("embedding_model", ""),
        )

    except Exception as exc:
        logger.error("Error verificando estado RAG: %s", exc)
        raise HTTPException(
            status_code=500,
            detail=f"Error verificando estado: {exc}",
        ) from exc


@router.post(
    "/reindex",
    response_model=ReindexResponse,
    summary="Re-ejecutar indexación RAG",
    description=(
        "Re-parsea todas las plantillas Excel y resultados Gold, "
        "limpia la colección ChromaDB y re-indexa todos los documentos."
    ),
)
async def rag_reindex() -> ReindexResponse:
    """Endpoint para re-indexación completa del vectorstore."""
    try:
        indexer = _get_indexer()
        result = indexer.run_full_indexing(clear_existing=True)

        return ReindexResponse(
            success=result.success,
            total_documents=result.total_documents,
            total_chunks=result.total_chunks,
            duration_seconds=round(result.duration_seconds, 2),
            error=result.error,
        )

    except Exception as exc:
        logger.error("Error en re-indexación: %s", exc, exc_info=True)
        raise HTTPException(
            status_code=500,
            detail=f"Error durante la re-indexación: {exc}",
        ) from exc
