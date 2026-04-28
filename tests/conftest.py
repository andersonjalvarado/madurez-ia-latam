"""
Fixtures compartidas para todos los tests.

Proporciona:
- Configuración temporal con archivos YAML de prueba
- Archivos Excel de ejemplo con estructura OE2
- Registros Bronze/Silver de muestra
- Directorios temporales para cada capa
"""

from __future__ import annotations

import json
import os
import shutil
import tempfile
from pathlib import Path
from typing import Any, Generator

import openpyxl
import pytest
import yaml

from src.shared.config import ConfigManager
from src.shared.logger import AuditLogger


# ---- Configuración de prueba ----

SAMPLE_CONFIG: dict[str, Any] = {
    "project": {"name": "Test Project", "version": "0.0.1"},
    "countries": {
        "BR": {"name": "Brasil", "iso_code": "BRA", "region": "Sudamerica"},
        "MX": {"name": "México", "iso_code": "MEX", "region": "Norteamerica"},
        "CO": {"name": "Colombia", "iso_code": "COL", "region": "Andina"},
    },
    "dimensions": {
        "IT": {
            "name": "Infraestructura Tecnológica",
            "weight": 0.25,
            "subdimensions": {
                "IT.1": {
                    "name": "Capacidad de Cómputo",
                    "weight_local": 0.20,
                    "indicators": ["IT.1.1", "IT.1.2", "IT.1.3"],
                },
                "IT.2": {
                    "name": "Conectividad y Redes",
                    "weight_local": 0.20,
                    "indicators": ["IT.2.1", "IT.2.2", "IT.2.3"],
                },
                "IT.3": {
                    "name": "Centros de Datos",
                    "weight_local": 0.20,
                    "indicators": ["IT.3.1", "IT.3.2", "IT.3.3"],
                },
                "IT.4": {
                    "name": "Servicios Cloud",
                    "weight_local": 0.20,
                    "indicators": ["IT.4.1", "IT.4.2", "IT.4.3"],
                },
                "IT.5": {
                    "name": "Infraestructura de Datos",
                    "weight_local": 0.20,
                    "indicators": ["IT.5.1", "IT.5.2", "IT.5.3"],
                },
            },
        },
        "TC": {
            "name": "Talento y Capacidades",
            "weight": 0.30,
            "subdimensions": {
                "TC.1": {"name": "Talento Especializado", "weight_local": 0.25, "indicators": ["TC.1.1", "TC.1.2", "TC.1.3"]},
                "TC.2": {"name": "Formación", "weight_local": 0.20, "indicators": ["TC.2.1", "TC.2.2", "TC.2.3"]},
                "TC.3": {"name": "Alfabetización Digital", "weight_local": 0.20, "indicators": ["TC.3.1", "TC.3.2", "TC.3.3"]},
                "TC.4": {"name": "Retención de Talento", "weight_local": 0.20, "indicators": ["TC.4.1", "TC.4.2", "TC.4.3"]},
                "TC.5": {"name": "Cultura de Innovación", "weight_local": 0.15, "indicators": ["TC.5.1", "TC.5.2", "TC.5.3"]},
            },
        },
        "GR": {
            "name": "Gobernanza y Regulación",
            "weight": 0.20,
            "subdimensions": {
                "GR.1": {"name": "Marco Regulatorio", "weight_local": 0.25, "indicators": ["GR.1.1", "GR.1.2", "GR.1.3"]},
                "GR.2": {"name": "Regulación Financiera", "weight_local": 0.25, "indicators": ["GR.2.1", "GR.2.2", "GR.2.3"]},
                "GR.3": {"name": "Protección de Datos", "weight_local": 0.20, "indicators": ["GR.3.1", "GR.3.2", "GR.3.3"]},
                "GR.4": {"name": "Ética", "weight_local": 0.15, "indicators": ["GR.4.1", "GR.4.2", "GR.4.3"]},
                "GR.5": {"name": "Gobernanza Institucional", "weight_local": 0.15, "indicators": ["GR.5.1", "GR.5.2", "GR.5.3"]},
            },
        },
        "IA": {
            "name": "Innovación y Adopción",
            "weight": 0.25,
            "subdimensions": {
                "IA.1": {"name": "Casos de Uso", "weight_local": 0.25, "indicators": ["IA.1.1", "IA.1.2", "IA.1.3"]},
                "IA.2": {"name": "Ecosistema", "weight_local": 0.20, "indicators": ["IA.2.1", "IA.2.2", "IA.2.3"]},
                "IA.3": {"name": "Inversión", "weight_local": 0.20, "indicators": ["IA.3.1", "IA.3.2", "IA.3.3"]},
                "IA.4": {"name": "I+D", "weight_local": 0.15, "indicators": ["IA.4.1", "IA.4.2", "IA.4.3"]},
                "IA.5": {"name": "Adopción", "weight_local": 0.20, "indicators": ["IA.5.1", "IA.5.2", "IA.5.3"]},
            },
        },
    },
    "maturity_levels": {
        1: {"name": "Exploratorio", "range_min": 0, "range_max": 20, "description": "Inicial"},
        2: {"name": "Emergente", "range_min": 21, "range_max": 40, "description": "Pilotos"},
        3: {"name": "Definido", "range_min": 41, "range_max": 60, "description": "Sistemático"},
        4: {"name": "Gestionado", "range_min": 61, "range_max": 80, "description": "Optimización"},
        5: {"name": "Optimizado", "range_min": 81, "range_max": 100, "description": "Líder"},
    },
    "qualitative_mapping": {
        "base": {
            "inexistente": 0, "no existe": 0,
            "propuesto": 25, "contemplada": 25, "en desarrollo": 25,
            "en progreso": 50, "parcialmente implementado": 50,
            "vigente": 75, "implementado": 75, "operativo": 75,
            "maduro": 100, "avanzado": 100, "referente": 100,
        },
        "special": {"fase 1": 25, "fase 2": 50, "fase 3": 75, "fase 4": 100},
    },
    "normalization_types": {
        "GR.1.1": {"type": "cualitativo", "unit": "Estado"},
        "GR.1.2": {"type": "cualitativo", "unit": "Estado"},
        "GR.1.3": {"type": "cualitativo", "unit": "Estado"},
        "IT.1.1": {"type": "cantidad_absoluta", "unit": "TFLOPS"},
        "IT.2.1": {"type": "porcentaje_directo", "unit": "%"},
        "IT.5.1": {"type": "indice_0_100", "unit": "índice"},
        "IA.1.3": {"type": "ranking_inverso", "unit": "ranking", "total_countries": 133},
        "TC.4.2": {"type": "escala_invertida", "unit": "escala 0-10", "max_scale": 10},
        "IA.3.1": {"type": "moneda_usd", "unit": "USD millones"},
    },
    "missing_data": {"completeness_threshold": 0.70, "imputation_quality_factor": 0.80},
    "confidence": {"z_score": 1.96},
    "paths": {
        "raw_excel": "data/raw/excel",
        "bronze": "data/bronze",
        "silver": "data/silver",
        "gold": "data/gold",
    },
    "excel_fields": [
        "Código Indicador", "Nombre Indicador", "País",
        "Valor Numérico", "Unidad de Medida", "Fuente Primaria",
        "URL Exacta", "Año/Período Dato", "Fecha Recolección",
        "Tipo de Dato", "Completitud", "Observaciones",
        "Recolectado Por", "Verificado Por",
    ],
}


