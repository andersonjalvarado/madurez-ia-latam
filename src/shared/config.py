"""
Gestor de configuración del modelo (Single Responsibility Principle).

Carga y valida el archivo YAML de configuración, proporcionando
acceso tipado a pesos AHP, mapeos cualitativos, tipos de
normalización, umbrales de madurez y rutas del proyecto.
"""

from __future__ import annotations

import os
from pathlib import Path
from typing import Any

import yaml

from src.shared.constants import (
    COMPLETENESS_THRESHOLD,
    CONFIDENCE_Z_SCORE,
    QUALITY_FACTOR_IMPUTED,
    SCORE_MAX,
    SCORE_MIN,
)
from src.shared.exceptions import (
    ConfigFileNotFoundError,
    ConfigValidationError,
)


class ConfigManager:
    """Gestiona la configuración central del modelo de madurez.

    Lee ``config/model_config.yaml`` y expone métodos tipados para
    acceder a cada sección de la configuración.  Implementa el
    patrón Singleton para evitar lecturas múltiples del disco.

    Attributes:
        _instance: Instancia singleton.
        _config: Diccionario con la configuración completa.
        _config_path: Ruta al archivo YAML.
    """

    _instance: ConfigManager | None = None
    _config: dict[str, Any]
    _config_path: Path

    def __new__(cls, config_path: str | Path | None = None) -> ConfigManager:
        if cls._instance is None:
            cls._instance = super().__new__(cls)
            cls._instance._initialized = False  # type: ignore[attr-defined]
        return cls._instance

    def __init__(self, config_path: str | Path | None = None) -> None:
        if self._initialized:  # type: ignore[attr-defined]
            return
        if config_path is None:
            config_path = Path(__file__).resolve().parents[2] / "config" / "model_config.yaml"
        self._config_path = Path(config_path)
        self._config = self._load()
        self._validate()
        self._initialized = True  # type: ignore[attr-defined]

    @classmethod
    def reset(cls) -> None:
        """Resetea el singleton (útil para testing)."""
        cls._instance = None

    # ---- Carga y validación ----

    def _load(self) -> dict[str, Any]:
        """Carga el archivo YAML.

        Returns:
            Diccionario con la configuración.

        Raises:
            ConfigFileNotFoundError: Si el archivo no existe.
        """
        if not self._config_path.exists():
            raise ConfigFileNotFoundError(
                f"Archivo de configuración no encontrado: {self._config_path}"
            )
        with open(self._config_path, "r", encoding="utf-8") as f:
            return yaml.safe_load(f)

    def _validate(self) -> None:
        """Valida las secciones requeridas de la configuración.

        Raises:
            ConfigValidationError: Si falta alguna sección crítica.
        """
        required_sections = ["dimensions", "maturity_levels", "qualitative_mapping", "normalization_types"]
        for section in required_sections:
            if section not in self._config:
                raise ConfigValidationError(
                    f"Sección requerida '{section}' no encontrada en la configuración"
                )
        # Validar que los pesos de dimensiones sumen ~1.0
        weights = [d["weight"] for d in self._config["dimensions"].values()]
        weight_sum = sum(weights)
        if abs(weight_sum - 1.0) > 0.01:
            raise ConfigValidationError(
                f"Los pesos de dimensiones suman {weight_sum:.4f}, no 1.0"
            )

    # ---- Acceso a configuración de países ----

    def get_countries(self) -> dict[str, dict[str, str]]:
        """Retorna la configuración de países.

        Returns:
            Dict con country_id -> {name, iso_code, region}.
        """
        return self._config.get("countries", {})

    def get_country_name(self, country_id: str) -> str:
        """Retorna el nombre de un país.

        Args:
            country_id: Código del país (BR, MX, CO).

        Returns:
            Nombre del país.
        """
        return self._config["countries"][country_id]["name"]

    # ---- Acceso a configuración de dimensiones y pesos ----

    def get_dimensions(self) -> dict[str, dict[str, Any]]:
        """Retorna la configuración completa de dimensiones.

        Returns:
            Dict con dimension_id -> {name, weight, subdimensions}.
        """
        return self._config["dimensions"]

    def get_dimension_weight(self, dimension_id: str) -> float:
        """Retorna el peso AHP de una dimensión.

        Args:
            dimension_id: Código de dimensión (IT, TC, GR, IA).

        Returns:
            Peso AHP (ej: 0.25 para IT).
        """
        return float(self._config["dimensions"][dimension_id]["weight"])

    def get_dimension_weights(self) -> dict[str, float]:
        """Retorna todos los pesos AHP de dimensiones.

        Returns:
            Dict dimension_id -> peso.
        """
        return {
            dim_id: float(dim["weight"])
            for dim_id, dim in self._config["dimensions"].items()
        }

    def get_subdimensions(self, dimension_id: str) -> dict[str, dict[str, Any]]:
        """Retorna las subdimensiones de una dimensión.

        Args:
            dimension_id: Código de dimensión.

        Returns:
            Dict subdimension_id -> {name, weight_local, indicators}.
        """
        return self._config["dimensions"][dimension_id]["subdimensions"]

    def get_subdimension_weight(self, subdimension_id: str) -> float:
        """Retorna el peso local de una subdimensión.

        Args:
            subdimension_id: Código de subdimensión (ej: "IT.1").

        Returns:
            Peso local dentro de la dimensión.
        """
        dim_id = subdimension_id.split(".")[0]
        return float(
            self._config["dimensions"][dim_id]["subdimensions"][subdimension_id]["weight_local"]
        )

    def get_subdimension_weights(self, dimension_id: str) -> dict[str, float]:
        """Retorna los pesos locales de todas las subdimensiones de una dimensión.

        Args:
            dimension_id: Código de dimensión.

        Returns:
            Dict subdimension_id -> peso_local.
        """
        subdims = self._config["dimensions"][dimension_id]["subdimensions"]
        return {sid: float(s["weight_local"]) for sid, s in subdims.items()}

    def get_indicators_for_subdimension(self, subdimension_id: str) -> list[str]:
        """Retorna los IDs de indicadores de una subdimensión.

        Args:
            subdimension_id: Código de subdimensión (ej: "GR.2").

        Returns:
            Lista de IDs de indicadores.
        """
        dim_id = subdimension_id.split(".")[0]
        return list(
            self._config["dimensions"][dim_id]["subdimensions"][subdimension_id]["indicators"]
        )

    # ---- Mapeo cualitativo ----

    def get_qualitative_mapping(self) -> dict[str, int]:
        """Retorna el mapeo completo de valores cualitativos a numéricos.

        Returns:
            Dict con texto_normalizado -> valor_numérico (0-100).
        """
        mapping: dict[str, int] = {}
        qual = self._config["qualitative_mapping"]
        mapping.update(qual.get("base", {}))
        mapping.update(qual.get("special", {}))
        return mapping

    # ---- Tipos de normalización ----

    def get_normalization_type(self, indicator_id: str) -> dict[str, Any]:
        """Retorna el tipo de normalización para un indicador.

        Args:
            indicator_id: Código del indicador (ej: "IT.1.1").

        Returns:
            Dict con 'type', 'unit' y parámetros adicionales.
        """
        norm_types = self._config.get("normalization_types", {})
        if indicator_id in norm_types:
            return dict(norm_types[indicator_id])
        return {"type": "cantidad_absoluta", "unit": "unidades"}

    def get_all_normalization_types(self) -> dict[str, dict[str, Any]]:
        """Retorna los tipos de normalización de todos los indicadores.

        Returns:
            Dict indicator_id -> {type, unit, ...params}.
        """
        return {k: dict(v) for k, v in self._config.get("normalization_types", {}).items()}

    # ---- Niveles de madurez ----

    def get_maturity_levels(self) -> dict[int, dict[str, Any]]:
        """Retorna la definición de niveles de madurez.

        Returns:
            Dict nivel -> {name, range_min, range_max, description}.
        """
        return {int(k): v for k, v in self._config["maturity_levels"].items()}

    # ---- Tratamiento de datos faltantes ----

    def get_completeness_threshold(self) -> float:
        """Retorna el umbral de completitud mínimo (default 0.70).

        Returns:
            Umbral de completitud.
        """
        return float(
            self._config.get("missing_data", {}).get("completeness_threshold", COMPLETENESS_THRESHOLD)
        )

    def get_imputation_quality_factor(self) -> float:
        """Retorna el factor de calidad para datos imputados (default 0.8).

        Returns:
            Factor de descuento para datos imputados.
        """
        return float(
            self._config.get("missing_data", {}).get("imputation_quality_factor", QUALITY_FACTOR_IMPUTED)
        )

    # ---- Intervalos de confianza ----

    def get_confidence_z_score(self) -> float:
        """Retorna el z-score para intervalos de confianza (default 1.96).

        Returns:
            Z-score para IC 95%.
        """
        return float(
            self._config.get("confidence", {}).get("z_score", CONFIDENCE_Z_SCORE)
        )

    # ---- Rutas del proyecto ----

    def get_project_root(self) -> Path:
        """Retorna la raíz del proyecto.

        Returns:
            Path al directorio raíz.
        """
        return self._config_path.parent.parent

    def get_data_path(self, layer: str) -> Path:
        """Retorna la ruta de datos para una capa.

        Args:
            layer: "raw/excel", "bronze", "silver", "gold".

        Returns:
            Path al directorio de datos.
        """
        paths = self._config.get("paths", {})
        relative = paths.get(layer, f"data/{layer}")
        return self.get_project_root() / relative

    def get_raw_excel_path(self) -> Path:
        """Retorna la ruta a los archivos Excel crudos.

        Returns:
            Path al directorio data/raw/excel.
        """
        return self.get_data_path("raw_excel")

    def get_bronze_path(self) -> Path:
        """Retorna la ruta a la capa Bronze."""
        return self.get_data_path("bronze")

    def get_silver_path(self) -> Path:
        """Retorna la ruta a la capa Silver."""
        return self.get_data_path("silver")

    def get_gold_path(self) -> Path:
        """Retorna la ruta a la capa Gold."""
        return self.get_data_path("gold")

    # ---- Campos Excel ----

    def get_excel_fields(self) -> list[str]:
        """Retorna los campos requeridos en las plantillas Excel OE2.

        Returns:
            Lista de nombres de campos.
        """
        return list(self._config.get("excel_fields", []))

    # ---- Acceso genérico ----

    @property
    def raw(self) -> dict[str, Any]:
        """Acceso directo al diccionario de configuración."""
        return self._config
