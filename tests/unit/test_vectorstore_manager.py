"""
Tests unitarios para src/rag/vectorstore_manager.py.

Utiliza mocks para ChromaDB y sentence-transformers dado que son
dependencias pesadas que no deben ejecutarse en CI/CD.
"""

from __future__ import annotations

from unittest.mock import MagicMock, patch

import pytest

from src.rag.document_parser import ParsedDocument
from src.rag.vectorstore_manager import (
    DEFAULT_CHUNK_OVERLAP,
    DEFAULT_CHUNK_SIZE,
    DEFAULT_COLLECTION_NAME,
    DEFAULT_EMBEDDING_MODEL,
    VectorStoreManager,
)


# ── Fixtures ────────────────────────────────────────────────────────


@pytest.fixture
def sample_documents() -> list[ParsedDocument]:
    """Documentos de prueba para indexación."""
    return [
        ParsedDocument(
            text="Indicador GR.1.1 - Ley/marco regulatorio IA\nPaís: Brasil\nValor: En progreso",
            metadata={"country": "Brasil", "dimension": "GR", "indicator_id": "GR.1.1"},
            source_type="excel",
        ),
        ParsedDocument(
            text="Score total de madurez IA para Brasil: 42.61\nNivel: Definido",
            metadata={"country": "Brasil", "level": "total"},
            source_type="gold",
        ),
    ]


# ── Tests ───────────────────────────────────────────────────────────


class TestVectorStoreManagerInit:
    """Tests para la inicialización del VectorStoreManager."""

    def test_default_values(self):
        manager = VectorStoreManager()
        assert manager._collection_name == DEFAULT_COLLECTION_NAME
        assert manager._chunk_size == DEFAULT_CHUNK_SIZE
        assert manager._chunk_overlap == DEFAULT_CHUNK_OVERLAP

    def test_custom_values(self):
        manager = VectorStoreManager(
            persist_dir="/custom/path",
            embedding_model="custom-model",
            collection_name="test_collection",
            chunk_size=1000,
            chunk_overlap=100,
        )
        assert manager._persist_dir == "/custom/path"
        assert manager._embedding_model_name == "custom-model"
        assert manager._collection_name == "test_collection"
        assert manager._chunk_size == 1000
        assert manager._chunk_overlap == 100

    def test_env_var_fallback(self, monkeypatch):
        monkeypatch.setenv("CHROMA_PERSIST_DIR", "/env/path")
        monkeypatch.setenv("EMBEDDING_MODEL", "env-model")
        manager = VectorStoreManager()
        assert manager._persist_dir == "/env/path"
        assert manager._embedding_model_name == "env-model"

    def test_lazy_initialization(self):
        manager = VectorStoreManager()
        assert manager._embeddings is None
        assert manager._vectorstore is None


class TestVectorStoreManagerStats:
    """Tests para estadísticas de la colección."""

    @patch.object(VectorStoreManager, "vectorstore", new_callable=lambda: property(lambda self: MagicMock()))
    def test_get_collection_stats(self):
        manager = VectorStoreManager(persist_dir="/tmp/test_vs")
        stats = manager.get_collection_stats()
        assert "collection_name" in stats
        assert "persist_dir" in stats
        assert "chunk_size" in stats
        assert stats["collection_name"] == DEFAULT_COLLECTION_NAME
        assert stats["chunk_size"] == DEFAULT_CHUNK_SIZE


class TestVectorStoreManagerTextSplitter:
    """Tests para la segmentación de texto."""

    def test_text_splitter_configuration(self):
        manager = VectorStoreManager(chunk_size=200, chunk_overlap=20)
        splitter = manager._text_splitter

        text = "A " * 300  # Texto largo
        chunks = splitter.split_text(text)
        assert len(chunks) > 1  # Debe dividirse

    def test_text_splitter_short_text(self):
        manager = VectorStoreManager()
        splitter = manager._text_splitter

        text = "Texto corto que no necesita segmentación."
        chunks = splitter.split_text(text)
        assert len(chunks) == 1

    def test_text_splitter_preserves_content(self):
        manager = VectorStoreManager(chunk_size=50, chunk_overlap=10)
        splitter = manager._text_splitter

        text = "Primera oración. Segunda oración. Tercera oración."
        chunks = splitter.split_text(text)

        # Todo el contenido debe estar representado
        combined = " ".join(chunks)
        assert "Primera" in combined
        assert "Tercera" in combined


class TestVectorStoreManagerIndexDocuments:
    """Tests para la indexación de documentos (con mocks)."""

    @patch.object(VectorStoreManager, "vectorstore", new_callable=lambda: property(lambda self: MagicMock()))
    def test_index_empty_raises_error(self):
        manager = VectorStoreManager()
        with pytest.raises(ValueError, match="vacía"):
            manager.index_documents([])

    def test_index_documents_segments_correctly(self, sample_documents):
        manager = VectorStoreManager(chunk_size=100, chunk_overlap=10)
        splitter = manager._text_splitter

        # Verificar que los documentos se segmentan
        for doc in sample_documents:
            chunks = splitter.split_text(doc.text)
            assert len(chunks) >= 1


class TestVectorStoreManagerSimilaritySearch:
    """Tests para la búsqueda por similitud (con mocks)."""

    def test_similarity_search_format(self):
        """Verifica que el formato de respuesta de similarity_search es correcto."""
        manager = VectorStoreManager()

        # Mock del vectorstore
        mock_doc = MagicMock()
        mock_doc.page_content = "Contenido de prueba"
        mock_doc.metadata = {"country": "Brasil"}

        mock_vs = MagicMock()
        mock_vs.similarity_search_with_relevance_scores.return_value = [
            (mock_doc, 0.85)
        ]

        manager._vectorstore = mock_vs

        results = manager.similarity_search("test query", k=1)
        assert len(results) == 1
        assert results[0]["content"] == "Contenido de prueba"
        assert results[0]["score"] == 0.85
        assert results[0]["metadata"]["country"] == "Brasil"
