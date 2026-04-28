"""
Interfaces abstractas del proyecto (SOLID — Dependency Inversion Principle).

Define los contratos que implementan los componentes del pipeline:
- IEngine: motor de cada capa Medallion
- IRepository: acceso a datos (Repository Pattern)
- INormalizationStrategy: algoritmos de normalización (Strategy Pattern)
- IPipelineObserver: logging y monitoreo (Observer Pattern)
"""

from __future__ import annotations

from abc import ABC, abstractmethod
from typing import Any

from src.shared.models import (
    AuditEntry,
    BronzeRecord,
    CountryProfile,
    SilverRecord,
)


# ---- Strategy Pattern: normalización ----

class INormalizationStrategy(ABC):
    """Interfaz para estrategias de normalización (OE3 Algoritmos 1-2).

    Permite intercambiar algoritmos de normalización para datos
    cualitativos y cuantitativos sin modificar el motor Silver.
    """

    @abstractmethod
    def normalize(self, value: Any, indicator_id: str, **kwargs: Any) -> tuple[float, float]:
        """Normaliza un valor crudo a escala 0-100.

        Args:
            value: Valor crudo (str para cualitativos, float para cuantitativos).
            indicator_id: Código del indicador (ej: "GR.1.1").
            **kwargs: Parámetros adicionales (benchmarks, tipo normalización, etc.).

        Returns:
            Tupla (valor_normalizado, factor_calidad).
        """

    @abstractmethod
    def can_handle(self, tipo_dato: str) -> bool:
        """Indica si esta estrategia puede manejar el tipo de dato dado.

        Args:
            tipo_dato: "cuantitativo" o "cualitativo".

        Returns:
            True si la estrategia es aplicable.
        """


# ---- Observer Pattern: monitoreo del pipeline ----

class IPipelineObserver(ABC):
    """Observador del pipeline para logging y auditoría.

    Recibe notificaciones de cada operación del pipeline
    para registrar trazabilidad completa.
    """

    @abstractmethod
    def on_record_ingested(self, record: BronzeRecord) -> None:
        """Notifica la ingesta de un registro Bronze.

        Args:
            record: Registro Bronze ingestado.
        """

    @abstractmethod
    def on_record_normalized(self, record: SilverRecord) -> None:
        """Notifica la normalización de un registro Silver.

        Args:
            record: Registro Silver normalizado.
        """

    @abstractmethod
    def on_score_calculated(self, pais_id: str, entidad_id: str, score: float) -> None:
        """Notifica el cálculo de un score Gold.

        Args:
            pais_id: País evaluado.
            entidad_id: Subdimensión, dimensión o "TOTAL".
            score: Score calculado.
        """

    @abstractmethod
    def on_audit_entry(self, entry: AuditEntry) -> None:
        """Registra una entrada de auditoría.

        Args:
            entry: Entrada de auditoría con trazabilidad completa.
        """

    @abstractmethod
    def on_error(self, layer: str, message: str, detail: str | None = None) -> None:
        """Notifica un error en el pipeline.

        Args:
            layer: Capa donde ocurrió el error (bronze/silver/gold).
            message: Mensaje descriptivo del error.
            detail: Detalle adicional.
        """


# ---- Repository Pattern: acceso a datos ----

class IRepository(ABC):
    """Interfaz de acceso a datos (Repository Pattern).

    Abstrae la lectura de archivos Excel organizados por país y dimensión.
    """

    @abstractmethod
    def list_available_files(self) -> list[dict[str, str]]:
        """Lista los archivos de datos disponibles.

        Returns:
            Lista de dicts con 'dimension', 'country', 'filepath'.
        """

    @abstractmethod
    def read_indicators(self, dimension: str, country: str) -> list[dict[str, Any]]:
        """Lee todos los indicadores de una dimensión/país desde Excel.

        Args:
            dimension: Código de dimensión (IT, TC, GR, IA).
            country: Código de país (BR, MX, CO).

        Returns:
            Lista de diccionarios con los campos de la plantilla OE2.
        """

    @abstractmethod
    def get_file_hash(self, filepath: str) -> str:
        """Calcula el hash MD5 de un archivo para detección de cambios.

        Args:
            filepath: Ruta al archivo.

        Returns:
            Hash MD5 como cadena hexadecimal.
        """


# ---- Engine: motor de cada capa ----

class IEngine(ABC):
    """Interfaz para los motores de cada capa Medallion.

    Cada capa (Bronze, Silver, Gold) implementa este contrato
    para garantizar una interfaz uniforme de ejecución.
    """

    @abstractmethod
    def run(self, **kwargs: Any) -> dict[str, Any]:
        """Ejecuta el procesamiento de la capa.

        Args:
            **kwargs: Parámetros de configuración específicos de la capa.

        Returns:
            Dict con estadísticas de ejecución (records_processed, errors, etc.).
        """

    @abstractmethod
    def validate_prerequisites(self) -> bool:
        """Verifica que las dependencias de la capa estén satisfechas.

        Returns:
            True si la capa puede ejecutarse.

        Raises:
            LayerDependencyError: Si falta una capa previa requerida.
        """
