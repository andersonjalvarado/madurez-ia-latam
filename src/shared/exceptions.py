"""
Jerarquía de excepciones personalizadas del proyecto.

Cada excepción incluye mensajes descriptivos que facilitan
la depuración sin necesidad de inspeccionar el stack trace completo.
"""


class MadurezIAError(Exception):
    """Excepción base para todo el proyecto."""

    def __init__(self, message: str, detail: str | None = None) -> None:
        self.detail = detail
        full = f"{message} | Detalle: {detail}" if detail else message
        super().__init__(full)


# ---- Errores de configuración ----

class ConfigurationError(MadurezIAError):
    """Error al cargar o validar la configuración del modelo."""


class ConfigFileNotFoundError(ConfigurationError):
    """El archivo de configuración YAML no existe en la ruta indicada."""


class ConfigValidationError(ConfigurationError):
    """La configuración cargada no cumple con el esquema esperado."""


# ---- Errores de datos de entrada ----

class DataIngestionError(MadurezIAError):
    """Error durante la ingesta de datos en la capa Bronze."""


class ExcelFileNotFoundError(DataIngestionError):
    """El archivo Excel esperado no existe en la ruta indicada."""

    def __init__(self, filepath: str) -> None:
        super().__init__(
            f"Archivo Excel no encontrado: {filepath}",
            detail="Verifique que el archivo existe en data/raw/excel/",
        )


class ExcelStructureError(DataIngestionError):
    """La estructura del archivo Excel no cumple con la plantilla OE2."""

    def __init__(self, filepath: str, sheet: str, missing_fields: list[str]) -> None:
        super().__init__(
            f"Estructura inválida en '{filepath}', hoja '{sheet}'",
            detail=f"Campos faltantes: {', '.join(missing_fields)}",
        )


class InvalidIndicatorCodeError(DataIngestionError):
    """El código de indicador no sigue el formato XX.Y.Z."""

    def __init__(self, code: str) -> None:
        super().__init__(
            f"Código de indicador inválido: '{code}'",
            detail="El formato esperado es XX.Y.Z (ej: IT.1.1, GR.2.3)",
        )


# ---- Errores de normalización ----

class NormalizationError(MadurezIAError):
    """Error durante la normalización de un indicador en la capa Silver."""


class QualitativeEncodingError(NormalizationError):
    """No se pudo codificar un valor cualitativo."""

    def __init__(self, value: str, indicator_id: str) -> None:
        super().__init__(
            f"Valor cualitativo no reconocido: '{value}' en indicador {indicator_id}",
            detail="El valor no coincide con ninguna categoría del mapeo base ni especial",
        )


class QuantitativeNormalizationError(NormalizationError):
    """Error en la normalización de un valor cuantitativo."""

    def __init__(self, indicator_id: str, reason: str) -> None:
        super().__init__(
            f"Error de normalización cuantitativa en {indicator_id}",
            detail=reason,
        )


class MissingBenchmarkError(NormalizationError):
    """No se encontraron benchmarks regionales para la normalización min-max."""

    def __init__(self, indicator_id: str) -> None:
        super().__init__(
            f"Benchmarks regionales no disponibles para {indicator_id}",
            detail="Se requieren valores min/max de los 3 países para normalización",
        )


# ---- Errores de datos faltantes ----

class MissingDataError(MadurezIAError):
    """Error durante el tratamiento de datos faltantes."""


class InsufficientCompletenessError(MissingDataError):
    """La completitud de datos para un país está por debajo del umbral."""

    def __init__(self, country: str, completeness: float, threshold: float) -> None:
        super().__init__(
            f"País '{country}' no evaluable: completitud {completeness:.1%} < {threshold:.1%}",
            detail="Se requiere al menos 70% de indicadores disponibles",
        )


# ---- Errores de agregación ----

class AggregationError(MadurezIAError):
    """Error durante la agregación ponderada en la capa Gold."""


class WeightSumError(AggregationError):
    """Los pesos de las dimensiones o subdimensiones no suman 1.0."""

    def __init__(self, level: str, actual_sum: float) -> None:
        super().__init__(
            f"Los pesos del nivel '{level}' suman {actual_sum:.4f} en lugar de 1.0",
            detail="Verifique los pesos en config/model_config.yaml",
        )


# ---- Errores de pipeline ----

class PipelineError(MadurezIAError):
    """Error en la ejecución del pipeline."""


class LayerDependencyError(PipelineError):
    """Una capa del pipeline se ejecutó sin que la capa previa haya completado."""

    def __init__(self, current_layer: str, required_layer: str) -> None:
        super().__init__(
            f"Capa '{current_layer}' requiere que '{required_layer}' se ejecute primero",
            detail="Ejecute el pipeline en orden: Bronze → Silver → Gold",
        )
