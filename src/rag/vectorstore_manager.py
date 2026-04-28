"""
Gestor de la base de datos vectorial ChromaDB.

Responsabilidades:
    - Crear y gestionar la colección ChromaDB con persistencia.
    - Indexar documentos segmentados con sus embeddings y metadatos.
    - Ejecutar búsquedas por similitud semántica con filtrado por metadatos.
    - Gestionar el ciclo de vida del vectorstore (crear, limpiar, verificar).

Utiliza sentence-transformers/all-MiniLM-L6-v2 como modelo de embeddings
(384 dimensiones, ~80MB, gratuito) según lo especificado en Setup_Guide.md.
"""

from __future__ import annotations

import logging
import os
from pathlib import Path
from typing import Any

from langchain.text_splitter import RecursiveCharacterTextSplitter
from langchain_chroma import Chroma
from langchain_community.embeddings import HuggingFaceEmbeddings

from src.rag.document_parser import ParsedDocument

logger = logging.getLogger(__name__)

# ── Constantes por defecto ──────────────────────────────────────────
DEFAULT_COLLECTION_NAME = "madurez_ia_latam"
DEFAULT_CHUNK_SIZE = 500
DEFAULT_CHUNK_OVERLAP = 50
DEFAULT_EMBEDDING_MODEL = "all-MiniLM-L6-v2"


