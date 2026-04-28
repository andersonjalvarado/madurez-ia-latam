"""
Definición de rutas de la API REST.

Implementa los 7 endpoints documentados en el OE3 §5
más un health check y endpoint de metadatos de pesos.
"""

from __future__ import annotations

from pathlib import Path
from typing import Any

from fastapi import APIRouter, HTTPException

from src.shared.config import ConfigManager
from src.shared.constants import (
    GOLD_SCORES_DIM_FILE,
    GOLD_SCORES_SUBDIM_FILE,
    GOLD_SCORES_TOTAL_FILE,
    SILVER_NORMALIZED_FILE,
)
from src.api.schemas import (
    CompareResponseSchema,
    CountryScoreSchema,
    DimensionScoreSchema,
    HeatmapCellSchema,
    HeatmapResponseSchema,
    HealthSchema,
    IndicatorDetailSchema,
    RadarDataSchema,
    SubdimensionScoreSchema,
    WeightsResponseSchema,
)
from src.utils.helpers import read_json, read_jsonl

router = APIRouter(prefix="/api/v1")


def _get_config() -> ConfigManager:
    """Obtiene la instancia de ConfigManager."""
    return ConfigManager()


def _gold_path() -> Path:
    """Retorna la ruta al directorio Gold."""
    return _get_config().get_gold_path()


def _load_profiles() -> list[dict[str, Any]]:
    """Carga los perfiles de países desde Gold."""
    path = _gold_path() / GOLD_SCORES_TOTAL_FILE
    if not path.exists():
        raise HTTPException(status_code=404, detail="Gold data not found. Run pipeline first.")
    return read_json(path)


# ---- Health ----

@router.get("/health", response_model=HealthSchema)
def health_check() -> HealthSchema:
    """Estado del sistema y disponibilidad de datos."""
    config = _get_config()
    return HealthSchema(
        status="ok",
        version="1.0.0",
        layers={
            "bronze": (config.get_bronze_path() / "bronze_indicators.jsonl").exists(),
            "silver": (config.get_silver_path() / SILVER_NORMALIZED_FILE).exists(),
            "gold": (config.get_gold_path() / GOLD_SCORES_TOTAL_FILE).exists(),
        },
    )


# ---- 2. Comparativa ---- (must be registered before /scores/{pais_id})

@router.get("/scores/compare", response_model=CompareResponseSchema)
def compare_countries(paises: str = "BR,MX,CO") -> CompareResponseSchema:
    """Comparativa entre países seleccionados."""
    pais_ids = [p.strip().upper() for p in paises.split(",")]
    results = []
    for pid in pais_ids:
        try:
            results.append(get_country_score(pid))
        except HTTPException:
            continue
    return CompareResponseSchema(paises=results)


# ---- 1. Score por país ----

@router.get("/scores/{pais_id}", response_model=CountryScoreSchema)
def get_country_score(pais_id: str) -> CountryScoreSchema:
    """Score total y dimensional para un país."""
    profiles = _load_profiles()
    pais_id = pais_id.upper()

    for p in profiles:
        if p["pais_id"] == pais_id:
            dims = []
            for dim_id, dim_data in p.get("dimensiones", {}).items():
                subdims = [
                    SubdimensionScoreSchema(subdimension_id=sid, score=sv)
                    for sid, sv in dim_data.get("subdimensiones", {}).items()
                ]
                dims.append(DimensionScoreSchema(
                    dimension_id=dim_id,
                    nombre=dim_data.get("nombre", ""),
                    score=dim_data["score"],
                    sigma=dim_data.get("sigma", 0),
                    nivel_madurez=dim_data.get("nivel_madurez", 0),
                    nombre_nivel=dim_data.get("nombre_nivel", ""),
                    subdimensiones=subdims,
                ))
            return CountryScoreSchema(
                pais_id=p["pais_id"],
                pais_nombre=p["pais_nombre"],
                periodo=p["periodo"],
                score_total=p["score_total"],
                score_lower=p["score_lower"],
                score_upper=p["score_upper"],
                nivel_madurez=p["nivel_madurez"],
                nombre_nivel=p["nombre_nivel"],
                dimensiones=dims,
            )

    raise HTTPException(status_code=404, detail=f"País '{pais_id}' no encontrado")


# ---- 3. Detalle por dimensión ----