@pytest.fixture
def tmp_project_dir() -> Generator[Path, None, None]:
    """Crea un directorio temporal con estructura del proyecto."""
    tmp = Path(tempfile.mkdtemp())
    for sub in ["config", "data/raw/excel", "data/bronze", "data/silver", "data/gold", "logs"]:
        (tmp / sub).mkdir(parents=True, exist_ok=True)

    # Escribir config
    config_path = tmp / "config" / "model_config.yaml"
    with open(config_path, "w") as f:
        yaml.dump(SAMPLE_CONFIG, f, allow_unicode=True, default_flow_style=False)

    yield tmp
    shutil.rmtree(tmp, ignore_errors=True)


@pytest.fixture
def sample_config(tmp_project_dir: Path) -> ConfigManager:
    """ConfigManager con configuración de prueba."""
    ConfigManager.reset()
    config = ConfigManager(tmp_project_dir / "config" / "model_config.yaml")
    return config


@pytest.fixture
def sample_logger(tmp_project_dir: Path) -> AuditLogger:
    """AuditLogger apuntando al directorio temporal."""
    return AuditLogger(log_dir=tmp_project_dir / "logs", enable_console=False)


def create_sample_excel(
    filepath: Path,
    indicators: list[dict[str, Any]],
) -> None:
    """Crea un archivo Excel de muestra con formato OE2.

    Args:
        filepath: Ruta del archivo a crear.
        indicators: Lista de dicts con datos de indicadores.
    """
    wb = openpyxl.Workbook()
    wb.remove(wb.active)  # type: ignore

    for ind in indicators:
        ws = wb.create_sheet(title=ind.get("code", "X.0.0"))
        fields = [
            ("Campo", "Valor"),
            ("Código Indicador", ind.get("code", "")),
            ("Nombre Indicador", ind.get("name", "")),
            ("País", ind.get("country", "")),
            ("Valor Numérico", ind.get("value", "")),
            ("Unidad de Medida", ind.get("unit", "")),
            ("Fuente Primaria", ind.get("source", "Test Source")),
            ("URL Exacta", ind.get("url", "https://example.com")),
            ("Año/Período Dato", ind.get("period", "2025")),
            ("Fecha Recolección", ind.get("date", "2026-01-01")),
            ("Tipo de Dato", ind.get("data_type", "Primario")),
            ("Completitud", ind.get("completeness", 1)),
            ("Observaciones", ind.get("notes", "")),
            ("Recolectado Por", ind.get("collector", "Test")),
            ("Verificado Por", ind.get("verifier", "")),
        ]
        for row_idx, (field, value) in enumerate(fields, 1):
            ws.cell(row=row_idx, column=1, value=field)
            ws.cell(row=row_idx, column=2, value=value)

    filepath.parent.mkdir(parents=True, exist_ok=True)
    wb.save(str(filepath))


