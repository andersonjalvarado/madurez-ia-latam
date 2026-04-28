"""
Fábrica de procesadores del pipeline (Factory Pattern).

Crea instancias correctamente configuradas de los motores
de cada capa (Bronze, Silver, Gold) y sus componentes internos.
Centraliza la lógica de inyección de dependencias.
"""

from __future__ import annotations

from pathlib import Path
from typing import TYPE_CHECKING

from src.shared.config import ConfigManager
from src.shared.constants import PipelineLayer
from src.shared.logger import AuditLogger
from src.shared.repository import ExcelRepository

if TYPE_CHECKING:
    from src.shared.interfaces import IEngine


class ProcessorFactory:
    """Fábrica para crear procesadores del pipeline Medallion.

    Centraliza la creación de instancias con sus dependencias
    correctamente inyectadas (DI / IoC).

    Args:
        config: Gestor de configuración.
        audit_logger: Logger de auditoría.
    """

    def __init__(
        self,
        config: ConfigManager | None = None,
        audit_logger: AuditLogger | None = None,
    ) -> None:
        self._config = config or ConfigManager()
        self._logger = audit_logger or AuditLogger(
            log_dir=self._config.get_project_root() / "logs"
        )

    @property
    def config(self) -> ConfigManager:
        """Acceso al ConfigManager."""
        return self._config

    @property
    def logger(self) -> AuditLogger:
        """Acceso al AuditLogger."""
        return self._logger

    def create_repository(self, base_path: str | Path | None = None) -> ExcelRepository:
        """Crea un ExcelRepository configurado.

        Args:
            base_path: Ruta al directorio de archivos Excel.
                Si None, usa la ruta de configuración.

        Returns:
            Instancia de ExcelRepository.
        """
        if base_path is None:
            base_path = self._config.get_raw_excel_path()
        return ExcelRepository(base_path)

    def create_engine(self, layer: str | PipelineLayer) -> IEngine:
        """Crea un motor para la capa especificada.

        Args:
            layer: Capa del pipeline ("bronze", "silver", "gold").

        Returns:
            Instancia del motor correspondiente.

        Raises:
            ValueError: Si la capa no es válida.
        """
        layer_str = layer.value if isinstance(layer, PipelineLayer) else layer.lower()

        if layer_str == PipelineLayer.BRONZE.value:
            return self._create_bronze_engine()
        elif layer_str == PipelineLayer.SILVER.value:
            return self._create_silver_engine()
        elif layer_str == PipelineLayer.GOLD.value:
            return self._create_gold_engine()
        else:
            raise ValueError(f"Capa no reconocida: '{layer_str}'. Use: bronze, silver, gold")

    def _create_bronze_engine(self) -> IEngine:
        """Crea el motor Bronze con sus dependencias.

        Returns:
            Instancia de BronzeEngine.
        """
        from src.pipeline.bronze.engine import BronzeEngine

        repository = self.create_repository()
        return BronzeEngine(
            config=self._config,
            repository=repository,
            observer=self._logger,
        )

    def _create_silver_engine(self) -> IEngine:
        """Crea el motor Silver con sus dependencias.

        Returns:
            Instancia de SilverEngine.
        """
        from src.pipeline.silver.engine import SilverEngine
        from src.pipeline.silver.qualitative import QualitativeEncoder
        from src.pipeline.silver.quantitative import QuantitativeNormalizer
        from src.pipeline.silver.missing_data import MissingDataHandler
        from src.pipeline.silver.cross_validator import CrossValidator

        return SilverEngine(
            config=self._config,
            observer=self._logger,
            qualitative_encoder=QualitativeEncoder(self._config),
            quantitative_normalizer=QuantitativeNormalizer(self._config),
            missing_data_handler=MissingDataHandler(self._config, self._logger),
            cross_validator=CrossValidator(),
        )

    def _create_gold_engine(self) -> IEngine:
        """Crea el motor Gold con sus dependencias.

        Returns:
            Instancia de GoldEngine.
        """
        from src.pipeline.gold.engine import GoldEngine
        from src.pipeline.gold.aggregator import WeightedAggregator
        from src.pipeline.gold.classifier import MaturityClassifier

        return GoldEngine(
            config=self._config,
            observer=self._logger,
            aggregator=WeightedAggregator(self._config),
            classifier=MaturityClassifier(self._config),
        )
