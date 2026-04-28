"""
Validación cruzada de la capa Silver (OE3 §2.2 — Proceso S4).

Verifica:
- Rango válido: valores normalizados en [0, 100]
- Coherencia temporal: desviación ≤ ±50% respecto al período anterior
- Outliers regionales: detección mediante IQR entre países
"""

from __future__ import annotations

from typing import Any

from src.shared.constants import SCORE_MAX, SCORE_MIN


class CrossValidator:
    """Validador cruzado de registros Silver.

    Aplica tres tipos de validación a los valores normalizados
    antes de pasarlos a la capa Gold.
    """

    TEMPORAL_THRESHOLD: float = 0.50  # ±50%
    IQR_MULTIPLIER: float = 1.5

    def validate_range(self, value: float) -> bool:
        """Verifica que el valor esté en [0, 100].

        Args:
            value: Valor normalizado.

        Returns:
            True si está en rango.
        """
        return SCORE_MIN <= value <= SCORE_MAX

    def validate_temporal_coherence(
        self,
        current: float,
        previous: float | None,
    ) -> tuple[bool, str]:
        """Verifica coherencia temporal (±50%).

        Args:
            current: Valor del período actual.
            previous: Valor del período anterior (None si no existe).

        Returns:
            Tupla (es_coherente, mensaje).
        """
        if previous is None or previous == 0.0:
            return True, "Sin valor previo para comparación"

        change = abs(current - previous) / abs(previous)
        if change > self.TEMPORAL_THRESHOLD:
            return False, (
                f"Cambio temporal {change:.1%} excede umbral {self.TEMPORAL_THRESHOLD:.0%}"
            )
        return True, "Dentro de rango temporal"

    def detect_outliers_iqr(
        self,
        values: dict[str, float],
    ) -> dict[str, bool]:
        """Detecta outliers regionales usando IQR.

        Args:
            values: Dict país -> valor normalizado.

        Returns:
            Dict país -> True si es outlier.
        """
        if len(values) < 3:
            return {k: False for k in values}

        sorted_vals = sorted(values.values())
        n = len(sorted_vals)
        q1 = sorted_vals[n // 4]
        q3 = sorted_vals[(3 * n) // 4]
        iqr = q3 - q1
        lower = q1 - self.IQR_MULTIPLIER * iqr
        upper = q3 + self.IQR_MULTIPLIER * iqr

        return {
            country: not (lower <= val <= upper)
            for country, val in values.items()
        }

    def validate_record(
        self,
        indicator_id: str,
        pais_id: str,
        value: float,
        all_country_values: dict[str, float] | None = None,
        previous_value: float | None = None,
    ) -> dict[str, Any]:
        """Ejecuta todas las validaciones sobre un registro.

        Args:
            indicator_id: Código del indicador.
            pais_id: País evaluado.
            value: Valor normalizado.
            all_country_values: Valores de todos los países.
            previous_value: Valor del período anterior.

        Returns:
            Dict con flags: range_valid, temporal_valid, is_outlier, messages.
        """
        messages: list[str] = []

        # 1. Rango
        range_valid = self.validate_range(value)
        if not range_valid:
            messages.append(f"Fuera de rango [0,100]: {value:.2f}")

        # 2. Temporal
        temporal_valid, temporal_msg = self.validate_temporal_coherence(
            value, previous_value
        )
        if not temporal_valid:
            messages.append(temporal_msg)

        # 3. Outliers
        is_outlier = False
        if all_country_values:
            outliers = self.detect_outliers_iqr(all_country_values)
            is_outlier = outliers.get(pais_id, False)
            if is_outlier:
                messages.append(f"Outlier regional detectado: {value:.2f}")

        return {
            "indicator_id": indicator_id,
            "pais_id": pais_id,
            "value": value,
            "range_valid": range_valid,
            "temporal_valid": temporal_valid,
            "is_outlier": is_outlier,
            "messages": messages,
        }
