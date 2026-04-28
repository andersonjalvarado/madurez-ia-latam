"""
Tests unitarios para src/rag/document_parser.py.

Verifica la extracción de documentos desde plantillas Excel y
resultados Gold, incluyendo edge cases y datos parciales.
"""

from __future__ import annotations

import json
import tempfile
from pathlib import Path

import openpyxl
import pytest

from src.rag.document_parser import (
    DIMENSION_NAMES,
    EXCEL_FIELD_ROWS,
    DocumentParser,
    ParsedDocument,
)


# ── Fixtures ────────────────────────────────────────────────────────


@pytest.fixture
def tmp_dirs():
    """Crea directorios temporales para Excel y Gold."""
    with tempfile.TemporaryDirectory() as tmpdir:
        excel_dir = Path(tmpdir) / "excel"
        gold_dir = Path(tmpdir) / "gold"
        excel_dir.mkdir()
        gold_dir.mkdir()
        yield excel_dir, gold_dir


@pytest.fixture
def sample_excel(tmp_dirs):
    """Crea un archivo Excel de prueba con formato OE2."""
    excel_dir, _ = tmp_dirs
    wb = openpyxl.Workbook()
    ws = wb.active
    ws.title = "GR.1.1"

    # Llenar campos según EXCEL_FIELD_ROWS (columna B = col 2)
    ws.cell(row=1, column=2, value="GR.1.1")
    ws.cell(row=2, column=2, value="Ley/marco regulatorio IA")
    ws.cell(row=3, column=2, value="Brasil")
    ws.cell(row=4, column=2, value="En progreso")
    ws.cell(row=5, column=2, value="Estado legislativo")
    ws.cell(row=6, column=2, value="Senado Federal BR")
    ws.cell(row=7, column=2, value="https://senado.gov.br")
    ws.cell(row=8, column=2, value="2024")
    ws.cell(row=9, column=2, value="2026-01-24")
    ws.cell(row=10, column=2, value="Cualitativo")
    ws.cell(row=11, column=2, value="100%")
    ws.cell(row=12, column=2, value="PL 2338/2023 aprobado por Senado")
    ws.cell(row=13, column=2, value="Anderson Alvarado")
    ws.cell(row=14, column=2, value="Tutor")

    # Agregar segunda hoja
    ws2 = wb.create_sheet("GR.1.2")
    ws2.cell(row=1, column=2, value="GR.1.2")
    ws2.cell(row=2, column=2, value="Estrategia nacional IA")
    ws2.cell(row=3, column=2, value="Brasil")
    ws2.cell(row=4, column=2, value="Vigente")
    ws2.cell(row=6, column=2, value="Gobierno Federal")

    filepath = excel_dir / "GR_Brasil.xlsx"
    wb.save(filepath)
    wb.close()
    return filepath


@pytest.fixture
def sample_gold(tmp_dirs):
    """Crea archivos Gold JSON de prueba."""
    _, gold_dir = tmp_dirs

    # gold_scores_total.json
    total_data = [
        {
            "pais": "Brasil",
            "pais_id": "BR",
            "score": 42.61,
            "score_lower": 38.51,
            "score_upper": 46.71,
            "nivel_madurez": 3,
            "nombre_nivel": "Definido",
        }
    ]
    (gold_dir / "gold_scores_total.json").write_text(
        json.dumps(total_data, ensure_ascii=False), encoding="utf-8"
    )

    # gold_scores_dimension.json
    dim_data = [
        {
            "pais": "Brasil",
            "pais_id": "BR",
            "dimension_id": "GR",
            "score": 53.06,
            "score_lower": 49.0,
            "score_upper": 57.12,
        }
    ]
    (gold_dir / "gold_scores_dimension.json").write_text(
        json.dumps(dim_data, ensure_ascii=False), encoding="utf-8"
    )

    # gold_scores_subdimension.json
    subdim_data = [
        {
            "pais": "Brasil",
            "pais_id": "BR",
            "subdimension_id": "GR.1",
            "nombre": "Marco Regulatorio IA",
            "score": 50.0,
        }
    ]
    (gold_dir / "gold_scores_subdimension.json").write_text(
        json.dumps(subdim_data, ensure_ascii=False), encoding="utf-8"
    )

    return gold_dir


# ── Tests: ParsedDocument ───────────────────────────────────────────


class TestParsedDocument:
    """Tests para el dataclass ParsedDocument."""

    def test_creation_with_defaults(self):
        doc = ParsedDocument(text="Test text")
        assert doc.text == "Test text"
        assert doc.metadata == {}
        assert doc.source_type == "excel"

    def test_creation_with_metadata(self):
        doc = ParsedDocument(
            text="Hello",
            metadata={"country": "Brasil"},
            source_type="gold",
        )
        assert doc.metadata["country"] == "Brasil"
        assert doc.source_type == "gold"


# ── Tests: Excel parsing ───────────────────────────────────────────


