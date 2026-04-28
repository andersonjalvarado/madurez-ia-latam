"""
Constantes globales del proyecto.

Define enumeraciones para dimensiones, países, niveles de madurez,
tipos de dato y tipos de normalización utilizados en todo el pipeline.
"""

from enum import Enum, unique


@unique
class DimensionID(str, Enum):
    """Identificadores de las 4 dimensiones del modelo."""
    IT = "IT"
    TC = "TC"
    GR = "GR"
    IA = "IA"


@unique
class CountryID(str, Enum):
    """Identificadores ISO-2 de los 3 países evaluados."""
    BR = "BR"
    MX = "MX"
    CO = "CO"


@unique
class DataType(str, Enum):
    """Tipo de dato de un indicador."""
    QUANTITATIVE = "cuantitativo"
    QUALITATIVE = "cualitativo"


@unique
class NormalizationType(str, Enum):
    """Tipos de normalización soportados (OE3 Algoritmo 2)."""
    PORCENTAJE_DIRECTO = "porcentaje_directo"
    INDICE_0_100 = "indice_0_100"
    CANTIDAD_ABSOLUTA = "cantidad_absoluta"
    RANKING_INVERSO = "ranking_inverso"
    ESCALA_INVERTIDA = "escala_invertida"
    MONEDA_USD = "moneda_usd"
    CUALITATIVO = "cualitativo"


@unique
class MaturityLevel(int, Enum):
    """Niveles de madurez del modelo (OE1 §4)."""
    EXPLORATORIO = 1
    EMERGENTE = 2
    DEFINIDO = 3
    GESTIONADO = 4
    OPTIMIZADO = 5


@unique
class PipelineLayer(str, Enum):
    """Capas de la arquitectura Medallion."""
    BRONZE = "bronze"
    SILVER = "silver"
    GOLD = "gold"


@unique
class RecordType(str, Enum):
    """Tipo de registro según su origen."""
    PRIMARY = "primario"
    IMPUTED = "imputado"
    PROXY = "proxy"
    SECONDARY = "secundario"


@unique
class ImputationMethod(str, Enum):
    """Métodos de imputación para datos faltantes (OE3 Algoritmo 3)."""
    REGIONAL_AVERAGE = "promedio_regional"
    TEMPORAL_INTERPOLATION = "interpolacion_temporal"
    PROXY = "proxy"


# ---- Constantes numéricas ----

TOTAL_DIMENSIONS: int = 4
SUBDIMENSIONS_PER_DIMENSION: int = 5
INDICATORS_PER_SUBDIMENSION: int = 3
TOTAL_SUBDIMENSIONS: int = TOTAL_DIMENSIONS * SUBDIMENSIONS_PER_DIMENSION
TOTAL_INDICATORS: int = TOTAL_SUBDIMENSIONS * INDICATORS_PER_SUBDIMENSION

SCORE_MIN: float = 0.0
SCORE_MAX: float = 100.0

QUALITY_FACTOR_PRIMARY: float = 1.0
QUALITY_FACTOR_IMPUTED: float = 0.8

COMPLETENESS_THRESHOLD: float = 0.70
CONFIDENCE_Z_SCORE: float = 1.96

# Patrón regex para códigos de indicador (XX.Y.Z)
INDICATOR_CODE_PATTERN: str = r"^[A-Z]{2}\.\d\.\d$"

# Campos requeridos en las plantillas Excel (OE2)
REQUIRED_EXCEL_FIELDS: list[str] = [
    "Código Indicador",
    "Nombre Indicador",
    "País",
    "Valor Numérico",
    "Unidad de Medida",
    "Fuente Primaria",
    "URL Exacta",
    "Año/Período Dato",
    "Fecha Recolección",
    "Tipo de Dato",
    "Completitud",
    "Observaciones",
    "Recolectado Por",
    "Verificado Por",
]

# Nombres de archivos de salida
BRONZE_INDICATORS_FILE: str = "bronze_indicators.jsonl"
BRONZE_SOURCES_FILE: str = "bronze_sources.json"
SILVER_NORMALIZED_FILE: str = "silver_normalized.jsonl"
GOLD_SCORES_SUBDIM_FILE: str = "gold_scores_subdimension.json"
GOLD_SCORES_DIM_FILE: str = "gold_scores_dimension.json"
GOLD_SCORES_TOTAL_FILE: str = "gold_scores_total.json"
