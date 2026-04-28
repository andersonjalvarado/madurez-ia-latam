"""
Tests unitarios para src/rag/rag_chain.py.

Utiliza mocks para Ollama y ChromaDB, verificando la lógica
de orquestación sin depender de servicios externos.
"""

from __future__ import annotations

from unittest.mock import MagicMock, patch

import pytest

from src.rag.rag_chain import RAGChain, RAGResponse


# ── Fixtures ────────────────────────────────────────────────────────


@pytest.fixture
def mock_vs_manager():
    """Mock del VectorStoreManager."""
    manager = MagicMock()
    manager.similarity_search.return_value = [
        {
            "content": "GR.1.1 - En progreso - Brasil",
            "metadata": {"country": "Brasil", "dimension": "GR"},
            "score": 0.85,
        },
        {
            "content": "Score GR Brasil: 53.06",
            "metadata": {"country": "Brasil", "dimension": "GR"},
            "score": 0.78,
        },
    ]
    manager.as_retriever.return_value = MagicMock()
    manager.get_collection_stats.return_value = {
        "collection_name": "test",
        "total_documents": 100,
    }
    manager._embeddings = None
    return manager


@pytest.fixture
def rag_chain(mock_vs_manager):
    """RAGChain con dependencias mockeadas."""
    return RAGChain(
        vectorstore_manager=mock_vs_manager,
        ollama_base_url="http://localhost:11434",
        ollama_model="mistral:7b",
    )


# ── Tests: RAGResponse ─────────────────────────────────────────────


class TestRAGResponse:
    """Tests para el dataclass RAGResponse."""

    def test_default_values(self):
        resp = RAGResponse(answer="Test")
        assert resp.answer == "Test"
        assert resp.sources == []
        assert resp.confidence == 0.0
        assert resp.query == ""

    def test_full_values(self):
        resp = RAGResponse(
            answer="Respuesta",
            sources=[{"content": "source"}],
            confidence=0.85,
            query="Pregunta",
        )
        assert resp.confidence == 0.85
        assert len(resp.sources) == 1


# ── Tests: RAGChain Init ───────────────────────────────────────────


class TestRAGChainInit:
    """Tests para la inicialización de RAGChain."""

    def test_default_params(self, mock_vs_manager):
        chain = RAGChain(vectorstore_manager=mock_vs_manager)
        assert chain._retrieval_k == 5
        assert chain._temperature == 0.1
        assert chain._llm is None  # Lazy init

    def test_custom_params(self, mock_vs_manager):
        chain = RAGChain(
            vectorstore_manager=mock_vs_manager,
            ollama_base_url="http://custom:1234",
            ollama_model="llama3.1:8b",
            retrieval_k=10,
            temperature=0.5,
        )
        assert chain._ollama_base_url == "http://custom:1234"
        assert chain._ollama_model == "llama3.1:8b"
        assert chain._retrieval_k == 10
        assert chain._temperature == 0.5

    def test_env_var_fallback(self, mock_vs_manager, monkeypatch):
        monkeypatch.setenv("OLLAMA_BASE_URL", "http://env:9999")
        monkeypatch.setenv("OLLAMA_MODEL", "env-model")

        chain = RAGChain(vectorstore_manager=mock_vs_manager)
        assert chain._ollama_base_url == "http://env:9999"
        assert chain._ollama_model == "env-model"


# ── Tests: Query validation ────────────────────────────────────────


class TestRAGChainQuery:
    """Tests para la validación de consultas."""

    def test_empty_query_raises_error(self, rag_chain):
        with pytest.raises(ValueError, match="vacía"):
            rag_chain.query("")

    def test_whitespace_query_raises_error(self, rag_chain):
        with pytest.raises(ValueError, match="vacía"):
            rag_chain.query("   ")


# ── Tests: Health check ────────────────────────────────────────────


class TestRAGChainHealthCheck:
    """Tests para la verificación de salud."""

    def test_health_check_structure(self, rag_chain):
        # Mock LLM para evitar conexión real
        rag_chain._llm = MagicMock()
        rag_chain._llm.invoke.return_value = MagicMock(content="ok")

        health = rag_chain.health_check()

        assert "ollama_url" in health
        assert "ollama_model" in health
        assert "ollama_available" in health
        assert "vectorstore_stats" in health
        assert "embeddings_loaded" in health

    def test_health_check_ollama_down(self, rag_chain):
        rag_chain._llm = MagicMock()
        rag_chain._llm.invoke.side_effect = ConnectionError("refused")

        health = rag_chain.health_check()
        assert health["ollama_available"] is False
        assert "ollama_error" in health


# ── Tests: Query with filter ───────────────────────────────────────


class TestRAGChainQueryWithFilter:
    """Tests para consultas con filtrado por metadatos."""

    def test_filter_passes_country(self, rag_chain):
        # Mock LLM
        mock_llm = MagicMock()
        mock_llm.invoke.return_value = MagicMock(content="Respuesta filtrada")
        rag_chain._llm = mock_llm

        response = rag_chain.query_with_filter(
            "Estado regulatorio", country="BR"
        )
        assert isinstance(response, RAGResponse)

        # Verify filter was passed to similarity_search
        call_kwargs = rag_chain._vs_manager.similarity_search.call_args
        assert call_kwargs[1]["filter_metadata"]["country_code"] == "BR"

    def test_filter_empty_results(self, mock_vs_manager):
        mock_vs_manager.similarity_search.return_value = []
        chain = RAGChain(vectorstore_manager=mock_vs_manager)

        response = chain.query_with_filter("Nada", country="XX")
        assert response.confidence == 0.0
        assert "No se encontraron" in response.answer
