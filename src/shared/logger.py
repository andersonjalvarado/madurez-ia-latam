"""
Logger estructurado y auditor del pipeline (Observer Pattern).

Implementa IPipelineObserver para registrar cada operación
del pipeline con trazabilidad completa.  Utiliza ``loguru``
para logging estructurado con rotación de archivos y ``json``
para el log de auditoría persistente.
"""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any

from loguru import logger

from src.shared.interfaces import IPipelineObserver
from src.shared.models import AuditEntry, BronzeRecord, SilverRecord


class AuditLogger(IPipelineObserver):
    """Observador del pipeline que registra logging + auditoría.

    Combina dos mecanismos:
    1. **Logging operativo** (loguru): mensajes con niveles DEBUG-ERROR
       para monitoreo en tiempo real del pipeline.
    2. **Log de auditoría** (JSON Lines): registro persistente de cada
       transformación para trazabilidad académica (OE3 §5).

    Args:
        log_dir: Directorio para archivos de log.
        audit_file: Nombre del archivo de auditoría JSONL.
        enable_console: Si True, también imprime en consola.
    """

    def __init__(
        self,
        log_dir: str | Path = "logs",
        audit_file: str = "audit_trail.jsonl",
        enable_console: bool = True,
    ) -> None:
        self._log_dir = Path(log_dir)
        self._log_dir.mkdir(parents=True, exist_ok=True)
        self._audit_path = self._log_dir / audit_file
        self._observers: list[IPipelineObserver] = []

        # Configurar loguru
        logger.remove()  # Eliminar handler por defecto
        if enable_console:
            logger.add(
                lambda msg: print(msg, end=""),
                format="<green>{time:HH:mm:ss}</green> | <level>{level:<8}</level> | <cyan>{extra[layer]:<7}</cyan> | {message}",
                level="INFO",
                filter=lambda record: "layer" in record["extra"],
            )
        logger.add(
            str(self._log_dir / "pipeline_{time:YYYY-MM-DD}.log"),
            format="{time:YYYY-MM-DD HH:mm:ss} | {level:<8} | {extra[layer]:<7} | {message}",
            level="DEBUG",
            rotation="10 MB",
            retention="30 days",
            encoding="utf-8",
            filter=lambda record: "layer" in record["extra"],
        )

    # ---- Registro de observadores adicionales ----

    def attach(self, observer: IPipelineObserver) -> None:
        """Registra un observador adicional.

        Args:
            observer: Observador a registrar.
        """
        self._observers.append(observer)

    def detach(self, observer: IPipelineObserver) -> None:
        """Desregistra un observador.

        Args:
            observer: Observador a eliminar.
        """
        self._observers.remove(observer)

    # ---- Implementación de IPipelineObserver ----

    def on_record_ingested(self, record: BronzeRecord) -> None:
        """Registra la ingesta de un registro Bronze.

        Args:
            record: Registro Bronze ingestado.
        """
        logger.bind(layer="BRONZE").info(
            "Ingestado: {ind} | {pais} | valor='{val}'",
            ind=record.indicador_id,
            pais=record.pais_id,
            val=str(record.valor_crudo)[:50],
        )
        for obs in self._observers:
            obs.on_record_ingested(record)

    def on_record_normalized(self, record: SilverRecord) -> None:
        """Registra la normalización de un registro Silver.

        Args:
            record: Registro Silver normalizado.
        """
        logger.bind(layer="SILVER").info(
            "Normalizado: {ind} | {pais} | '{crudo}' → {norm:.2f} (q={q})",
            ind=record.indicador_id,
            pais=record.pais_id,
            crudo=str(record.valor_crudo)[:30],
            norm=record.valor_normalizado,
            q=record.factor_calidad,
        )
        for obs in self._observers:
            obs.on_record_normalized(record)

    def on_score_calculated(self, pais_id: str, entidad_id: str, score: float) -> None:
        """Registra el cálculo de un score Gold.

        Args:
            pais_id: País evaluado.
            entidad_id: Subdimensión, dimensión o "TOTAL".
            score: Score calculado.
        """
        logger.bind(layer="GOLD").info(
            "Score: {pais} | {entidad} = {score:.2f}",
            pais=pais_id,
            entidad=entidad_id,
            score=score,
        )
        for obs in self._observers:
            obs.on_score_calculated(pais_id, entidad_id, score)

    def on_audit_entry(self, entry: AuditEntry) -> None:
        """Persiste una entrada de auditoría en el archivo JSONL.

        Args:
            entry: Entrada de auditoría.
        """
        with open(self._audit_path, "a", encoding="utf-8") as f:
            f.write(json.dumps(entry.to_dict(), ensure_ascii=False) + "\n")

        logger.bind(layer=entry.capa.upper()).debug(
            "Audit: {op} | {ind} | '{vin}' → '{vout}' | método={met}",
            op=entry.operacion,
            ind=entry.indicador_id,
            vin=str(entry.valor_entrada)[:20],
            vout=str(entry.valor_salida)[:20],
            met=entry.metodo,
        )
        for obs in self._observers:
            obs.on_audit_entry(entry)

    def on_error(self, layer: str, message: str, detail: str | None = None) -> None:
        """Registra un error en el pipeline.

        Args:
            layer: Capa donde ocurrió el error.
            message: Mensaje descriptivo.
            detail: Detalle adicional.
        """
        full_msg = f"{message}" + (f" | {detail}" if detail else "")
        logger.bind(layer=layer.upper()).error(full_msg)
        for obs in self._observers:
            obs.on_error(layer, message, detail)

    # ---- Métodos de conveniencia ----

    def log_layer_start(self, layer: str) -> None:
        """Registra el inicio de una capa del pipeline.

        Args:
            layer: Nombre de la capa (bronze/silver/gold).
        """
        separator = "=" * 20
        logger.bind(layer=layer.upper()).info(
            "{sep} INICIANDO CAPA {layer} {sep}",
            sep=separator,
            layer=layer.upper(),
        )

    def log_layer_complete(self, layer: str, stats: dict[str, Any]) -> None:
        """Registra la finalización de una capa del pipeline.

        Args:
            layer: Nombre de la capa.
            stats: Estadísticas de ejecución.
        """
        logger.bind(layer=layer.upper()).info(
            "Capa {layer} completada: {stats}",
            layer=layer.upper(),
            stats=json.dumps(stats, ensure_ascii=False),
        )

    def log_warning(self, layer: str, message: str) -> None:
        """Registra una advertencia.

        Args:
            layer: Nombre de la capa.
            message: Mensaje de advertencia.
        """
        logger.bind(layer=layer.upper()).warning(message)
