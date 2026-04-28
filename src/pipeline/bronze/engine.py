"""
Motor de la capa Bronze del pipeline Medallion.

Orquesta la ingesta de datos desde archivos Excel, validación
estructural, tipificación automática y registro de metadatos.
Produce ``bronze_indicators.jsonl`` y ``bronze_sources.json``.
"""

from __future__ import annotations

from pathlib import Path
from typing import Any

from src.shared.config import ConfigManager
from src.shared.constants import (
    BRONZE_INDICATORS_FILE,
    BRONZE_SOURCES_FILE,
    DimensionID,
    CountryID,
)
from src.shared.exceptions import DataIngestionError, ExcelFileNotFoundError, LayerDependencyError
from src.shared.interfaces import IEngine, IPipelineObserver, IRepository
from src.shared.models import AuditEntry, BronzeRecord
from src.pipeline.bronze.validator import BronzeValidator
from src.pipeline.bronze.typifier import Typifier
from src.utils.helpers import now_iso, parse_date, write_json, write_jsonl


class BronzeEngine(IEngine):
    """Motor de ingesta Bronze.

    Lee archivos Excel por dimensión/país, valida estructura,
    tipifica datos y persiste registros en JSON Lines.

    Args:
        config: Gestor de configuración.
        repository: Repositorio de archivos Excel.
        observer: Observador para logging y auditoría.
    """

    def __init__(
        self,
        config: ConfigManager,
        repository: IRepository,
        observer: IPipelineObserver,
    ) -> None:
        self._config = config
        self._repo = repository
        self._observer = observer
        self._validator = BronzeValidator()
        self._typifier = Typifier(config)

    def validate_prerequisites(self) -> bool:
        """Verifica que existan archivos Excel para procesar.

        Returns:
            True si hay al menos un archivo disponible.
        """
        files = self._repo.list_available_files()
        return len(files) > 0

    def run(self, **kwargs: Any) -> dict[str, Any]:
        """Ejecuta la ingesta Bronze completa.

        Itera sobre todas las combinaciones dimensión × país,
        lee los archivos Excel, valida, tipifica y persiste.

        Returns:
            Estadísticas de ejecución.
        """
        self._observer.log_layer_start("bronze")

        output_path = self._config.get_bronze_path()
        output_path.mkdir(parents=True, exist_ok=True)

        all_records: list[dict[str, Any]] = []
        sources: list[dict[str, Any]] = []
        stats: dict[str, Any] = {
            "total_files": 0,
            "total_records": 0,
            "valid_records": 0,
            "warnings": 0,
            "errors": 0,
        }

        dimensions = [d.value for d in DimensionID]
        countries = [c.value for c in CountryID]

        for dim in dimensions:
            for country in countries:
                try:
                    records = self._repo.read_indicators(dim, country)
                    if not records:
                        self._observer.log_warning(
                            "bronze",
                            f"Sin datos para {dim}_{country}",
                        )
                        continue

                    stats["total_files"] += 1
                    filepath = records[0].get("_archivo_origen", f"{dim}_{country}.xlsx")

                    # Validar estructura
                    validation = self._validator.validate_batch(records, filepath)
                    stats["warnings"] += validation["warning_count"]
                    stats["errors"] += validation["error_count"]

                    # Tipificar y transformar a BronzeRecords
                    self._typifier.classify_batch(records)

                    for raw in records:
                        bronze_rec = self._to_bronze_record(raw, filepath)
                        all_records.append(bronze_rec.to_dict())
                        stats["valid_records"] += 1

                        self._observer.on_record_ingested(bronze_rec)
                        self._observer.on_audit_entry(AuditEntry(
                            indicador_id=bronze_rec.indicador_id,
                            pais_id=bronze_rec.pais_id,
                            periodo=bronze_rec.periodo,
                            capa="bronze",
                            operacion="ingesta",
                            valor_entrada=str(bronze_rec.valor_crudo),
                            valor_salida=str(bronze_rec.valor_crudo),
                            metodo="lectura_excel",
                            justificacion="Dato crudo preservado sin transformación",
                        ))

                    # Registrar fuente
                    file_hash = self._repo.get_file_hash(filepath)
                    sources.append({
                        "dimension": dim,
                        "country": country,
                        "filepath": filepath,
                        "hash_md5": file_hash,
                        "records_count": len(records),
                        "ingestion_timestamp": now_iso(),
                    })

                except ExcelFileNotFoundError:
                    self._observer.log_warning(
                        "bronze",
                        f"Archivo no encontrado para {dim}_{country} (omitido)",
                    )
                except DataIngestionError as e:
                    stats["errors"] += 1
                    self._observer.on_error("bronze", str(e))
                except Exception as e:
                    stats["errors"] += 1
                    self._observer.on_error(
                        "bronze",
                        f"Error inesperado procesando {dim}_{country}",
                        str(e),
                    )

        stats["total_records"] = len(all_records)

        # Persistir resultados
        write_jsonl(all_records, output_path / BRONZE_INDICATORS_FILE)
        write_json(sources, output_path / BRONZE_SOURCES_FILE)

        self._observer.log_layer_complete("bronze", stats)
        return stats

    def _to_bronze_record(
        self,
        raw: dict[str, Any],
        filepath: str,
    ) -> BronzeRecord:
        """Convierte un registro Excel crudo en BronzeRecord.

        Args:
            raw: Diccionario leído del Excel.
            filepath: Ruta del archivo fuente.

        Returns:
            BronzeRecord con metadatos de ingesta.
        """
        country_raw = str(raw.get("País", ""))
        country_id = self._resolve_country(country_raw)

        return BronzeRecord(
            indicador_id=str(raw.get("Código Indicador", "")),
            nombre_indicador=str(raw.get("Nombre Indicador", "")),
            pais_id=country_id,
            valor_crudo=str(raw.get("Valor Numérico", "")),
            unidad_medida=str(raw.get("Unidad de Medida", "")),
            tipo_dato=str(raw.get("tipo_dato", "cuantitativo")),
            fuente_primaria=str(raw.get("Fuente Primaria", "")),
            url_fuente=str(raw.get("URL Exacta", "")),
            periodo=str(raw.get("Año/Período Dato", "")),
            fecha_recoleccion=parse_date(raw.get("Fecha Recolección")),
            tipo_registro=str(raw.get("Tipo de Dato", "Primario")).lower(),
            completitud=float(raw.get("Completitud", 1.0)),
            observaciones=str(raw.get("Observaciones", "")),
            recolectado_por=str(raw.get("Recolectado Por", "")),
            verificado_por=str(raw.get("Verificado Por", "")),
            fecha_ingesta=now_iso(),
            hash_fuente=self._repo.get_file_hash(filepath) if Path(filepath).exists() else "",
            archivo_origen=filepath,
        )

    def _resolve_country(self, country_name: str) -> str:
        """Resuelve nombre de país a código ISO-2.

        Args:
            country_name: Nombre del país.

        Returns:
            Código ISO-2 (BR, MX, CO).
        """
        mapping = {"brasil": "BR", "méxico": "MX", "mexico": "MX", "colombia": "CO"}
        return mapping.get(country_name.lower().strip(), country_name.upper()[:2])
