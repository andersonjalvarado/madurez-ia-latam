"""
Tests unitarios para src/rag/indexer.py.

Verifica la coordinación del pipeline de indexación con mocks
para DocumentParser y VectorStoreManager.
"""

from __future__ import annotations

from unittest.mock import MagicMock, patch

import pytest

from src.rag.document_parser import ParsedDocument
from src.rag.indexer import IndexingResult, RAGIndexer


# ── Fixtures ────────────────────────────────────────────────────────


@pytest.fixture
def mock_documents() -> list[ParsedDocument]:
    """Documentos de prueba."""
    return [
        ParsedDocument(
            text="Doc Excel 1",
            metadata={"country": "Brasil"},
            source_type="excel",
        ),
        ParsedDocument(
            text="Doc Gold 1",
            metadata={"country": "Brasil"},
            source_type="gold",
        ),
    ]


# ── Tests: IndexingResult ──────────────────────────────────────────


class TestIndexingResult:
    """Tests para el dataclass IndexingResult."""

    def test_default_values(self):
        result = IndexingResult()
        assert result.total_documents == 0
        assert result.total_chunks == 0
        assert result.success is True
        assert result.error == ""

    def test_custom_values(self):
        result = IndexingResult(
            total_documents=10,
            total_chunks=50,
            excel_documents=7,
            gold_documents=3,
            duration_seconds=5.5,
        )
        assert result.total_documents == 10
        assert result.excel_documents == 7
        assert result.gold_documents == 3


# ── Tests: RAGIndexer ──────────────────────────────────────────────


class TestRAGIndexer:
    """Tests para el coordinador de indexación RAG."""

    @patch("src.rag.indexer.VectorStoreManager")
    @patch("src.rag.indexer.DocumentParser")
    def test_run_full_indexing_success(self, MockParser, MockVS, mock_documents):
        mock_parser = MockParser.return_value
        mock_parser.parse_all.return_value = mock_documents

        mock_vs = MockVS.return_value
        mock_vs.index_documents.return_value = 5
        mock_vs.clear_collection.return_value = None

        indexer = RAGIndexer()
        result = indexer.run_full_indexing(clear_existing=True)

        assert result.success is True
        assert result.total_documents == 2
        assert result.total_chunks == 5
        assert result.excel_documents == 1
        assert result.gold_documents == 1
        assert result.duration_seconds > 0
        mock_vs.clear_collection.assert_called_once()

    @patch("src.rag.indexer.VectorStoreManager")
    @patch("src.rag.indexer.DocumentParser")
    def test_run_full_indexing_no_clear(self, MockParser, MockVS, mock_documents):
        mock_parser = MockParser.return_value
        mock_parser.parse_all.return_value = mock_documents
        mock_vs = MockVS.return_value
        mock_vs.index_documents.return_value = 3

        indexer = RAGIndexer()
        result = indexer.run_full_indexing(clear_existing=False)

        assert result.success is True
        mock_vs.clear_collection.assert_not_called()

    @patch("src.rag.indexer.VectorStoreManager")
    @patch("src.rag.indexer.DocumentParser")
    def test_run_full_indexing_empty_docs(self, MockParser, MockVS):
        mock_parser = MockParser.return_value
        mock_parser.parse_all.return_value = []

        indexer = RAGIndexer()
        result = indexer.run_full_indexing()

        assert result.success is True
        assert result.total_documents == 0
        assert result.total_chunks == 0

    @patch("src.rag.indexer.VectorStoreManager")
    @patch("src.rag.indexer.DocumentParser")
    def test_run_full_indexing_error(self, MockParser, MockVS):
        mock_parser = MockParser.return_value
        mock_parser.parse_all.side_effect = RuntimeError("Parse error")

        indexer = RAGIndexer()
        result = indexer.run_full_indexing()

        assert result.success is False
        assert "Parse error" in result.error

    @patch("src.rag.indexer.VectorStoreManager")
    @patch("src.rag.indexer.DocumentParser")
    def test_index_excel_only(self, MockParser, MockVS, mock_documents):
        mock_parser = MockParser.return_value
        mock_parser.parse_excel_templates.return_value = [mock_documents[0]]
        mock_vs = MockVS.return_value
        mock_vs.index_documents.return_value = 2

        indexer = RAGIndexer()
        result = indexer.index_excel_only()

        assert result.success is True
        assert result.excel_documents == 1
        assert result.gold_documents == 0

    @patch("src.rag.indexer.VectorStoreManager")
    @patch("src.rag.indexer.DocumentParser")
    def test_index_gold_only(self, MockParser, MockVS, mock_documents):
        mock_parser = MockParser.return_value
        mock_parser.parse_gold_results.return_value = [mock_documents[1]]
        mock_vs = MockVS.return_value
        mock_vs.index_documents.return_value = 1

        indexer = RAGIndexer()
        result = indexer.index_gold_only()

        assert result.success is True
        assert result.gold_documents == 1
        assert result.excel_documents == 0

    @patch("src.rag.indexer.VectorStoreManager")
    @patch("src.rag.indexer.DocumentParser")
    def test_get_status(self, MockParser, MockVS):
        mock_vs = MockVS.return_value
        mock_vs.get_collection_stats.return_value = {
            "collection_name": "test",
            "total_documents": 42,
        }

        indexer = RAGIndexer()
        status = indexer.get_status()

        assert status["total_documents"] == 42

    @patch("src.rag.indexer.VectorStoreManager")
    @patch("src.rag.indexer.DocumentParser")
    def test_vectorstore_manager_property(self, MockParser, MockVS):
        mock_vs = MockVS.return_value
        indexer = RAGIndexer()
        assert indexer.vectorstore_manager is mock_vs