class TestDocumentParserExcel:
    """Tests para el parseo de plantillas Excel."""

    def test_parse_excel_templates(self, tmp_dirs, sample_excel):
        excel_dir, gold_dir = tmp_dirs
        parser = DocumentParser(excel_dir=excel_dir, gold_dir=gold_dir)
        docs = parser.parse_excel_templates()

        assert len(docs) == 2  # 2 hojas
        assert all(d.source_type == "excel" for d in docs)

    def test_excel_document_content(self, tmp_dirs, sample_excel):
        excel_dir, gold_dir = tmp_dirs
        parser = DocumentParser(excel_dir=excel_dir, gold_dir=gold_dir)
        docs = parser.parse_excel_templates()

        doc = docs[0]
        assert "GR.1.1" in doc.text
        assert "Brasil" in doc.text
        assert "En progreso" in doc.text
        assert "Senado Federal BR" in doc.text

    def test_excel_metadata(self, tmp_dirs, sample_excel):
        excel_dir, gold_dir = tmp_dirs
        parser = DocumentParser(excel_dir=excel_dir, gold_dir=gold_dir)
        docs = parser.parse_excel_templates()

        meta = docs[0].metadata
        assert meta["country"] == "Brasil"
        assert meta["country_code"] == "BR"
        assert meta["dimension"] == "GR"
        assert meta["indicator_id"] == "GR.1.1"
        assert meta["subdimension"] == "GR.1"

    def test_empty_excel_dir(self, tmp_dirs):
        excel_dir, gold_dir = tmp_dirs
        parser = DocumentParser(excel_dir=excel_dir, gold_dir=gold_dir)
        docs = parser.parse_excel_templates()
        assert docs == []

    def test_nonexistent_dir(self):
        parser = DocumentParser(
            excel_dir="/nonexistent/path",
            gold_dir="/nonexistent/path",
        )
        docs = parser.parse_excel_templates()
        assert docs == []


# ── Tests: Gold parsing ────────────────────────────────────────────


class TestDocumentParserGold:
    """Tests para el parseo de resultados Gold."""

    def test_parse_gold_total(self, tmp_dirs, sample_gold):
        _, gold_dir = tmp_dirs
        parser = DocumentParser(excel_dir="/tmp", gold_dir=gold_dir)
        docs = parser.parse_gold_results()

        total_docs = [d for d in docs if "gold_total" in d.metadata.get("source_type", "")]
        assert len(total_docs) >= 1
        assert "42.61" in total_docs[0].text
        assert "Definido" in total_docs[0].text

    def test_parse_gold_dimension(self, tmp_dirs, sample_gold):
        _, gold_dir = tmp_dirs
        parser = DocumentParser(excel_dir="/tmp", gold_dir=gold_dir)
        docs = parser.parse_gold_results()

        dim_docs = [d for d in docs if d.metadata.get("source_type") == "gold_dimension"]
        assert len(dim_docs) >= 1
        assert "GR" in dim_docs[0].metadata["dimension"]

    def test_parse_gold_subdimension(self, tmp_dirs, sample_gold):
        _, gold_dir = tmp_dirs
        parser = DocumentParser(excel_dir="/tmp", gold_dir=gold_dir)
        docs = parser.parse_gold_results()

        subdim_docs = [d for d in docs if d.metadata.get("source_type") == "gold_subdimension"]
        assert len(subdim_docs) >= 1
        assert "GR.1" in subdim_docs[0].metadata["subdimension"]

    def test_parse_all_combined(self, tmp_dirs, sample_excel, sample_gold):
        excel_dir, gold_dir = tmp_dirs
        parser = DocumentParser(excel_dir=excel_dir, gold_dir=gold_dir)
        docs = parser.parse_all()

        excel_count = len([d for d in docs if d.source_type == "excel"])
        gold_count = len([d for d in docs if d.source_type == "gold"])

        assert excel_count == 2
        assert gold_count >= 3  # total + dimension + subdimension
        assert len(docs) == excel_count + gold_count


# ── Tests: Utilidades ───────────────────────────────────────────────


class TestDocumentParserUtils:
    """Tests para métodos utilitarios."""

    def test_country_to_code_brasil(self):
        assert DocumentParser._country_to_code("Brasil") == "BR"

    def test_country_to_code_mexico(self):
        assert DocumentParser._country_to_code("México") == "MX"
        assert DocumentParser._country_to_code("Mexico") == "MX"

    def test_country_to_code_colombia(self):
        assert DocumentParser._country_to_code("Colombia") == "CO"

    def test_country_to_code_unknown(self):
        assert DocumentParser._country_to_code("Chile") == ""

    def test_country_to_code_case_insensitive(self):
        assert DocumentParser._country_to_code("BRASIL") == "BR"
        assert DocumentParser._country_to_code("brasil") == "BR"


class TestDimensionNames:
    """Tests para el mapeo de dimensiones."""

    def test_all_dimensions_present(self):
        assert "IT" in DIMENSION_NAMES
        assert "TC" in DIMENSION_NAMES
        assert "GR" in DIMENSION_NAMES
        assert "IA" in DIMENSION_NAMES
        assert len(DIMENSION_NAMES) == 4
