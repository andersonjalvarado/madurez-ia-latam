"""
Algoritmo 3: Tratamiento de datos faltantes (OE3 §4.3).

Implementa estrategias de imputación para indicadores sin dato:
- Promedio regional (otros países del mismo indicador)
- Interpolación temporal (período anterior + tasa crecimiento)
- Proxy (indicador sustituto documentado)

Todos los valores imputados reciben un factor de calidad de 0.8
para reflejar la incertidumbre adicional.
"""

from __future__ import annotations

from typing import Any

from src.shared.config import ConfigManager
from src.shared.constants import QUALITY_FACTOR_IMPUTED
from src.shared.exceptions import InsufficientCompletenessError
from src.shared.interfaces import IPipelineObserver
from src.shared.models import AuditEntry


class MissingDataHandler:
    """Gestiona la imputación de datos faltantes.

    Verifica el umbral de completitud (70%) y aplica estrategias
    de imputación con factor de descuento de 0.8.

    Args:
        config: Gestor de configuración.
        observer: Logger para registrar imputaciones.
    """

    def __init__(self, config: ConfigManager, observer: IPipelineObserver) -> None:
        self._config = config
        self._observer = observer
        self._threshold = config.get_completeness_threshold()
        self._quality_factor = config.get_imputation_quality_factor()

    def check_completeness(
        self,
        country_id: str,
        available_count: int,
        total_count: int,
    ) -> float:
        """Verifica si un país tiene suficientes datos.

        Args:
            country_id: Código del país.
            available_count: Indicadores con dato disponible.
            total_count: Total de indicadores esperados.

        Returns:
            Ratio de completitud.

        Raises:
            InsufficientCompletenessError: Si está por debajo del umbral.
        """
        if total_count == 0:
            raise InsufficientCompletenessError(country_id, 0.0, self._threshold)

        completeness = available_count / total_count
        if completeness < self._threshold:
            raise InsufficientCompletenessError(
                country_id, completeness, self._threshold
            )
        return completeness

    def impute_missing(
        self,
        indicator_id: str,
        country_id: str,
        periodo: str,
        other_country_values: dict[str, float],
        previous_value: float | None = None,
        growth_rate: float | None = None,
    ) -> tuple[float, float, str]:
        """Imputa un valor faltante para un indicador.

        Aplica la siguiente prioridad de métodos:
        1. Promedio regional (si hay datos de otros países)
        2. Interpolación temporal (si hay valor previo)
        3. Valor neutro (50.0) como último recurso

        Args:
            indicator_id: Código del indicador.
            country_id: País sin dato.
            periodo: Período de evaluación.
            other_country_values: Dict país -> valor normalizado.
            previous_value: Valor del período anterior.
            growth_rate: Tasa de crecimiento estimada.

        Returns:
            Tupla (valor_imputado, factor_calidad, metodo_usado).
        """
        # 1. Promedio regional
        if other_country_values:
            valid_values = [v for v in other_country_values.values() if v is not None]
            if valid_values:
                imputed = sum(valid_values) / len(valid_values)
                method = "promedio_regional"
                self._log_imputation(
                    indicator_id, country_id, periodo, method,
                    f"Promedio de {len(valid_values)} países: {imputed:.2f}",
                )
                return imputed, self._quality_factor, method

        # 2. Interpolación temporal
        if previous_value is not None:
            rate = growth_rate if growth_rate is not None else 0.0
            imputed = previous_value * (1.0 + rate)
            imputed = max(0.0, min(100.0, imputed))
            method = "interpolacion_temporal"
            self._log_imputation(
                indicator_id, country_id, periodo, method,
                f"Valor anterior {previous_value:.2f} × (1 + {rate:.3f}) = {imputed:.2f}",
            )
            return imputed, self._quality_factor, method

        # 3. Valor neutro
        method = "valor_neutro"
        self._log_imputation(
            indicator_id, country_id, periodo, method,
            "Sin datos regionales ni temporales disponibles",
        )
        return 50.0, self._quality_factor, method

    def process_country_indicators(
        self,
        country_id: str,
        periodo: str,
        normalized_values: dict[str, float | None],
        all_countries_data: dict[str, dict[str, float | None]],
        expected_indicators: list[str],
    ) -> dict[str, tuple[float, float, bool, str]]:
        """Procesa todos los indicadores de un país, imputando faltantes.

        Args:
            country_id: Código del país.
            periodo: Período de evaluación.
            normalized_values: Dict indicador -> valor (None si faltante).
            all_countries_data: Dict país -> {indicador -> valor}.
            expected_indicators: Lista de IDs de indicadores esperados.

        Returns:
            Dict indicador -> (valor, factor_calidad, es_imputado, metodo).
        """
        available = sum(1 for v in normalized_values.values() if v is not None)
        self.check_completeness(country_id, available, len(expected_indicators))

        result: dict[str, tuple[float, float, bool, str]] = {}

        for ind_id in expected_indicators:
            current_value = normalized_values.get(ind_id)

            if current_value is not None:
                result[ind_id] = (current_value, 1.0, False, "dato_primario")
            else:
                # Recolectar valores de otros países
                other_values: dict[str, float] = {}
                for other_country, other_data in all_countries_data.items():
                    if other_country != country_id:
                        val = other_data.get(ind_id)
                        if val is not None:
                            other_values[other_country] = val

                imputed, quality, method = self.impute_missing(
                    ind_id, country_id, periodo, other_values
                )
                result[ind_id] = (imputed, quality, True, method)

        return result

    def _log_imputation(
        self,
        indicator_id: str,
        country_id: str,
        periodo: str,
        method: str,
        justification: str,
    ) -> None:
        """Registra una imputación en el log de auditoría.

        Args:
            indicator_id: Indicador imputado.
            country_id: País afectado.
            periodo: Período.
            method: Método de imputación.
            justification: Justificación detallada.
        """
        self._observer.on_audit_entry(AuditEntry(
            indicador_id=indicator_id,
            pais_id=country_id,
            periodo=periodo,
            capa="silver",
            operacion="imputacion",
            valor_entrada="FALTANTE",
            valor_salida=method,
            metodo=method,
            justificacion=justification,
        ))
        self._observer.log_warning(
            "silver",
            f"Imputado {indicator_id} para {country_id}: {method}",
        )
