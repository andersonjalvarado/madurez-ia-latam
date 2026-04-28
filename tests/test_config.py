"""Tests para ConfigManager."""

from pathlib import Path

import pytest

from src.shared.config import ConfigManager
from src.shared.exceptions import ConfigFileNotFoundError, ConfigValidationError


class TestConfigManager:
    """Tests para la carga y validación de configuración."""

    def test_load_valid_config(self, sample_config: ConfigManager) -> None:
        """Carga exitosa de configuración válida."""
        assert sample_config is not None
        assert sample_config.get_dimension_weights() is not None

    def test_dimension_weights_sum_to_one(self, sample_config: ConfigManager) -> None:
        """Los pesos de dimensiones deben sumar 1.0."""
        weights = sample_config.get_dimension_weights()
        assert abs(sum(weights.values()) - 1.0) < 0.01

    def test_get_country_name(self, sample_config: ConfigManager) -> None:
        """Resolución correcta de nombres de país."""
        assert sample_config.get_country_name("BR") == "Brasil"
        assert sample_config.get_country_name("CO") == "Colombia"

    def test_get_qualitative_mapping(self, sample_config: ConfigManager) -> None:
        """Mapeo cualitativo incluye base y especial."""
        mapping = sample_config.get_qualitative_mapping()
        assert mapping["vigente"] == 75
        assert mapping["no existe"] == 0
        assert mapping["fase 4"] == 100

    def test_get_normalization_type(self, sample_config: ConfigManager) -> None:
        """Tipos de normalización por indicador."""
        info = sample_config.get_normalization_type("GR.1.1")
        assert info["type"] == "cualitativo"
        info_it = sample_config.get_normalization_type("IT.2.1")
        assert info_it["type"] == "porcentaje_directo"

    def test_maturity_levels(self, sample_config: ConfigManager) -> None:
        """5 niveles de madurez con rangos correctos."""
        levels = sample_config.get_maturity_levels()
        assert len(levels) == 5
        assert levels[1]["name"] == "Exploratorio"
        assert levels[5]["range_max"] == 100

    def test_file_not_found_raises(self, tmp_project_dir: Path) -> None:
        """Error al cargar archivo inexistente."""
        ConfigManager.reset()
        with pytest.raises(ConfigFileNotFoundError):
            ConfigManager(tmp_project_dir / "nonexistent.yaml")

    def test_singleton_pattern(self, sample_config: ConfigManager) -> None:
        """ConfigManager implementa singleton."""
        config2 = ConfigManager()
        assert config2 is sample_config

    def test_get_subdimension_weights(self, sample_config: ConfigManager) -> None:
        """Pesos de subdimensiones para IT."""
        weights = sample_config.get_subdimension_weights("IT")
        assert len(weights) == 5
        assert weights["IT.1"] == 0.20

    def test_get_indicators_for_subdimension(self, sample_config: ConfigManager) -> None:
        """Indicadores de una subdimensión."""
        indicators = sample_config.get_indicators_for_subdimension("GR.1")
        assert indicators == ["GR.1.1", "GR.1.2", "GR.1.3"]