@router.get("/dimension/{dim_id}/{pais_id}")
def get_dimension_detail(dim_id: str, pais_id: str) -> dict[str, Any]:
    """Detalle de subdimensiones e indicadores de una dimensión/país."""
    dim_id = dim_id.upper()
    pais_id = pais_id.upper()

    # Cargar scores de subdimensiones
    subdim_path = _gold_path() / GOLD_SCORES_SUBDIM_FILE
    if not subdim_path.exists():
        raise HTTPException(404, "Subdimension scores not found")

    subdim_data = read_json(subdim_path)
    filtered = [
        s for s in subdim_data
        if s["pais_id"] == pais_id and s["entidad_id"].startswith(dim_id)
    ]

    # Cargar indicadores Silver para trazabilidad
    silver_path = _get_config().get_silver_path() / SILVER_NORMALIZED_FILE
    indicators = []
    if silver_path.exists():
        silver_data = read_jsonl(silver_path)
        indicators = [
            r for r in silver_data
            if r["pais_id"] == pais_id and r["indicador_id"].startswith(dim_id)
        ]

    return {
        "dimension_id": dim_id,
        "pais_id": pais_id,
        "subdimensiones": filtered,
        "indicadores": indicators,
    }


# ---- 4. Radar ----

@router.get("/radar/{pais_id}", response_model=RadarDataSchema)
def get_radar_data(pais_id: str) -> RadarDataSchema:
    """Datos formateados para gráfico radar."""
    pais_id = pais_id.upper()
    profiles = _load_profiles()

    for p in profiles:
        if p["pais_id"] == pais_id:
            config = _get_config()
            dims = config.get_dimensions()
            labels = [dims[d]["name"] for d in sorted(p.get("dimensiones", {}).keys())]
            values = [
                p["dimensiones"][d]["score"]
                for d in sorted(p.get("dimensiones", {}).keys())
            ]
            return RadarDataSchema(
                pais_id=pais_id,
                pais_nombre=p["pais_nombre"],
                labels=labels,
                values=values,
            )

    raise HTTPException(404, f"País '{pais_id}' no encontrado")


# ---- 5. Heatmap ----

@router.get("/heatmap", response_model=HeatmapResponseSchema)
def get_heatmap() -> HeatmapResponseSchema:
    """Matriz países × dimensiones para heatmap."""
    profiles = _load_profiles()
    config = _get_config()
    dim_ids = sorted(config.get_dimensions().keys())
    pais_ids = sorted(set(p["pais_id"] for p in profiles))

    cells = []
    for p in profiles:
        for dim_id in dim_ids:
            dim_data = p.get("dimensiones", {}).get(dim_id, {})
            cells.append(HeatmapCellSchema(
                pais_id=p["pais_id"],
                dimension_id=dim_id,
                score=dim_data.get("score", 0),
                nivel_madurez=dim_data.get("nivel_madurez", 0),
            ))

    return HeatmapResponseSchema(
        paises=pais_ids,
        dimensiones=dim_ids,
        data=cells,
    )


# ---- 6. Indicador individual ----

@router.get("/indicators/{indicator_id}", response_model=list[IndicatorDetailSchema])
def get_indicator_detail(indicator_id: str) -> list[IndicatorDetailSchema]:
    """Detalle y trazabilidad de un indicador para todos los países."""
    silver_path = _get_config().get_silver_path() / SILVER_NORMALIZED_FILE
    if not silver_path.exists():
        raise HTTPException(404, "Silver data not found")

    silver_data = read_jsonl(silver_path)
    results = []
    for rec in silver_data:
        if rec["indicador_id"] == indicator_id:
            results.append(IndicatorDetailSchema(
                indicador_id=rec["indicador_id"],
                nombre=rec.get("nombre_indicador", ""),
                pais_id=rec["pais_id"],
                valor_crudo=str(rec["valor_crudo"]),
                valor_normalizado=rec["valor_normalizado"],
                factor_calidad=rec["factor_calidad"],
                tipo_dato=rec["tipo_dato"],
                tipo_normalizacion=rec["tipo_normalizacion"],
                fuente_primaria=rec.get("fuente_primaria", ""),
                url_fuente=rec.get("url_fuente", ""),
                observaciones=rec.get("observaciones", ""),
                es_imputado=rec.get("es_imputado", False),
            ))

    if not results:
        raise HTTPException(404, f"Indicador '{indicator_id}' no encontrado")
    return results


# ---- 7. Pesos AHP ----

@router.get("/metadata/weights", response_model=WeightsResponseSchema)
def get_weights() -> WeightsResponseSchema:
    """Pesos AHP actuales del modelo."""
    config = _get_config()
    dim_weights = config.get_dimension_weights()
    subdim_weights = {}
    for dim_id in dim_weights:
        subdim_weights[dim_id] = config.get_subdimension_weights(dim_id)

    return WeightsResponseSchema(
        dimensiones=dim_weights,
        subdimensiones=subdim_weights,
    )
