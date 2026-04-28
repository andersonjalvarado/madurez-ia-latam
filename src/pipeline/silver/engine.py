"""
Motor de la capa Silver del pipeline Medallion.

Orquesta cuatro procesos secuenciales:
S1 — Codificación cualitativa (Algoritmo 1)
S2 — Normalización cuantitativa (Algoritmo 2)
S3 — Tratamiento de datos faltantes (Algoritmo 3)
S4 — Validación cruzada

Produce ``silver_normalized.jsonl``.
"""

from __future__ import annotations

from collections import defaultdict
from pathlib import Path
from typing import Any

from src.shared.config import ConfigManager
from src.shared.constants import (
    BRONZE_INDICATORS_FILE,
    SILVER_NORMALIZED_FILE,
    NormalizationType,
)
from src.shared.exceptions import LayerDependencyError
from src.shared.interfaces import IEngine, IPipelineObserver
from src.shared.models import AuditEntry, BronzeRecord, SilverRecord
from src.pipeline.silver.qualitative import QualitativeEncoder
from src.pipeline.silver.quantitative import QuantitativeNormalizer
from src.pipeline.silver.missing_data import MissingDataHandler
from src.pipeline.silver.cross_validator import CrossValidator
from src.utils.helpers import read_jsonl, write_jsonl, now_iso


