"""
Modelos de datos del proyecto.

Define las dataclasses que representan las 8 entidades del modelo
relacional documentado en el OE3 (diagrama_modelo_datos.mmd):
Pais, Dimension, Subdimension, Indicador, ValorIndicador,
ScoreCalculado, ConfigModelo, LogAuditoria.
"""

from __future__ import annotations

import json
from dataclasses import asdict, dataclass, field
from datetime import date, datetime
from typing import Any


# ---- Entidades de referencia ----

@dataclass(frozen=True)
class Pais:
    """País evaluado en el modelo."""

    pais_id: str
    nombre: str
    codigo_iso: str
    region: str = ""

    def __post_init__(self) -> None:
        if len(self.pais_id) != 2:
            raise ValueError(f"pais_id debe tener 2 caracteres: '{self.pais_id}'")


@dataclass(frozen=True)
class Dimension:
    """Dimensión del modelo de madurez (IT, TC, GR, IA)."""

    dimension_id: str
    nombre: str
    peso_ahp: float
    descripcion: str = ""

    def __post_init__(self) -> None:
        if not 0.0 <= self.peso_ahp <= 1.0:
            raise ValueError(f"peso_ahp debe estar en [0, 1]: {self.peso_ahp}")


@dataclass(frozen=True)
class Subdimension:
    """Subdimensión del modelo (5 por dimensión, 20 en total)."""

    subdimension_id: str
    dimension_id: str
    nombre: str
    peso_local: float
    indicadores: tuple[str, ...] = ()

    @property
    def peso_global(self) -> float:
        """Requiere acceso al peso AHP de la dimensión padre; calculado externamente."""
        return 0.0  # Se calcula al integrarse con Dimension


@dataclass(frozen=True)
class IndicadorMeta:
    """Metadatos de un indicador (60 en total)."""

    indicador_id: str
    subdimension_id: str
    nombre: str
    tipo_dato: str         # "cuantitativo" | "cualitativo"
    unidad_medida: str
    tipo_normalizacion: str
    fuente_referencia: str = ""


# ---- Entidades transaccionales ----

@dataclass
class RawIndicatorRecord:
    """Registro crudo leído desde un archivo Excel (pre-Bronze)."""

    codigo_indicador: str
    nombre_indicador: str
    pais: str
    valor_crudo: str
    unidad_medida: str
    fuente_primaria: str
    url_exacta: str
    periodo: str
    fecha_recoleccion: str
    tipo_dato_fuente: str
    completitud: float
    observaciones: str
    recolectado_por: str
    verificado_por: str

    def to_dict(self) -> dict[str, Any]:
        """Serializa a diccionario para persistencia JSON."""
        return asdict(self)


@dataclass
class BronzeRecord:
    """Registro en la capa Bronze: dato crudo + metadatos de ingesta."""

    indicador_id: str
    nombre_indicador: str
    pais_id: str
    valor_crudo: str
    unidad_medida: str
    tipo_dato: str            # "cuantitativo" | "cualitativo"
    fuente_primaria: str
    url_fuente: str
    periodo: str
    fecha_recoleccion: str
    tipo_registro: str        # "primario" | "secundario"
    completitud: float
    observaciones: str
    recolectado_por: str
    verificado_por: str
    # Metadatos de ingesta Bronze
    fecha_ingesta: str = ""
    hash_fuente: str = ""
    archivo_origen: str = ""

    def to_dict(self) -> dict[str, Any]:
        """Serializa a diccionario para persistencia JSON Lines."""
        return asdict(self)

    @classmethod
    def from_dict(cls, data: dict[str, Any]) -> BronzeRecord:
        """Reconstruye desde diccionario JSON."""
        return cls(**data)

    def to_json_line(self) -> str:
        """Serializa a una línea JSON."""
        return json.dumps(self.to_dict(), ensure_ascii=False, default=str)


