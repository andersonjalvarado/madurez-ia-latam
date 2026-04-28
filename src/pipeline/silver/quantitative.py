"""
Algoritmo 2: Normalización de indicadores cuantitativos (OE3 §4.2).

Implementa 6 tipos de normalización para convertir valores
numéricos heterogéneos (TFLOPS, %, USD, rankings, escalas)
a una escala uniforme [0-100]. Implementa ``INormalizationStrategy``.

Tipos soportados:
- porcentaje_directo: valores ya en 0-100%
- indice_0_100: índices ya normalizados
- cantidad_absoluta: min-max regional
- ranking_inverso: menor es mejor
- escala_invertida: menor es mejor en escala fija
- moneda_usd: min-max regional para montos en USD
"""

from __future__ import annotations

from typing import Any

from src.shared.config import ConfigManager
from src.shared.constants import (
    QUALITY_FACTOR_PRIMARY,
    SCORE_MAX,
    SCORE_MIN,
    NormalizationType,
)
from src.shared.exceptions import QuantitativeNormalizationError
from src.shared.interfaces import INormalizationStrategy


class QuantitativeNormalizer(INormalizationStrategy):
    """Normaliza indicadores cuantitativos a escala 0-100.

    Args:
        config: Gestor de configuración con tipos de normalización.
    """

    def __init__(self, config: ConfigManager) -> None:
        self._config = config
        self._norm_types = config.get_all_normalization_types()

    def can_handle(self, tipo_dato: str) -> bool:
        """Indica si esta estrategia maneja datos cuantitativos.

        Args:
            tipo_dato: Tipo de dato del indicador.

        Returns:
            True si es cuantitativo.
        """
        return tipo_dato.lower() == "cuantitativo"

    def normalize(
        self,
        value: Any,
        indicator_id: str,
        **kwargs: Any,
    ) -> tuple[float, float]:
        """Normaliza un valor cuantitativo según su tipo.

        Args:
            value: Valor numérico crudo.
            indicator_id: Código del indicador.
            **kwargs: Puede incluir:
                - benchmarks: dict con min_regional, max_regional, etc.
                - all_values: list de valores de todos los países para min-max.

        Returns:
            Tupla (valor_normalizado, factor_calidad).

        Raises:
            QuantitativeNormalizationError: Si la normalización falla.
        """
        if value is None:
            return SCORE_MIN, QUALITY_FACTOR_PRIMARY

        try:
            v_raw = float(value)
        except (ValueError, TypeError) as e:
            raise QuantitativeNormalizationError(
                indicator_id,
                f"No se pudo convertir '{value}' a número",
            ) from e

        norm_info = self._norm_types.get(indicator_id, {"type": "cantidad_absoluta"})
        norm_type = norm_info.get("type", "cantidad_absoluta")
        benchmarks = kwargs.get("benchmarks", {})
        all_values = kwargs.get("all_values", [])

        v_norm = self._apply_normalization(v_raw, norm_type, norm_info, benchmarks, all_values)

        # Clipping al rango válido
        v_norm = max(SCORE_MIN, min(SCORE_MAX, v_norm))

        return v_norm, QUALITY_FACTOR_PRIMARY

    def _apply_normalization(
        self,
        v_raw: float,
        norm_type: str,
        norm_info: dict[str, Any],
        benchmarks: dict[str, Any],
        all_values: list[float],
    ) -> float:
        """Aplica el tipo de normalización correspondiente.

        Args:
            v_raw: Valor crudo numérico.
            norm_type: Tipo de normalización.
            norm_info: Parámetros del tipo (max_scale, total_countries, etc.).
            benchmarks: Benchmarks regionales pre-calculados.
            all_values: Todos los valores para calcular min/max.

        Returns:
            Valor normalizado [0-100].
        """
        if norm_type == NormalizationType.PORCENTAJE_DIRECTO.value:
            return self._normalize_percentage(v_raw)

        elif norm_type == NormalizationType.INDICE_0_100.value:
            return self._normalize_index(v_raw)

        elif norm_type == NormalizationType.CANTIDAD_ABSOLUTA.value:
            return self._normalize_absolute(v_raw, benchmarks, all_values)

        elif norm_type == NormalizationType.RANKING_INVERSO.value:
            total = norm_info.get("total_countries", benchmarks.get("total_countries", 133))
            return self._normalize_ranking(v_raw, int(total))

        elif norm_type == NormalizationType.ESCALA_INVERTIDA.value:
            max_scale = norm_info.get("max_scale", benchmarks.get("max_scale", 10))
            return self._normalize_inverted_scale(v_raw, float(max_scale))

        elif norm_type == NormalizationType.MONEDA_USD.value:
            return self._normalize_currency(v_raw, benchmarks, all_values)

        else:
            # Fallback: min-max genérico
            return self._normalize_absolute(v_raw, benchmarks, all_values)

    @staticmethod
    def _normalize_percentage(v_raw: float) -> float:
        """Porcentaje directo: ya en escala 0-100.

        Args:
            v_raw: Valor en porcentaje.

        Returns:
            Valor clampeado a [0, 100].
        """
        return min(v_raw, SCORE_MAX)

    @staticmethod
    def _normalize_index(v_raw: float) -> float:
        """Índice 0-100: pass-through.

        Args:
            v_raw: Valor del índice.

        Returns:
            Valor clampeado a [0, 100].
        """
        return max(SCORE_MIN, min(v_raw, SCORE_MAX))

    @staticmethod
    def _normalize_absolute(
        v_raw: float,
        benchmarks: dict[str, Any],
        all_values: list[float],
    ) -> float:
        """Cantidad absoluta: min-max regional.

        Args:
            v_raw: Valor absoluto.
            benchmarks: Con 'min_regional' y 'max_regional'.
            all_values: Valores de todos los países.

        Returns:
            Valor normalizado [0, 100].
        """
        v_min = benchmarks.get("min_regional")
        v_max = benchmarks.get("max_regional")

        # Calcular min/max desde all_values si no hay benchmarks
        if v_min is None or v_max is None:
            if all_values:
                v_min = min(all_values)
                v_max = max(all_values)
            else:
                return 50.0  # Sin referencia, valor neutro

        if v_max == v_min:
            return 50.0  # Todos iguales

        return ((v_raw - v_min) / (v_max - v_min)) * SCORE_MAX

    @staticmethod
    def _normalize_ranking(v_raw: float, total_countries: int) -> float:
        """Ranking inverso: menor posición = mejor.

        Args:
            v_raw: Posición en el ranking.
            total_countries: Total de países en el ranking.

        Returns:
            Valor normalizado [0, 100].
        """
        if total_countries <= 0:
            return 50.0
        return max(SCORE_MIN, SCORE_MAX - (v_raw / total_countries) * SCORE_MAX)

    @staticmethod
    def _normalize_inverted_scale(v_raw: float, max_scale: float) -> float:
        """Escala invertida: menor valor = mejor (ej: fuga cerebros 0-10).

        Args:
            v_raw: Valor en la escala.
            max_scale: Valor máximo de la escala.

        Returns:
            Valor normalizado [0, 100].
        """
        if max_scale <= 0:
            return 50.0
        return (1.0 - (v_raw / max_scale)) * SCORE_MAX

    @staticmethod
    def _normalize_currency(
        v_raw: float,
        benchmarks: dict[str, Any],
        all_values: list[float],
    ) -> float:
        """Moneda USD: min-max regional.

        Args:
            v_raw: Valor en USD.
            benchmarks: Con 'min_regional' y 'max_regional'.
            all_values: Valores de todos los países.

        Returns:
            Valor normalizado [0, 100].
        """
        # Usa la misma lógica que cantidad_absoluta
        return QuantitativeNormalizer._normalize_absolute(v_raw, benchmarks, all_values)

    def get_norm_type(self, indicator_id: str) -> str:
        """Retorna el tipo de normalización para un indicador.

        Args:
            indicator_id: Código del indicador.

        Returns:
            Tipo de normalización.
        """
        info = self._norm_types.get(indicator_id, {})
        return info.get("type", "cantidad_absoluta")
