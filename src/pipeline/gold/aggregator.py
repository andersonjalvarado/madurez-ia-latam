"""
Algoritmo 4: Agregación ponderada jerárquica con incertidumbre (OE3 §4.4).

Calcula scores en tres niveles jerárquicos:
G1 — Score por subdimensión (promedio ponderado por calidad)
G2 — Score por dimensión (pesos AHP de subdimensiones)
G3 — Score total por país (pesos AHP de dimensiones)

Propaga incertidumbre mediante σ cuadrática y genera
intervalos de confianza al 95% (±1.96σ).
"""

from __future__ import annotations

import math
from collections import defaultdict
from typing import Any

from src.shared.config import ConfigManager
from src.shared.constants import SCORE_MAX, SCORE_MIN


class WeightedAggregator:
    """Agrega scores jerárquicamente con propagación de incertidumbre.

    Args:
        config: Gestor de configuración con pesos AHP.
    """

    def __init__(self, config: ConfigManager) -> None:
        self._config = config
        self._z_score = config.get_confidence_z_score()

    def compute_subdimension_score(
        self,
        indicator_values: list[float],
        quality_factors: list[float],
    ) -> tuple[float, float]:
        """G1: Score de subdimensión = promedio ponderado por calidad.

        S_s = (1/n) × Σ(q_i × v_i)
        σ_s = √((1/n) × Σ((1 - q_i)² × v_i²))

        Args:
            indicator_values: Valores normalizados [0-100].
            quality_factors: Factores de calidad (1.0 o 0.8).

        Returns:
            Tupla (score, sigma).
        """
        n = len(indicator_values)
        if n == 0:
            return 0.0, 0.0

        score = sum(
            q * v for q, v in zip(quality_factors, indicator_values)
        ) / n

        sigma = math.sqrt(
            sum(
                ((1.0 - q) ** 2) * (v ** 2)
                for q, v in zip(quality_factors, indicator_values)
            ) / n
        )

        return score, sigma

    def compute_dimension_score(
        self,
        subdimension_scores: dict[str, float],
        subdimension_sigmas: dict[str, float],
        dimension_id: str,
    ) -> tuple[float, float]:
        """G2: Score de dimensión = Σ(w_s × S_s).

        σ_d = √(Σ(w_s² × σ_s²))

        Args:
            subdimension_scores: Dict subdim_id -> score.
            subdimension_sigmas: Dict subdim_id -> sigma.
            dimension_id: Código de dimensión.

        Returns:
            Tupla (score, sigma).
        """
        weights = self._config.get_subdimension_weights(dimension_id)

        score = 0.0
        sigma_sq = 0.0

        for subdim_id, w in weights.items():
            s = subdimension_scores.get(subdim_id, 0.0)
            sig = subdimension_sigmas.get(subdim_id, 0.0)
            score += w * s
            sigma_sq += (w ** 2) * (sig ** 2)

        return score, math.sqrt(sigma_sq)

    def compute_total_score(
        self,
        dimension_scores: dict[str, float],
        dimension_sigmas: dict[str, float],
    ) -> tuple[float, float, float, float]:
        """G3: Score total = Σ(W_d × S_d).

        Calcula intervalo de confianza al 95%.

        Args:
            dimension_scores: Dict dim_id -> score.
            dimension_sigmas: Dict dim_id -> sigma.

        Returns:
            Tupla (score_total, sigma_total, score_lower, score_upper).
        """
        weights = self._config.get_dimension_weights()

        score = 0.0
        sigma_sq = 0.0

        for dim_id, w in weights.items():
            s = dimension_scores.get(dim_id, 0.0)
            sig = dimension_sigmas.get(dim_id, 0.0)
            score += w * s
            sigma_sq += (w ** 2) * (sig ** 2)

        sigma = math.sqrt(sigma_sq)
        lower = max(SCORE_MIN, score - self._z_score * sigma)
        upper = min(SCORE_MAX, score + self._z_score * sigma)

        return score, sigma, lower, upper

    def aggregate_country(
        self,
        country_data: dict[str, tuple[float, float]],
    ) -> dict[str, Any]:
        """Agrega todos los scores de un país en la jerarquía completa.

        Args:
            country_data: Dict indicador_id -> (valor_normalizado, factor_calidad).

        Returns:
            Dict con subdimension_scores, dimension_scores, total_score, etc.
        """
        dimensions = self._config.get_dimensions()

        subdim_scores: dict[str, float] = {}
        subdim_sigmas: dict[str, float] = {}
        dim_scores: dict[str, float] = {}
        dim_sigmas: dict[str, float] = {}
        indicators_available = 0
        indicators_imputed = 0

        for dim_id, dim_info in dimensions.items():
            subdims = dim_info.get("subdimensions", {})

            for subdim_id, subdim_info in subdims.items():
                indicator_ids = subdim_info.get("indicators", [])
                values: list[float] = []
                qualities: list[float] = []

                for ind_id in indicator_ids:
                    if ind_id in country_data:
                        val, quality = country_data[ind_id]
                        values.append(val)
                        qualities.append(quality)
                        indicators_available += 1
                        if quality < 1.0:
                            indicators_imputed += 1

                if values:
                    s, sig = self.compute_subdimension_score(values, qualities)
                else:
                    s, sig = 0.0, 0.0

                subdim_scores[subdim_id] = s
                subdim_sigmas[subdim_id] = sig

            # Score de dimensión
            d_score, d_sigma = self.compute_dimension_score(
                subdim_scores, subdim_sigmas, dim_id
            )
            dim_scores[dim_id] = d_score
            dim_sigmas[dim_id] = d_sigma

        # Score total
        total, sigma, lower, upper = self.compute_total_score(dim_scores, dim_sigmas)

        return {
            "subdimension_scores": dict(subdim_scores),
            "subdimension_sigmas": dict(subdim_sigmas),
            "dimension_scores": dict(dim_scores),
            "dimension_sigmas": dict(dim_sigmas),
            "total_score": total,
            "total_sigma": sigma,
            "score_lower": lower,
            "score_upper": upper,
            "indicators_available": indicators_available,
            "indicators_imputed": indicators_imputed,
        }
