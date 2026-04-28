"""Tests para la capa Silver: codificación cualitativa y normalización cuantitativa."""

import pytest

from src.shared.config import ConfigManager
from src.pipeline.silver.qualitative import QualitativeEncoder
from src.pipeline.silver.quantitative import QuantitativeNormalizer


class TestQualitativeEncoder:
    """Tests para el Algoritmo 1: Codificación cualitativa."""

    def test_exact_match_vigente(self, sample_config: ConfigManager) -> None:
        """'Vigente' → 75 con calidad 1.0."""
        encoder = QualitativeEncoder(sample_config)
        value, quality = encoder.normalize("Vigente", "GR.1.1")
        assert value == 75.0
        assert quality == 1.0

    def test_exact_match_no_existe(self, sample_config: ConfigManager) -> None:
        """'NO existe' → 0 con calidad 1.0."""
        encoder = QualitativeEncoder(sample_config)
        value, quality = encoder.normalize("NO existe", "GR.1.1")
        assert value == 0.0
        assert quality == 1.0

    def test_exact_match_en_progreso(self, sample_config: ConfigManager) -> None:
        """'En progreso' → 50 con calidad 1.0."""
        encoder = QualitativeEncoder(sample_config)
        value, quality = encoder.normalize("En progreso", "GR.1.1")
        assert value == 50.0
        assert quality == 1.0

    def test_special_mapping_fase_4(self, sample_config: ConfigManager) -> None:
        """'Fase 4' → 100."""
        encoder = QualitativeEncoder(sample_config)
        value, quality = encoder.normalize("Fase 4", "IT.5.2")
        assert value == 100.0

    def test_special_mapping_fase_1(self, sample_config: ConfigManager) -> None:
        """'Fase 1' → 25."""
        encoder = QualitativeEncoder(sample_config)
        value, quality = encoder.normalize("Fase 1", "IT.5.2")
        assert value == 25.0

    def test_case_insensitive(self, sample_config: ConfigManager) -> None:
        """Coincidencia insensible a mayúsculas."""
        encoder = QualitativeEncoder(sample_config)
        v1, _ = encoder.normalize("VIGENTE", "GR.1.1")
        v2, _ = encoder.normalize("vigente", "GR.1.1")
        assert v1 == v2 == 75.0

    def test_fuzzy_match_penalty(self, sample_config: ConfigManager) -> None:
        """Coincidencia fuzzy penaliza calidad a 0.8."""
        encoder = QualitativeEncoder(sample_config)
        _, quality = encoder.normalize("Vigent", "GR.1.1")  # typo
        assert quality == 0.8

    def test_empty_value(self, sample_config: ConfigManager) -> None:
        """Valor vacío → 0 con calidad 0.8."""
        encoder = QualitativeEncoder(sample_config)
        value, quality = encoder.normalize("", "GR.1.1")
        assert value == 0.0
        assert quality == 0.8

    def test_none_value(self, sample_config: ConfigManager) -> None:
        """None → 0 con calidad 0.8."""
        encoder = QualitativeEncoder(sample_config)
        value, quality = encoder.normalize(None, "GR.1.1")
        assert value == 0.0
        assert quality == 0.8

    def test_all_maturity_states(self, sample_config: ConfigManager) -> None:
        """Todos los estados base del OE1 se mapean correctamente."""
        encoder = QualitativeEncoder(sample_config)
        expected = {
            "Inexistente": 0, "Propuesto": 25, "Contemplada": 25,
            "En progreso": 50, "Vigente": 75, "Implementado": 75,
            "Maduro": 100, "Avanzado": 100,
        }
        for text, expected_val in expected.items():
            val, _ = encoder.normalize(text, "GR.1.1")
            assert val == expected_val, f"'{text}' debería ser {expected_val}, obtuvo {val}"

    def test_can_handle(self, sample_config: ConfigManager) -> None:
        """can_handle retorna True para 'cualitativo'."""
        encoder = QualitativeEncoder(sample_config)
        assert encoder.can_handle("cualitativo")
        assert not encoder.can_handle("cuantitativo")