@dataclass
class SilverRecord:
    """Registro en la capa Silver: dato normalizado + trazabilidad."""

    indicador_id: str
    pais_id: str
    periodo: str
    # Valores
    valor_crudo: str
    valor_numerico: float | None
    valor_normalizado: float
    # Calidad y trazabilidad
    factor_calidad: float
    tipo_dato: str
    tipo_normalizacion: str
    metodo_normalizacion: str
    # Flags de validación
    es_imputado: bool = False
    metodo_imputacion: str = ""
    flag_outlier: bool = False
    flag_rango_valido: bool = True
    # Metadatos originales
    fuente_primaria: str = ""
    url_fuente: str = ""
    observaciones: str = ""
    nombre_indicador: str = ""

    def to_dict(self) -> dict[str, Any]:
        """Serializa a diccionario."""
        return asdict(self)

    @classmethod
    def from_dict(cls, data: dict[str, Any]) -> SilverRecord:
        """Reconstruye desde diccionario JSON."""
        return cls(**{k: v for k, v in data.items() if k in cls.__dataclass_fields__})

    def to_json_line(self) -> str:
        """Serializa a una línea JSON."""
        return json.dumps(self.to_dict(), ensure_ascii=False, default=str)


@dataclass
class ScoreResult:
    """Score calculado en la capa Gold."""

    pais_id: str
    periodo: str
    nivel_granularidad: str  # "subdimension" | "dimension" | "total"
    entidad_id: str          # ID de subdim, dim, o "TOTAL"
    score: float
    score_lower: float
    score_upper: float
    sigma: float
    nivel_madurez: int
    nombre_nivel: str
    indicadores_disponibles: int = 0
    indicadores_imputados: int = 0
    fecha_calculo: str = ""

    def __post_init__(self) -> None:
        if not self.fecha_calculo:
            self.fecha_calculo = datetime.now().isoformat()

    def to_dict(self) -> dict[str, Any]:
        """Serializa a diccionario."""
        return asdict(self)


@dataclass
class DimensionScore:
    """Score agregado por dimensión con detalle de subdimensiones."""

    dimension_id: str
    dimension_name: str
    pais_id: str
    periodo: str
    score: float
    sigma: float
    subdimension_scores: dict[str, float] = field(default_factory=dict)
    nivel_madurez: int = 0
    nombre_nivel: str = ""


@dataclass
class CountryProfile:
    """Perfil completo de un país: score total + 4 dimensiones."""

    pais_id: str
    pais_nombre: str
    periodo: str
    score_total: float
    score_lower: float
    score_upper: float
    sigma_total: float
    nivel_madurez: int
    nombre_nivel: str
    dimension_scores: dict[str, DimensionScore] = field(default_factory=dict)
    fecha_calculo: str = ""

    def to_dict(self) -> dict[str, Any]:
        """Serializa a diccionario con subdimensiones anidadas."""
        result = {
            "pais_id": self.pais_id,
            "pais_nombre": self.pais_nombre,
            "periodo": self.periodo,
            "score_total": round(self.score_total, 2),
            "score_lower": round(self.score_lower, 2),
            "score_upper": round(self.score_upper, 2),
            "sigma_total": round(self.sigma_total, 4),
            "nivel_madurez": self.nivel_madurez,
            "nombre_nivel": self.nombre_nivel,
            "fecha_calculo": self.fecha_calculo,
            "dimensiones": {},
        }
        for dim_id, ds in self.dimension_scores.items():
            result["dimensiones"][dim_id] = {
                "nombre": ds.dimension_name,
                "score": round(ds.score, 2),
                "sigma": round(ds.sigma, 4),
                "nivel_madurez": ds.nivel_madurez,
                "nombre_nivel": ds.nombre_nivel,
                "subdimensiones": {
                    k: round(v, 2) for k, v in ds.subdimension_scores.items()
                },
            }
        return result


# ---- Entidades de auditoría ----

@dataclass
class AuditEntry:
    """Entrada del log de auditoría."""

    indicador_id: str
    pais_id: str
    periodo: str
    capa: str             # "bronze" | "silver" | "gold"
    operacion: str        # "ingesta" | "codificacion" | "normalizacion" | "agregacion"
    valor_entrada: str
    valor_salida: str
    metodo: str
    justificacion: str
    timestamp: str = ""

    def __post_init__(self) -> None:
        if not self.timestamp:
            self.timestamp = datetime.now().isoformat()

    def to_dict(self) -> dict[str, Any]:
        """Serializa a diccionario."""
        return asdict(self)
