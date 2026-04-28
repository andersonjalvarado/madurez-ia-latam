"""Tests para la capa Bronze: validación y engine."""

from pathlib import Path
from typing import Any

import pytest

from src.pipeline.bronze.validator import BronzeValidator
from src.pipeline.bronze.typifier import Typifier
from src.shared.config import ConfigManager
from src.shared.exceptions import ExcelStructureError, InvalidIndicatorCodeError


class TestBronzeValidator:
    """Tests para el validador estructural Bronze."""

    def setup_method(self) -> None:
        self.validator = BronzeValidator()

    def test_valid_record(self) -> None:
        """Registro válido no genera errores."""
        record = {
            "Código Indicador": "GR.1.1",
            "Nombre Indicador": "Ley IA",
            "País": "Brasil",
            "Valor Numérico": "En progreso",
            "Unidad de Medida": "Estado",
            "Fuente Primaria": "Senado",
            "URL Exacta": "https://example.com",
            "Año/Período Dato": "2025",
            "Fecha Recolección": "2026-01-01",
            "Tipo de Dato": "Primario",
            "Completitud": 1.0,
            "Observaciones": "",
            "Recolectado Por": "Test",
            "Verificado Por": "",
        }
        warnings = self.validator.validate_record(record)
        assert isinstance(warnings, list)

    def test_missing_mandatory_field_raises(self) -> None:
        """Falta campo obligatorio lanza ExcelStructureError."""
        record = {
            "Código Indicador": "GR.1.1",
            "Nombre Indicador": "Test",
            # Falta País, Valor Numérico, Fuente Primaria
        }
        with pytest.raises(ExcelStructureError):
            self.validator.validate_record(record, "test.xlsx", "GR.1.1")

    def test_invalid_indicator_code_raises(self) -> None:
        """Código de indicador inválido lanza error."""
        record = {
            "Código Indicador": "INVALID",
            "País": "Brasil",
            "Valor Numérico": "75",
            "Fuente Primaria": "Test",
        }
        with pytest.raises(InvalidIndicatorCodeError):
            self.validator.validate_record(record)

    def test_completitud_out_of_range_warning(self) -> None:
        """Completitud fuera de [0,1] genera advertencia."""
        record = {
            "Código Indicador": "GR.1.1",
            "País": "Brasil",
            "Valor Numérico": "75",
            "Fuente Primaria": "Test",
            "Completitud": 150.0,
        }
        warnings = self.validator.validate_record(record)
        assert any("Completitud" in w for w in warnings)


class TestTypifier:
    """Tests para el tipificador automático."""

    def test_qualitative_from_config(self, sample_config: ConfigManager) -> None:
        """Indicador cualitativo por configuración."""
        typifier = Typifier(sample_config)
        assert typifier.classify("GR.1.1", "Vigente") == "cualitativo"

    def test_quantitative_from_config(self, sample_config: ConfigManager) -> None:
        """Indicador cuantitativo por configuración."""
        typifier = Typifier(sample_config)
        assert typifier.classify("IT.2.1", "85.5") == "cuantitativo"

    def test_heuristic_numeric(self, sample_config: ConfigManager) -> None:
        """Valor numérico se clasifica como cuantitativo."""
        typifier = Typifier(sample_config)
        # Para un indicador no en config, el heurístico detecta número
        assert typifier.classify("XX.9.9", "42.5") == "cuantitativo"

    def test_heuristic_text(self, sample_config: ConfigManager) -> None:
        """Valor textual se clasifica como cualitativo."""
        typifier = Typifier(sample_config)
        assert typifier.classify("XX.9.9", "En progreso") == "cualitativo"
