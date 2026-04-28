"""
Paquete compartido: interfaces, modelos, configuración y utilidades.

Exporta los componentes principales para uso en todo el proyecto.
"""

from src.shared.config import ConfigManager
from src.shared.constants import (
    CountryID,
    DataType,
    DimensionID,
    MaturityLevel,
    NormalizationType,
    PipelineLayer,
)
from src.shared.exceptions import MadurezIAError
from src.shared.factory import ProcessorFactory
from src.shared.logger import AuditLogger
from src.shared.repository import ExcelRepository

__all__ = [
    "ConfigManager",
    "CountryID",
    "DataType",
    "DimensionID",
    "MaturityLevel",
    "NormalizationType",
    "PipelineLayer",
    "MadurezIAError",
    "ProcessorFactory",
    "AuditLogger",
    "ExcelRepository",
]
