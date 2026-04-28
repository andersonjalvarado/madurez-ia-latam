"""Test de integración del pipeline completo Bronze → Silver → Gold."""

from pathlib import Path
from typing import Any

import pytest

from tests.conftest import create_sample_excel
from src.shared.config import ConfigManager
from src.shared.factory import ProcessorFactory
from src.shared.logger import AuditLogger
from src.utils.helpers import read_json, read_jsonl


class TestPipelineIntegration:
    """Ejecuta el pipeline completo con datos de prueba."""

    def _create_full_test_data(self, excel_dir: Path) -> None:
        """Crea archivos Excel para todas las dimensiones/países."""
        countries = [("Brasil", "BR"), ("México", "MX"), ("Colombia", "CO")]
        dimensions = {
            "GR": [
                ("GR.1.1", "Ley IA", "cualitativo", "En progreso"),
                ("GR.1.2", "Estrategia IA", "cualitativo", "Vigente"),
                ("GR.1.3", "Clasificación riesgos", "cualitativo", "Propuesto"),
            ],
            "IT": [
                ("IT.1.1", "GPU TFLOPS", "cuantitativo", "500"),
                ("IT.2.1", "Banda ancha %", "cuantitativo", "85"),
                ("IT.5.1", "Datos abiertos", "cuantitativo", "65"),
            ],
        }

        for country_name, _ in countries:
            for dim, indicators in dimensions.items():
                filepath = excel_dir / f"{dim}_{country_name}.xlsx"
                records = []
                for code, name, dtype, value in indicators:
                    # Variar valores por país
                    if country_name == "México":
                        if isinstance(value, str) and value.isdigit():
                            value = str(int(value) - 50)
                    elif country_name == "Colombia":
                        if isinstance(value, str) and value.isdigit():
                            value = str(int(value) - 100)

                    records.append({
                        "code": code,
                        "name": name,
                        "country": country_name,
                        "value": value,
                        "unit": "Estado" if dtype == "cualitativo" else "%",
                    })
                create_sample_excel(filepath, records)

    def test_full_pipeline(self, tmp_project_dir: Path, sample_config: ConfigManager) -> None:
        """Pipeline completo Bronze → Silver → Gold produce resultados."""
        excel_dir = tmp_project_dir / "data" / "raw" / "excel"
        self._create_full_test_data(excel_dir)

        logger = AuditLogger(log_dir=tmp_project_dir / "logs", enable_console=False)
        factory = ProcessorFactory(config=sample_config, audit_logger=logger)

        # Bronze
        bronze_engine = factory.create_engine("bronze")
        bronze_stats = bronze_engine.run()
        assert bronze_stats["total_records"] > 0
        assert bronze_stats["errors"] == 0

        # Verificar archivo Bronze
        bronze_file = tmp_project_dir / "data" / "bronze" / "bronze_indicators.jsonl"
        assert bronze_file.exists()
        bronze_records = read_jsonl(bronze_file)
        assert len(bronze_records) > 0

        # Silver
        silver_engine = factory.create_engine("silver")
        silver_stats = silver_engine.run()
        assert silver_stats["records_normalized"] > 0

        # Verificar archivo Silver
        silver_file = tmp_project_dir / "data" / "silver" / "silver_normalized.jsonl"
        assert silver_file.exists()
        silver_records = read_jsonl(silver_file)
        assert len(silver_records) > 0

        # Verificar que valores normalizados están en [0, 100]
        for rec in silver_records:
            assert 0.0 <= rec["valor_normalizado"] <= 100.0

        # Gold
        gold_engine = factory.create_engine("gold")
        gold_stats = gold_engine.run()
        assert gold_stats["countries_processed"] > 0

        # Verificar archivos Gold
        gold_dir = tmp_project_dir / "data" / "gold"
        total_file = gold_dir / "gold_scores_total.json"
        assert total_file.exists()

        profiles = read_json(total_file)
        assert len(profiles) > 0

        # Verificar estructura de perfil
        for p in profiles:
            assert "pais_id" in p
            assert "score_total" in p
            assert "nivel_madurez" in p
            assert 0.0 <= p["score_total"] <= 100.0
            assert 1 <= p["nivel_madurez"] <= 5

    def test_pipeline_layer_dependency(self, tmp_project_dir: Path, sample_config: ConfigManager) -> None:
        """Silver falla si Bronze no se ejecutó."""
        from src.shared.exceptions import LayerDependencyError
        logger = AuditLogger(log_dir=tmp_project_dir / "logs", enable_console=False)
        factory = ProcessorFactory(config=sample_config, audit_logger=logger)

        silver_engine = factory.create_engine("silver")
        with pytest.raises(LayerDependencyError):
            silver_engine.run()
