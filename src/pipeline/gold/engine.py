"""
Motor de la capa Gold del pipeline Medallion.

Ejecuta la agregación ponderada jerárquica AHP en tres niveles,
clasifica en niveles de madurez y genera los datasets Gold finales:
- gold_scores_subdimension.json
- gold_scores_dimension.json
- gold_scores_total.json
"""

from __future__ import annotations

from collections import defaultdict
from typing import Any

from src.shared.config import ConfigManager
from src.shared.constants import (
    GOLD_SCORES_DIM_FILE,
    GOLD_SCORES_SUBDIM_FILE,
    GOLD_SCORES_TOTAL_FILE,
    SILVER_NORMALIZED_FILE,
)
from src.shared.exceptions import LayerDependencyError
from src.shared.interfaces import IEngine, IPipelineObserver
from src.shared.models import CountryProfile, DimensionScore, ScoreResult
from src.pipeline.gold.aggregator import WeightedAggregator
from src.pipeline.gold.classifier import MaturityClassifier
from src.utils.helpers import now_iso, read_jsonl, write_json


class GoldEngine(IEngine):
    """Motor de cálculo Gold.

    Lee datos Silver normalizados, ejecuta la agregación
    ponderada jerárquica y genera perfiles de madurez por país.

    Args:
        config: Gestor de configuración.
        observer: Observador para logging.
        aggregator: Motor de agregación ponderada.
        classifier: Clasificador de niveles de madurez.
    """

    def __init__(
        self,
        config: ConfigManager,
        observer: IPipelineObserver,
        aggregator: WeightedAggregator,
        classifier: MaturityClassifier,
    ) -> None:
        self._config = config
        self._observer = observer
        self._aggregator = aggregator
        self._classifier = classifier

    def validate_prerequisites(self) -> bool:
        """Verifica que exista el dataset Silver.

        Returns:
            True si silver_normalized.jsonl existe.

        Raises:
            LayerDependencyError: Si la capa Silver no se ejecutó.
        """
        silver_file = self._config.get_silver_path() / SILVER_NORMALIZED_FILE
        if not silver_file.exists():
            raise LayerDependencyError("gold", "silver")
        return True

    def run(self, **kwargs: Any) -> dict[str, Any]:
        """Ejecuta el procesamiento Gold completo.

        Returns:
            Estadísticas: countries_processed, scores_generated.
        """
        self.validate_prerequisites()
        self._observer.log_layer_start("gold")

        silver_path = self._config.get_silver_path() / SILVER_NORMALIZED_FILE
        silver_data = read_jsonl(silver_path)

        stats: dict[str, Any] = {
            "records_input": len(silver_data),
            "countries_processed": 0,
            "subdimension_scores": 0,
            "dimension_scores": 0,
            "total_scores": 0,
        }

        # Agrupar por país
        by_country: dict[str, dict[str, tuple[float, float]]] = defaultdict(dict)
        for rec in silver_data:
            country = rec["pais_id"]
            ind_id = rec["indicador_id"]
            value = float(rec["valor_normalizado"])
            quality = float(rec["factor_calidad"])
            by_country[country][ind_id] = (value, quality)

        # Procesar cada país
        all_profiles: list[dict[str, Any]] = []
        all_subdim_scores: list[dict[str, Any]] = []
        all_dim_scores: list[dict[str, Any]] = []
        countries = self._config.get_countries()

        for country_id, country_data in by_country.items():
            country_name = countries.get(country_id, {}).get("name", country_id)
            periodo = self._extract_period(silver_data, country_id)

            # Agregar jerárquicamente
            result = self._aggregator.aggregate_country(country_data)

            # Clasificar scores
            profile = self._build_profile(
                country_id, country_name, periodo, result
            )
            all_profiles.append(profile.to_dict())

            # Generar ScoreResults para subdimensiones
            for subdim_id, score in result["subdimension_scores"].items():
                level, name, _ = self._classifier.classify(score)
                sr = ScoreResult(
                    pais_id=country_id,
                    periodo=periodo,
                    nivel_granularidad="subdimension",
                    entidad_id=subdim_id,
                    score=round(score, 2),
                    score_lower=round(max(0, score - 1.96 * result["subdimension_sigmas"].get(subdim_id, 0)), 2),
                    score_upper=round(min(100, score + 1.96 * result["subdimension_sigmas"].get(subdim_id, 0)), 2),
                    sigma=round(result["subdimension_sigmas"].get(subdim_id, 0), 4),
                    nivel_madurez=level,
                    nombre_nivel=name,
                )
                all_subdim_scores.append(sr.to_dict())
                stats["subdimension_scores"] += 1

                self._observer.on_score_calculated(country_id, subdim_id, score)

            # ScoreResults para dimensiones
            for dim_id, score in result["dimension_scores"].items():
                level, name, _ = self._classifier.classify(score)
                sr = ScoreResult(
                    pais_id=country_id,
                    periodo=periodo,
                    nivel_granularidad="dimension",
                    entidad_id=dim_id,
                    score=round(score, 2),
                    score_lower=round(max(0, score - 1.96 * result["dimension_sigmas"].get(dim_id, 0)), 2),
                    score_upper=round(min(100, score + 1.96 * result["dimension_sigmas"].get(dim_id, 0)), 2),
                    sigma=round(result["dimension_sigmas"].get(dim_id, 0), 4),
                    nivel_madurez=level,
                    nombre_nivel=name,
                )
                all_dim_scores.append(sr.to_dict())
                stats["dimension_scores"] += 1

                self._observer.on_score_calculated(country_id, dim_id, score)

            # Score total
            self._observer.on_score_calculated(
                country_id, "TOTAL", result["total_score"]
            )

            stats["countries_processed"] += 1
            stats["total_scores"] += 1

        # Persistir resultados
        gold_path = self._config.get_gold_path()
        gold_path.mkdir(parents=True, exist_ok=True)

        write_json(all_subdim_scores, gold_path / GOLD_SCORES_SUBDIM_FILE)
        write_json(all_dim_scores, gold_path / GOLD_SCORES_DIM_FILE)
        write_json(all_profiles, gold_path / GOLD_SCORES_TOTAL_FILE)

        self._observer.log_layer_complete("gold", stats)
        return stats

    def _build_profile(
        self,
        country_id: str,
        country_name: str,
        periodo: str,
        result: dict[str, Any],
    ) -> CountryProfile:
        """Construye el perfil completo de un país.

        Args:
            country_id: Código del país.
            country_name: Nombre del país.
            periodo: Período evaluado.
            result: Resultado de la agregación.

        Returns:
            CountryProfile con todos los scores.
        """
        total = result["total_score"]
        level, level_name, _ = self._classifier.classify(total)

        dim_score_objs: dict[str, DimensionScore] = {}
        dimensions = self._config.get_dimensions()

        for dim_id, dim_info in dimensions.items():
            d_score = result["dimension_scores"].get(dim_id, 0.0)
            d_sigma = result["dimension_sigmas"].get(dim_id, 0.0)
            d_level, d_name, _ = self._classifier.classify(d_score)

            # Subdimensiones de esta dimensión
            subdim_scores_map: dict[str, float] = {}
            for subdim_id in dim_info.get("subdimensions", {}):
                subdim_scores_map[subdim_id] = round(
                    result["subdimension_scores"].get(subdim_id, 0.0), 2
                )

            dim_score_objs[dim_id] = DimensionScore(
                dimension_id=dim_id,
                dimension_name=dim_info["name"],
                pais_id=country_id,
                periodo=periodo,
                score=d_score,
                sigma=d_sigma,
                subdimension_scores=subdim_scores_map,
                nivel_madurez=d_level,
                nombre_nivel=d_name,
            )

        return CountryProfile(
            pais_id=country_id,
            pais_nombre=country_name,
            periodo=periodo,
            score_total=round(total, 2),
            score_lower=round(result["score_lower"], 2),
            score_upper=round(result["score_upper"], 2),
            sigma_total=round(result["total_sigma"], 4),
            nivel_madurez=level,
            nombre_nivel=level_name,
            dimension_scores=dim_score_objs,
            fecha_calculo=now_iso(),
        )

    @staticmethod
    def _extract_period(
        silver_data: list[dict[str, Any]],
        country_id: str,
    ) -> str:
        """Extrae el período más frecuente para un país.

        Args:
            silver_data: Datos Silver.
            country_id: Código del país.

        Returns:
            Período como string.
        """
        periods: dict[str, int] = defaultdict(int)
        for rec in silver_data:
            if rec.get("pais_id") == country_id:
                p = str(rec.get("periodo", "2025"))
                periods[p] += 1

        if not periods:
            return "2025"

        return max(periods, key=periods.get)  # type: ignore[arg-type]
