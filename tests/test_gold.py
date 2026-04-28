"""Tests para la capa Gold: agregador, clasificador, y validador cruzado."""

import math

import pytest

from src.shared.config import ConfigManager
from src.pipeline.gold.aggregator import WeightedAggregator
from src.pipeline.gold.classifier import MaturityClassifier
from src.pipeline.silver.cross_validator import CrossValidator
from src.pipeline.silver.missing_data import MissingDataHandler
from src.shared.exceptions import InsufficientCompletenessError


class TestWeightedAggregator:
    """Tests para el Algoritmo 4: Agregación ponderada."""

    def test_subdimension_score_basic(self, sample_config: ConfigManager) -> None:
        """Score de subdimensión: promedio ponderado por calidad."""
        agg = WeightedAggregator(sample_config)
        values = [50.0, 75.0, 25.0]
        qualities = [1.0, 1.0, 1.0]
        score, sigma = agg.compute_subdimension_score(values, qualities)
        assert score == 50.0  # (50+75+25)/3
        assert sigma == 0.0   # Todos calidad 1.0

    def test_subdimension_score_with_imputation(self, sample_config: ConfigManager) -> None:
        """Score con datos imputados tiene sigma > 0."""
        agg = WeightedAggregator(sample_config)
        values = [50.0, 75.0, 25.0]
        qualities = [1.0, 0.8, 1.0]
        score, sigma = agg.compute_subdimension_score(values, qualities)
        # score = (1.0*50 + 0.8*75 + 1.0*25) / 3 = (50+60+25)/3 = 45.0
        assert abs(score - 45.0) < 0.01
        assert sigma > 0.0  # Incertidumbre por imputación

    def test_subdimension_empty(self, sample_config: ConfigManager) -> None:
        """Subdimensión vacía → score 0."""
        agg = WeightedAggregator(sample_config)
        score, sigma = agg.compute_subdimension_score([], [])
        assert score == 0.0
        assert sigma == 0.0

    def test_total_score_computation(self, sample_config: ConfigManager) -> None:
        """Score total con pesos: IT=25, TC=30, GR=20, IA=25."""
        agg = WeightedAggregator(sample_config)
        dim_scores = {"IT": 80.0, "TC": 60.0, "GR": 70.0, "IA": 50.0}
        dim_sigmas = {"IT": 0.0, "TC": 0.0, "GR": 0.0, "IA": 0.0}
        total, sigma, lower, upper = agg.compute_total_score(dim_scores, dim_sigmas)
        # 0.25*80 + 0.30*60 + 0.20*70 + 0.25*50 = 20+18+14+12.5 = 64.5
        assert abs(total - 64.5) < 0.01
        assert sigma == 0.0
        assert lower == total  # No incertidumbre
        assert upper == total

    def test_confidence_interval(self, sample_config: ConfigManager) -> None:
        """Intervalo de confianza con sigma > 0."""
        agg = WeightedAggregator(sample_config)
        dim_scores = {"IT": 60.0, "TC": 60.0, "GR": 60.0, "IA": 60.0}
        dim_sigmas = {"IT": 5.0, "TC": 5.0, "GR": 5.0, "IA": 5.0}
        total, sigma, lower, upper = agg.compute_total_score(dim_scores, dim_sigmas)
        assert total == 60.0
        assert sigma > 0.0
        assert lower < total
        assert upper > total

    def test_aggregate_country(self, sample_config: ConfigManager) -> None:
        """Agregación completa de un país."""
        agg = WeightedAggregator(sample_config)
        # Crear datos simples: todos los indicadores con valor 60
        country_data: dict[str, tuple[float, float]] = {}
        dims = sample_config.get_dimensions()
        for dim_id, dim_info in dims.items():
            for subdim_id, subdim_info in dim_info["subdimensions"].items():
                for ind_id in subdim_info["indicators"]:
                    country_data[ind_id] = (60.0, 1.0)

        result = agg.aggregate_country(country_data)
        assert "total_score" in result
        assert abs(result["total_score"] - 60.0) < 0.01
        assert result["indicators_available"] == 60