@pytest.fixture
def sample_excel_gr(tmp_project_dir: Path) -> Path:
    """Crea un archivo GR_Brasil.xlsx de muestra."""
    filepath = tmp_project_dir / "data" / "raw" / "excel" / "GR_Brasil.xlsx"
    indicators = [
        {"code": "GR.1.1", "name": "Ley/marco regulatorio IA", "country": "Brasil", "value": "En progreso", "unit": "Estado"},
        {"code": "GR.1.2", "name": "Estrategia nacional IA", "country": "Brasil", "value": "Vigente", "unit": "Estado"},
        {"code": "GR.1.3", "name": "Clasificación riesgos IA", "country": "Brasil", "value": "Propuesto", "unit": "Estado"},
    ]
    create_sample_excel(filepath, indicators)
    return filepath


@pytest.fixture
def sample_bronze_records() -> list[dict[str, Any]]:
    """Registros Bronze de muestra."""
    return [
        {
            "indicador_id": "GR.1.1", "nombre_indicador": "Ley IA",
            "pais_id": "BR", "valor_crudo": "En progreso", "unidad_medida": "Estado",
            "tipo_dato": "cualitativo", "fuente_primaria": "Senado",
            "url_fuente": "https://senado.leg.br", "periodo": "2025",
            "fecha_recoleccion": "2026-01-24", "tipo_registro": "primario",
            "completitud": 1.0, "observaciones": "", "recolectado_por": "Test",
            "verificado_por": "", "fecha_ingesta": "2026-01-24T10:00:00",
            "hash_fuente": "abc123", "archivo_origen": "GR_Brasil.xlsx",
        },
        {
            "indicador_id": "GR.1.2", "nombre_indicador": "Estrategia IA",
            "pais_id": "BR", "valor_crudo": "Vigente", "unidad_medida": "Estado",
            "tipo_dato": "cualitativo", "fuente_primaria": "GOV BR",
            "url_fuente": "https://gov.br", "periodo": "2025",
            "fecha_recoleccion": "2026-01-24", "tipo_registro": "primario",
            "completitud": 1.0, "observaciones": "", "recolectado_por": "Test",
            "verificado_por": "", "fecha_ingesta": "2026-01-24T10:00:00",
            "hash_fuente": "abc123", "archivo_origen": "GR_Brasil.xlsx",
        },
        {
            "indicador_id": "IT.2.1", "nombre_indicador": "Banda ancha fija",
            "pais_id": "BR", "valor_crudo": "85.5", "unidad_medida": "%",
            "tipo_dato": "cuantitativo", "fuente_primaria": "ITU",
            "url_fuente": "https://itu.int", "periodo": "2025",
            "fecha_recoleccion": "2026-01-24", "tipo_registro": "primario",
            "completitud": 1.0, "observaciones": "", "recolectado_por": "Test",
            "verificado_por": "", "fecha_ingesta": "2026-01-24T10:00:00",
            "hash_fuente": "def456", "archivo_origen": "IT_Brasil.xlsx",
        },
    ]


@pytest.fixture(autouse=True)
def reset_config_singleton() -> Generator[None, None, None]:
    """Resetea el singleton de ConfigManager entre tests."""
    ConfigManager.reset()
    yield
    ConfigManager.reset()