class SilverEngine(IEngine):
    """Motor de procesamiento Silver.

    Transforma registros Bronze en valores normalizados [0-100]
    con trazabilidad completa.

    Args:
        config: Gestor de configuración.
        observer: Observador para logging y auditoría.
        qualitative_encoder: Estrategia de codificación cualitativa.
        quantitative_normalizer: Estrategia de normalización cuantitativa.
        missing_data_handler: Gestor de datos faltantes.
        cross_validator: Validador cruzado.
    """

    def __init__(
        self,
        config: ConfigManager,
        observer: IPipelineObserver,
        qualitative_encoder: QualitativeEncoder,
        quantitative_normalizer: QuantitativeNormalizer,
        missing_data_handler: MissingDataHandler,
        cross_validator: CrossValidator,
    ) -> None:
        self._config = config
        self._observer = observer
        self._qual_encoder = qualitative_encoder
        self._quant_normalizer = quantitative_normalizer
        self._missing_handler = missing_data_handler
        self._cross_validator = cross_validator

    def validate_prerequisites(self) -> bool:
        """Verifica que exista el dataset Bronze.

        Returns:
            True si bronze_indicators.jsonl existe y no está vacío.

        Raises:
            LayerDependencyError: Si la capa Bronze no se ejecutó.
        """
        bronze_file = self._config.get_bronze_path() / BRONZE_INDICATORS_FILE
        if not bronze_file.exists():
            raise LayerDependencyError("silver", "bronze")
        records = read_jsonl(bronze_file)
        if not records:
            raise LayerDependencyError("silver", "bronze")
        return True

    def run(self, **kwargs: Any) -> dict[str, Any]:
        """Ejecuta el procesamiento Silver completo.

        Returns:
            Estadísticas: records_processed, normalized, imputed, outliers.
        """
        self.validate_prerequisites()
        self._observer.log_layer_start("silver")

        # Leer datos Bronze
        bronze_path = self._config.get_bronze_path() / BRONZE_INDICATORS_FILE
        bronze_data = read_jsonl(bronze_path)

        stats: dict[str, Any] = {
            "records_input": len(bronze_data),
            "records_normalized": 0,
            "qualitative_encoded": 0,
            "quantitative_normalized": 0,
            "imputed": 0,
            "outliers_detected": 0,
            "errors": 0,
        }

        # Agrupar por indicador para benchmarks regionales
        by_indicator: dict[str, list[dict[str, Any]]] = defaultdict(list)
        for rec in bronze_data:
            by_indicator[rec["indicador_id"]].append(rec)

        # S1 + S2: Normalizar cada registro
        silver_records: list[SilverRecord] = []
        all_normalized: dict[str, dict[str, float | None]] = defaultdict(dict)

        for record_dict in bronze_data:
            try:
                bronze_rec = BronzeRecord.from_dict(record_dict)
                silver_rec = self._normalize_record(bronze_rec, by_indicator)
                silver_records.append(silver_rec)
                stats["records_normalized"] += 1

                if bronze_rec.tipo_dato == "cualitativo":
                    stats["qualitative_encoded"] += 1
                else:
                    stats["quantitative_normalized"] += 1

                all_normalized[bronze_rec.pais_id][bronze_rec.indicador_id] = (
                    silver_rec.valor_normalizado
                )

                self._observer.on_record_normalized(silver_rec)

            except Exception as e:
                stats["errors"] += 1
                self._observer.on_error(
                    "silver",
                    f"Error normalizando {record_dict.get('indicador_id', '?')}",
                    str(e),
                )

        # S3: Tratamiento de datos faltantes
        all_expected = list(self._config.get_all_normalization_types().keys())
        for country_id, country_values in all_normalized.items():
            missing_ids = [ind for ind in all_expected if ind not in country_values]
            for ind_id in missing_ids:
                other_vals: dict[str, float] = {}
                for other_c, other_data in all_normalized.items():
                    if other_c != country_id and ind_id in other_data:
                        val = other_data[ind_id]
                        if val is not None:
                            other_vals[other_c] = val

                try:
                    imputed_val, quality, method = self._missing_handler.impute_missing(
                        ind_id, country_id, "2025", other_vals
                    )
                    norm_info = self._config.get_normalization_type(ind_id)
                    silver_rec = SilverRecord(
                        indicador_id=ind_id,
                        pais_id=country_id,
                        periodo="2025",
                        valor_crudo="FALTANTE",
                        valor_numerico=None,
                        valor_normalizado=imputed_val,
                        factor_calidad=quality,
                        tipo_dato=norm_info.get("type", "cuantitativo"),
                        tipo_normalizacion=norm_info.get("type", ""),
                        metodo_normalizacion=method,
                        es_imputado=True,
                        metodo_imputacion=method,
                    )
                    silver_records.append(silver_rec)
                    all_normalized[country_id][ind_id] = imputed_val
                    stats["imputed"] += 1
                except Exception as e:
                    stats["errors"] += 1
                    self._observer.on_error("silver", f"Imputación fallida: {ind_id}", str(e))

        # S4: Validación cruzada
        for silver_rec in silver_records:
            indicator_values = {
                c: data.get(silver_rec.indicador_id, 0.0)
                for c, data in all_normalized.items()
                if silver_rec.indicador_id in data
            }
            validation = self._cross_validator.validate_record(
                indicator_id=silver_rec.indicador_id,
                pais_id=silver_rec.pais_id,
                value=silver_rec.valor_normalizado,
                all_country_values=indicator_values,
            )
            silver_rec.flag_outlier = validation["is_outlier"]
            silver_rec.flag_rango_valido = validation["range_valid"]
            if validation["is_outlier"]:
                stats["outliers_detected"] += 1

        # Persistir resultados
        output_path = self._config.get_silver_path()
        output_path.mkdir(parents=True, exist_ok=True)
        write_jsonl(
            [r.to_dict() for r in silver_records],
            output_path / SILVER_NORMALIZED_FILE,
        )

        self._observer.log_layer_complete("silver", stats)
        return stats

    def _normalize_record(
        self,
        record: BronzeRecord,
        by_indicator: dict[str, list[dict[str, Any]]],
    ) -> SilverRecord:
        """Normaliza un registro Bronze individual.

        Args:
            record: Registro Bronze.
            by_indicator: Todos los registros agrupados por indicador.

        Returns:
            SilverRecord con valor normalizado.
        """
        norm_info = self._config.get_normalization_type(record.indicador_id)
        norm_type = norm_info.get("type", "cantidad_absoluta")

        valor_numerico: float | None = None
        valor_normalizado: float = 0.0
        factor_calidad: float = 1.0
        metodo: str = ""

        if record.tipo_dato == "cualitativo" or norm_type == NormalizationType.CUALITATIVO.value:
            # S1: Codificación cualitativa
            valor_normalizado, factor_calidad = self._qual_encoder.normalize(
                record.valor_crudo, record.indicador_id
            )
            metodo = "codificacion_cualitativa"
        else:
            # S2: Normalización cuantitativa
            # Parsear valor numérico
            try:
                raw_str = str(record.valor_crudo).replace(",", ".").replace("%", "").strip()
                valor_numerico = float(raw_str)
            except (ValueError, TypeError):
                valor_numerico = None

            if valor_numerico is not None:
                # Calcular benchmarks regionales
                benchmarks = self._compute_benchmarks(record.indicador_id, by_indicator)
                all_values = benchmarks.pop("_all_values", [])

                valor_normalizado, factor_calidad = self._quant_normalizer.normalize(
                    valor_numerico,
                    record.indicador_id,
                    benchmarks=benchmarks,
                    all_values=all_values,
                )
                metodo = f"normalizacion_{norm_type}"
            else:
                # Valor no parseable — intentar como cualitativo
                valor_normalizado, factor_calidad = self._qual_encoder.normalize(
                    record.valor_crudo, record.indicador_id
                )
                metodo = "fallback_cualitativo"

        # Registrar auditoría
        self._observer.on_audit_entry(AuditEntry(
            indicador_id=record.indicador_id,
            pais_id=record.pais_id,
            periodo=record.periodo,
            capa="silver",
            operacion="normalizacion",
            valor_entrada=str(record.valor_crudo),
            valor_salida=f"{valor_normalizado:.2f}",
            metodo=metodo,
            justificacion=f"Tipo: {norm_type}, Factor calidad: {factor_calidad}",
        ))

        return SilverRecord(
            indicador_id=record.indicador_id,
            pais_id=record.pais_id,
            periodo=record.periodo,
            valor_crudo=record.valor_crudo,
            valor_numerico=valor_numerico,
            valor_normalizado=valor_normalizado,
            factor_calidad=factor_calidad,
            tipo_dato=record.tipo_dato,
            tipo_normalizacion=norm_type,
            metodo_normalizacion=metodo,
            fuente_primaria=record.fuente_primaria,
            url_fuente=record.url_fuente,
            observaciones=record.observaciones,
            nombre_indicador=record.nombre_indicador,
        )

    def _compute_benchmarks(
        self,
        indicator_id: str,
        by_indicator: dict[str, list[dict[str, Any]]],
    ) -> dict[str, Any]:
        """Calcula benchmarks regionales para un indicador.

        Args:
            indicator_id: Código del indicador.
            by_indicator: Registros agrupados por indicador.

        Returns:
            Dict con min_regional, max_regional, _all_values.
        """
        records = by_indicator.get(indicator_id, [])
        values: list[float] = []

        for rec in records:
            raw = str(rec.get("valor_crudo", "")).replace(",", ".").replace("%", "").strip()
            try:
                values.append(float(raw))
            except (ValueError, TypeError):
                continue

        if not values:
            return {"min_regional": 0, "max_regional": 100, "_all_values": []}

        norm_info = self._config.get_normalization_type(indicator_id)

        return {
            "min_regional": min(values),
            "max_regional": max(values),
            "total_countries": norm_info.get("total_countries", 133),
            "max_scale": norm_info.get("max_scale", 10),
            "_all_values": values,
        }