class TestQuantitativeNormalizer:
    """Tests para el Algoritmo 2: Normalización cuantitativa."""

    def test_percentage_direct(self, sample_config: ConfigManager) -> None:
        """Porcentaje directo: valor se conserva."""
        normalizer = QuantitativeNormalizer(sample_config)
        value, q = normalizer.normalize(85.5, "IT.2.1")
        assert value == 85.5
        assert q == 1.0

    def test_percentage_clamp_above_100(self, sample_config: ConfigManager) -> None:
        """Porcentaje > 100 se clampea."""
        normalizer = QuantitativeNormalizer(sample_config)
        value, _ = normalizer.normalize(120.0, "IT.2.1")
        assert value == 100.0

    def test_index_passthrough(self, sample_config: ConfigManager) -> None:
        """Índice 0-100: pass-through."""
        normalizer = QuantitativeNormalizer(sample_config)
        value, _ = normalizer.normalize(69.3, "IT.5.1")
        assert value == 69.3

    def test_absolute_minmax(self, sample_config: ConfigManager) -> None:
        """Cantidad absoluta: normalización min-max."""
        normalizer = QuantitativeNormalizer(sample_config)
        value, _ = normalizer.normalize(
            50.0, "IT.1.1", all_values=[10.0, 50.0, 100.0]
        )
        # (50 - 10) / (100 - 10) * 100 = 44.44
        assert abs(value - 44.44) < 0.5

    def test_absolute_all_equal(self, sample_config: ConfigManager) -> None:
        """Cantidad absoluta: todos iguales → 50."""
        normalizer = QuantitativeNormalizer(sample_config)
        value, _ = normalizer.normalize(
            42.0, "IT.1.1", all_values=[42.0, 42.0, 42.0]
        )
        assert value == 50.0

    def test_ranking_inverse(self, sample_config: ConfigManager) -> None:
        """Ranking inverso: posición 50/133 → ~62.4."""
        normalizer = QuantitativeNormalizer(sample_config)
        value, _ = normalizer.normalize(50.0, "IA.1.3")
        assert 60.0 < value < 65.0

    def test_inverted_scale(self, sample_config: ConfigManager) -> None:
        """Escala invertida: 3/10 → 70."""
        normalizer = QuantitativeNormalizer(sample_config)
        value, _ = normalizer.normalize(3.0, "TC.4.2")
        assert value == 70.0

    def test_currency_minmax(self, sample_config: ConfigManager) -> None:
        """Moneda USD: min-max regional."""
        normalizer = QuantitativeNormalizer(sample_config)
        value, _ = normalizer.normalize(
            500.0, "IA.3.1", all_values=[100.0, 500.0, 1000.0]
        )
        # (500 - 100) / (1000 - 100) * 100 = 44.44
        assert abs(value - 44.44) < 0.5

    def test_none_value_returns_zero(self, sample_config: ConfigManager) -> None:
        """None → 0.0."""
        normalizer = QuantitativeNormalizer(sample_config)
        value, _ = normalizer.normalize(None, "IT.2.1")
        assert value == 0.0

    def test_result_always_in_range(self, sample_config: ConfigManager) -> None:
        """Resultado siempre en [0, 100]."""
        normalizer = QuantitativeNormalizer(sample_config)
        for v in [-50, 0, 50, 150, 999]:
            value, _ = normalizer.normalize(float(v), "IT.2.1")
            assert 0.0 <= value <= 100.0

    def test_can_handle(self, sample_config: ConfigManager) -> None:
        """can_handle retorna True para 'cuantitativo'."""
        normalizer = QuantitativeNormalizer(sample_config)
        assert normalizer.can_handle("cuantitativo")
        assert not normalizer.can_handle("cualitativo")
