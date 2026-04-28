"""
Coordinador de indexación RAG.

Orquesta el proceso offline de indexación:
    1. Parsea plantillas Excel del OE2 y resultados Gold.
    2. Limpia la colección existente en ChromaDB (si se solicita).
    3. Segmenta documentos en chunks.
    4. Vectoriza e indexa en ChromaDB.

Se ejecuta como paso final del pipeline Medallion (después de Gold)
o manualmente cuando cambian los datos.
"""

from __future__ import annotations

import logging
import time
from dataclasses import dataclass
from pathlib import Path
from typing import Any

from src.rag.document_parser import DocumentParser
from src.rag.vectorstore_manager import VectorStoreManager

logger = logging.getLogger(__name__)


@dataclass
class IndexingResult:
    """Resultado de un proceso de indexación.

    Attributes:
        total_documents: Documentos parseados.
        total_chunks: Chunks indexados en ChromaDB.
        excel_documents: Documentos provenientes de plantillas Excel.
        gold_documents: Documentos provenientes de resultados Gold.
        duration_seconds: Duración del proceso en segundos.
        success: Si el proceso terminó exitosamente.
        error: Mensaje de error si hubo falla.
    """

    total_documents: int = 0
    total_chunks: int = 0
    excel_documents: int = 0
    gold_documents: int = 0
    duration_seconds: float = 0.0
    success: bool = True
    error: str = ""


class RAGIndexer:
    """Coordinador del pipeline de indexación RAG.

    Implementa el patrón Facade, simplificando la interacción entre
    DocumentParser y VectorStoreManager en una interfaz única.

    Args:
        excel_dir: Directorio con plantillas Excel OE2.
        gold_dir: Directorio con resultados Gold JSON.
        persist_dir: Directorio de persistencia ChromaDB.
        embedding_model: Modelo sentence-transformers a usar.
        chunk_size: Tamaño de cada chunk en caracteres.
        chunk_overlap: Solapamiento entre chunks.
    """

    def __init__(
        self,
        excel_dir: str | Path = "data/raw/excel",
        gold_dir: str | Path = "data/gold",
        persist_dir: str | Path | None = None,
        embedding_model: str | None = None,
        chunk_size: int = 500,
        chunk_overlap: int = 50,
    ) -> None:
        self._parser = DocumentParser(
            excel_dir=excel_dir,
            gold_dir=gold_dir,
        )
        self._vs_manager = VectorStoreManager(
            persist_dir=persist_dir,
            embedding_model=embedding_model,
            chunk_size=chunk_size,
            chunk_overlap=chunk_overlap,
        )

    # ── API pública ─────────────────────────────────────────────────

    def run_full_indexing(self, clear_existing: bool = True) -> IndexingResult:
        """Ejecuta el pipeline completo de indexación.

        Args:
            clear_existing: Si True, limpia la colección antes de indexar.

        Returns:
            IndexingResult con estadísticas del proceso.
        """
        start_time = time.time()
        result = IndexingResult()

        try:
            # Paso 1: Limpiar colección existente
            if clear_existing:
                logger.info("Limpiando colección existente en ChromaDB...")
                self._vs_manager.clear_collection()

            # Paso 2: Parsear documentos
            logger.info("Parseando documentos (Excel + Gold)...")
            documents = self._parser.parse_all()

            result.total_documents = len(documents)
            result.excel_documents = len(
                [d for d in documents if d.source_type == "excel"]
            )
            result.gold_documents = len(
                [d for d in documents if d.source_type == "gold"]
            )

            if not documents:
                logger.warning(
                    "No se encontraron documentos para indexar. "
                    "Verifique que existen archivos en los directorios "
                    "de Excel y Gold."
                )
                result.success = True
                result.duration_seconds = time.time() - start_time
                return result

            # Paso 3: Indexar en ChromaDB
            logger.info(
                "Indexando %d documentos en ChromaDB "
                "(%d Excel, %d Gold)...",
                result.total_documents,
                result.excel_documents,
                result.gold_documents,
            )
            result.total_chunks = self._vs_manager.index_documents(documents)

            result.success = True
            result.duration_seconds = time.time() - start_time

            logger.info(
                "Indexación completada exitosamente en %.2f segundos: "
                "%d documentos → %d chunks.",
                result.duration_seconds,
                result.total_documents,
                result.total_chunks,
            )

        except Exception as exc:
            result.success = False
            result.error = str(exc)
            result.duration_seconds = time.time() - start_time
            logger.error(
                "Error durante la indexación RAG: %s", exc, exc_info=True
            )

        return result

    def index_excel_only(self) -> IndexingResult:
        """Indexa solo las plantillas Excel (sin resultados Gold).

        Útil cuando los datos Gold aún no están calculados.

        Returns:
            IndexingResult con estadísticas.
        """
        start_time = time.time()
        result = IndexingResult()

        try:
            documents = self._parser.parse_excel_templates()
            result.total_documents = len(documents)
            result.excel_documents = len(documents)

            if documents:
                result.total_chunks = self._vs_manager.index_documents(documents)

            result.success = True
            result.duration_seconds = time.time() - start_time

        except Exception as exc:
            result.success = False
            result.error = str(exc)
            result.duration_seconds = time.time() - start_time
            logger.error("Error indexando Excel: %s", exc)

        return result

    def index_gold_only(self) -> IndexingResult:
        """Indexa solo los resultados Gold (sin plantillas Excel).

        Útil para actualizar solo los scores después de re-ejecutar el pipeline.

        Returns:
            IndexingResult con estadísticas.
        """
        start_time = time.time()
        result = IndexingResult()

        try:
            documents = self._parser.parse_gold_results()
            result.total_documents = len(documents)
            result.gold_documents = len(documents)

            if documents:
                result.total_chunks = self._vs_manager.index_documents(documents)

            result.success = True
            result.duration_seconds = time.time() - start_time

        except Exception as exc:
            result.success = False
            result.error = str(exc)
            result.duration_seconds = time.time() - start_time
            logger.error("Error indexando Gold: %s", exc)

        return result

    def get_status(self) -> dict[str, Any]:
        """Retorna el estado actual de la indexación.

        Returns:
            Diccionario con estadísticas de la colección ChromaDB.
        """
        return self._vs_manager.get_collection_stats()

    @property
    def vectorstore_manager(self) -> VectorStoreManager:
        """Acceso al gestor de vectorstore para uso externo.

        Returns:
            Instancia de VectorStoreManager.
        """
        return self._vs_manager
