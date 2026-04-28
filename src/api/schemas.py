"""
Esquemas Pydantic para la API REST.

Define los modelos de respuesta para los 7 endpoints
documentados en el OE3 §5.
"""

from __future__ import annotations

from pydantic import BaseModel, Field


class SubdimensionScoreSchema(BaseModel):
    """Score de una subdimensión."""
    subdimension_id: str
    nombre: str = ""
    score: float
    sigma: float = 0.0
    nivel_madurez: int = 0
    nombre_nivel: str = ""


class DimensionScoreSchema(BaseModel):
    """Score de una dimensión con sus subdimensiones."""
    dimension_id: str
    nombre: str
    score: float
    sigma: float = 0.0
    nivel_madurez: int = 0
    nombre_nivel: str = ""
    subdimensiones: list[SubdimensionScoreSchema] = []


class CountryScoreSchema(BaseModel):
    """Score total de un país con perfil dimensional."""
    pais_id: str
    pais_nombre: str
    periodo: str
    score_total: float
    score_lower: float
    score_upper: float
    nivel_madurez: int
    nombre_nivel: str
    dimensiones: list[DimensionScoreSchema] = []


class CompareResponseSchema(BaseModel):
    """Comparativa entre países."""
    paises: list[CountryScoreSchema]


class RadarDataSchema(BaseModel):
    """Datos para gráfico radar de un país."""
    pais_id: str
    pais_nombre: str
    labels: list[str]
    values: list[float]


class HeatmapCellSchema(BaseModel):
    """Celda de la matriz heatmap."""
    pais_id: str
    dimension_id: str
    score: float
    nivel_madurez: int


class HeatmapResponseSchema(BaseModel):
    """Matriz países × dimensiones para heatmap."""
    paises: list[str]
    dimensiones: list[str]
    data: list[HeatmapCellSchema]


class IndicatorDetailSchema(BaseModel):
    """Detalle y trazabilidad de un indicador."""
    indicador_id: str
    nombre: str = ""
    pais_id: str
    valor_crudo: str
    valor_normalizado: float
    factor_calidad: float
    tipo_dato: str
    tipo_normalizacion: str
    fuente_primaria: str = ""
    url_fuente: str = ""
    observaciones: str = ""
    es_imputado: bool = False


class WeightsResponseSchema(BaseModel):
    """Pesos AHP actuales del modelo."""
    dimensiones: dict[str, float]
    subdimensiones: dict[str, dict[str, float]]


class HealthSchema(BaseModel):
    """Estado del sistema."""
    status: str
    version: str
    layers: dict[str, bool]
