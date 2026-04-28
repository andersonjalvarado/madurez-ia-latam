"""
Tipificador automático de datos en la capa Bronze.

Clasifica cada indicador como cuantitativo o cualitativo
basándose en el valor crudo y la configuración de tipos
de normalización del OE3.
"""

from __future__ import annotations

from typing import Any

from src.shared.config import ConfigManager
from src.shared.constants import DataType, NormalizationType


def _try_parse(value: Any) -> float | None:
    """Intenta parsear un valor como float."""
    if value is None or value == "":
        return None
    if isinstance(value, (int, float)):
        return float(value)
    s = str(value).strip().replace(",", ".").replace("%", "").replace("$", "").replace(" ", "")
    try:
        return float(s)
    except (ValueError, TypeError):
        return None


class Typifier:
    """Clasifica indicadores como cuantitativos o cualitativos.

    Usa dos fuentes de información:
    1. Configuración de tipos de normalización (prioridad).
    2. Análisis heurístico del valor crudo (fallback).

    Args:
        config: Gestor de configuración del modelo.
    """

    def __init__(self, config: ConfigManager) -> None:
        self._config = config
        self._norm_types = config.get_all_normalization_types()

    def classify(self, indicator_id: str, raw_value: Any) -> str:
        """Determina el tipo de dato de un indicador.

        Args:
            indicator_id: Código del indicador (ej: "GR.1.1").
            raw_value: Valor crudo leído del Excel.

        Returns:
            "cuantitativo" o "cualitativo".
        """
        # 1. Consultar configuración
        if indicator_id in self._norm_types:
            norm_type = self._norm_types[indicator_id].get("type", "")
            if norm_type == NormalizationType.CUALITATIVO.value:
                return DataType.QUALITATIVE.value
            if norm_type in (
                NormalizationType.PORCENTAJE_DIRECTO.value,
                NormalizationType.INDICE_0_100.value,
                NormalizationType.CANTIDAD_ABSOLUTA.value,
                NormalizationType.RANKING_INVERSO.value,
                NormalizationType.ESCALA_INVERTIDA.value,
                NormalizationType.MONEDA_USD.value,
            ):
                return DataType.QUANTITATIVE.value

        # 2. Análisis heurístico del valor
        if raw_value is None or raw_value == "":
            return DataType.QUANTITATIVE.value  # Default

        parsed = _try_parse(raw_value)
        if parsed is not None:
            return DataType.QUANTITATIVE.value

        return DataType.QUALITATIVE.value

    def classify_batch(
        self,
        records: list[dict[str, Any]],
    ) -> list[dict[str, Any]]:
        """Clasifica un lote de registros, añadiendo el campo 'tipo_dato'.

        Args:
            records: Lista de registros con 'Código Indicador' y 'Valor Numérico'.

        Returns:
            Los mismos registros con el campo 'tipo_dato' añadido.
        """
        for record in records:
            indicator_id = str(record.get("Código Indicador", ""))
            raw_value = record.get("Valor Numérico", "")
            record["tipo_dato"] = self.classify(indicator_id, raw_value)
        return records