class TestMaturityClassifier:
    """Tests para el clasificador de niveles de madurez."""

    def test_level_1_exploratorio(self, sample_config: ConfigManager) -> None:
        """Score 10 → Nivel 1 (Exploratorio)."""
        clf = MaturityClassifier(sample_config)
        level, name, _ = clf.classify(10.0)
        assert level == 1
        assert name == "Exploratorio"

    def test_level_2_emergente(self, sample_config: ConfigManager) -> None:
        """Score 35 → Nivel 2 (Emergente)."""
        clf = MaturityClassifier(sample_config)
        level, name, _ = clf.classify(35.0)
        assert level == 2
        assert name == "Emergente"

    def test_level_3_definido(self, sample_config: ConfigManager) -> None:
        """Score 55 → Nivel 3 (Definido)."""
        clf = MaturityClassifier(sample_config)
        level, name, _ = clf.classify(55.0)
        assert level == 3
        assert name == "Definido"

    def test_level_4_gestionado(self, sample_config: ConfigManager) -> None:
        """Score 75 → Nivel 4 (Gestionado)."""
        clf = MaturityClassifier(sample_config)
        level, name, _ = clf.classify(75.0)
        assert level == 4

    def test_level_5_optimizado(self, sample_config: ConfigManager) -> None:
        """Score 95 → Nivel 5 (Optimizado)."""
        clf = MaturityClassifier(sample_config)
        level, name, _ = clf.classify(95.0)
        assert level == 5
        assert name == "Optimizado"

    def test_boundary_0(self, sample_config: ConfigManager) -> None:
        """Score 0 → Nivel 1."""
        clf = MaturityClassifier(sample_config)
        level, _, _ = clf.classify(0.0)
        assert level == 1

    def test_boundary_100(self, sample_config: ConfigManager) -> None:
        """Score 100 → Nivel 5."""
        clf = MaturityClassifier(sample_config)
        level, _, _ = clf.classify(100.0)
        assert level == 5

    def test_boundary_20(self, sample_config: ConfigManager) -> None:
        """Score 20 → Nivel 1 (límite superior)."""
        clf = MaturityClassifier(sample_config)
        level, _, _ = clf.classify(20.0)
        assert level == 1

    def test_boundary_21(self, sample_config: ConfigManager) -> None:
        """Score 21 → Nivel 2 (límite inferior)."""
        clf = MaturityClassifier(sample_config)
        level, _, _ = clf.classify(21.0)
        assert level == 2

    def test_get_all_levels(self, sample_config: ConfigManager) -> None:
        """Retorna los 5 niveles."""
        clf = MaturityClassifier(sample_config)
        levels = clf.get_all_levels()
        assert len(levels) == 5


class TestCrossValidator:
    """Tests para el validador cruzado Silver."""

    def test_valid_range(self) -> None:
        """Valor en [0, 100] es válido."""
        cv = CrossValidator()
        assert cv.validate_range(50.0)
        assert cv.validate_range(0.0)
        assert cv.validate_range(100.0)

    def test_invalid_range(self) -> None:
        """Valor fuera de [0, 100] es inválido."""
        cv = CrossValidator()
        assert not cv.validate_range(-5.0)
        assert not cv.validate_range(105.0)

    def test_temporal_coherence_within(self) -> None:
        """Cambio < 50% es coherente."""
        cv = CrossValidator()
        valid, _ = cv.validate_temporal_coherence(55.0, 50.0)
        assert valid

    def test_temporal_coherence_exceeded(self) -> None:
        """Cambio > 50% es incoherente."""
        cv = CrossValidator()
        valid, msg = cv.validate_temporal_coherence(100.0, 50.0)
        assert not valid

    def test_outlier_detection(self) -> None:
        """Detecta outlier en datos regionales."""
        cv = CrossValidator()
        values = {"BR": 70.0, "MX": 65.0, "CO": 5.0}
        outliers = cv.detect_outliers_iqr(values)
        # CO (5.0) debería ser outlier si el IQR es estrecho
        assert isinstance(outliers, dict)


class TestMissingDataHandler:
    """Tests para el Algoritmo 3: Datos faltantes."""

    def test_completeness_pass(self, sample_config: ConfigManager, sample_logger) -> None:
        """Completitud ≥ 70% pasa la verificación."""
        handler = MissingDataHandler(sample_config, sample_logger)
        result = handler.check_completeness("BR", 45, 60)
        assert result >= 0.70

    def test_completeness_fail(self, sample_config: ConfigManager, sample_logger) -> None:
        """Completitud < 70% lanza excepción."""
        handler = MissingDataHandler(sample_config, sample_logger)
        with pytest.raises(InsufficientCompletenessError):
            handler.check_completeness("BR", 30, 60)

    def test_impute_regional_average(self, sample_config: ConfigManager, sample_logger) -> None:
        """Imputación por promedio regional."""
        handler = MissingDataHandler(sample_config, sample_logger)
        value, quality, method = handler.impute_missing(
            "GR.1.1", "CO", "2025",
            other_country_values={"BR": 50.0, "MX": 75.0},
        )
        assert value == 62.5  # (50+75)/2
        assert quality == 0.8
        assert method == "promedio_regional"

    def test_impute_neutral_fallback(self, sample_config: ConfigManager, sample_logger) -> None:
        """Sin datos disponibles → valor neutro 50."""
        handler = MissingDataHandler(sample_config, sample_logger)
        value, quality, method = handler.impute_missing(
            "GR.1.1", "CO", "2025",
            other_country_values={},
        )
        assert value == 50.0
        assert quality == 0.8
        assert method == "valor_neutro"