class VectorStoreManager:
    """Gestiona la base de datos vectorial ChromaDB para el módulo RAG.

    Implementa el Repository Pattern para el acceso a datos vectoriales,
    encapsulando los detalles de ChromaDB y sentence-transformers.

    Args:
        persist_dir: Directorio de persistencia de ChromaDB.
        embedding_model: Nombre del modelo sentence-transformers a usar.
        collection_name: Nombre de la colección en ChromaDB.
        chunk_size: Tamaño máximo de cada chunk en caracteres.
        chunk_overlap: Solapamiento entre chunks consecutivos.
    """

    def __init__(
        self,
        persist_dir: str | Path | None = None,
        embedding_model: str | None = None,
        collection_name: str = DEFAULT_COLLECTION_NAME,
        chunk_size: int = DEFAULT_CHUNK_SIZE,
        chunk_overlap: int = DEFAULT_CHUNK_OVERLAP,
    ) -> None:
        self._persist_dir = str(
            persist_dir
            or os.getenv("CHROMA_PERSIST_DIR", "data/vectorstore")
        )
        self._embedding_model_name = (
            embedding_model
            or os.getenv("EMBEDDING_MODEL", DEFAULT_EMBEDDING_MODEL)
        )
        self._collection_name = collection_name
        self._chunk_size = chunk_size
        self._chunk_overlap = chunk_overlap

        # Inicialización lazy
        self._embeddings: HuggingFaceEmbeddings | None = None
        self._vectorstore: Chroma | None = None
        self._text_splitter = RecursiveCharacterTextSplitter(
            chunk_size=self._chunk_size,
            chunk_overlap=self._chunk_overlap,
            length_function=len,
            separators=["\n\n", "\n", ". ", " ", ""],
        )

    # ── Propiedades con inicialización lazy ─────────────────────────

    @property
    def embeddings(self) -> HuggingFaceEmbeddings:
        """Modelo de embeddings inicializado de forma lazy.

        Returns:
            Instancia de HuggingFaceEmbeddings con all-MiniLM-L6-v2.
        """
        if self._embeddings is None:
            logger.info(
                "Cargando modelo de embeddings: %s",
                self._embedding_model_name,
            )
            self._embeddings = HuggingFaceEmbeddings(
                model_name=self._embedding_model_name,
                model_kwargs={"device": "cpu"},
                encode_kwargs={"normalize_embeddings": True},
            )
            logger.info("Modelo de embeddings cargado exitosamente.")
        return self._embeddings

    @property
    def vectorstore(self) -> Chroma:
        """Instancia de ChromaDB inicializada de forma lazy.

        Returns:
            Instancia de Chroma conectada al directorio de persistencia.
        """
        if self._vectorstore is None:
            Path(self._persist_dir).mkdir(parents=True, exist_ok=True)
            self._vectorstore = Chroma(
                collection_name=self._collection_name,
                embedding_function=self.embeddings,
                persist_directory=self._persist_dir,
            )
            logger.info(
                "ChromaDB inicializado en %s (colección: %s)",
                self._persist_dir,
                self._collection_name,
            )
        return self._vectorstore

    # ── API pública: Indexación ─────────────────────────────────────

    def index_documents(self, documents: list[ParsedDocument]) -> int:
        """Segmenta e indexa documentos parseados en ChromaDB.

        Cada ParsedDocument se divide en chunks usando
        RecursiveCharacterTextSplitter, se vectoriza con sentence-transformers
        y se almacena en ChromaDB con sus metadatos.

        Args:
            documents: Lista de documentos parseados a indexar.

        Returns:
            Número total de chunks indexados.

        Raises:
            ValueError: Si la lista de documentos está vacía.
        """
        if not documents:
            raise ValueError("La lista de documentos a indexar está vacía.")

        texts: list[str] = []
        metadatas: list[dict[str, str]] = []

        for doc in documents:
            chunks = self._text_splitter.split_text(doc.text)
            for i, chunk in enumerate(chunks):
                texts.append(chunk)
                chunk_meta = {**doc.metadata, "chunk_index": str(i)}
                metadatas.append(chunk_meta)

        logger.info(
            "Indexando %d chunks de %d documentos en ChromaDB...",
            len(texts),
            len(documents),
        )

        # Indexar en batches para evitar problemas de memoria
        batch_size = 100
        for start in range(0, len(texts), batch_size):
            end = min(start + batch_size, len(texts))
            self.vectorstore.add_texts(
                texts=texts[start:end],
                metadatas=metadatas[start:end],
            )
            logger.debug(
                "Batch %d-%d indexado (%d/%d)",
                start, end, end, len(texts),
            )

        total_chunks = len(texts)
        logger.info(
            "Indexación completada: %d chunks almacenados en ChromaDB.",
            total_chunks,
        )
        return total_chunks

    # ── API pública: Búsqueda ───────────────────────────────────────

    def similarity_search(
        self,
        query: str,
        k: int = 5,
        filter_metadata: dict[str, str] | None = None,
    ) -> list[dict[str, Any]]:
        """Busca los chunks más relevantes por similitud semántica.

        Args:
            query: Pregunta del usuario en lenguaje natural.
            k: Número de resultados a retornar (default: 5).
            filter_metadata: Filtros opcionales de metadatos (país, dimensión).

        Returns:
            Lista de diccionarios con 'content', 'metadata' y 'score'.
        """
        search_kwargs: dict[str, Any] = {"k": k}
        if filter_metadata:
            search_kwargs["filter"] = filter_metadata

        results = self.vectorstore.similarity_search_with_relevance_scores(
            query, **search_kwargs
        )

        formatted_results: list[dict[str, Any]] = []
        for doc, score in results:
            formatted_results.append(
                {
                    "content": doc.page_content,
                    "metadata": doc.metadata,
                    "score": round(float(score), 4),
                }
            )

        logger.debug(
            "Búsqueda '%s': %d resultados (mejor score: %.4f)",
            query[:50],
            len(formatted_results),
            formatted_results[0]["score"] if formatted_results else 0.0,
        )
        return formatted_results

    def as_retriever(self, k: int = 5) -> Any:
        """Retorna el vectorstore como retriever de LangChain.

        Útil para integración directa con cadenas LangChain.

        Args:
            k: Número de documentos a recuperar.

        Returns:
            Retriever de LangChain.
        """
        return self.vectorstore.as_retriever(
            search_type="similarity",
            search_kwargs={"k": k},
        )

    # ── API pública: Gestión ────────────────────────────────────────

    def clear_collection(self) -> None:
        """Elimina todos los documentos de la colección actual.

        Útil para re-indexación completa cuando cambian los datos.
        """
        try:
            collection = self.vectorstore._collection
            count = collection.count()
            if count > 0:
                ids = collection.get()["ids"]
                collection.delete(ids=ids)
                logger.info(
                    "Colección '%s' limpiada: %d documentos eliminados.",
                    self._collection_name,
                    count,
                )
            else:
                logger.info(
                    "Colección '%s' ya estaba vacía.", self._collection_name
                )
        except Exception as exc:
            logger.error("Error limpiando colección: %s", exc)
            raise

    def get_collection_stats(self) -> dict[str, Any]:
        """Retorna estadísticas de la colección actual.

        Returns:
            Diccionario con total_documents, collection_name y persist_dir.
        """
        try:
            collection = self.vectorstore._collection
            count = collection.count()
        except Exception:
            count = 0

        return {
            "collection_name": self._collection_name,
            "total_documents": count,
            "persist_dir": self._persist_dir,
            "embedding_model": self._embedding_model_name,
            "chunk_size": self._chunk_size,
            "chunk_overlap": self._chunk_overlap,
        }
