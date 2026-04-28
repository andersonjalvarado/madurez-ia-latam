"""Tests para la API REST."""

from pathlib import Path
from typing import Any

import pytest
from fastapi.testclient import TestClient

from tests.conftest import create_sample_excel
from src.shared.config import ConfigManager
from src.shared.factory import ProcessorFactory
from src.shared.logger import AuditLogger
from src.api.main import app


@pytest.fixture
def api_client_with_data(tmp_project_dir: Path, sample_config: ConfigManager) -> TestClient:
    """Crea un client con pipeline ejecutado."""
    # Crear datos mínimos
    excel_dir = tmp_project_dir / "data" / "raw" / "excel"
    countries = [("Brasil", "BR"), ("México", "MX"), ("Colombia", "CO")]
    for country_name, _ in countries:
        filepath = excel_dir / f"GR_{country_name}.xlsx"
        create_sample_excel(filepath, [
            {"code": "GR.1.1", "name": "Ley IA", "country": country_name, "value": "En progreso", "unit": "Estado"},
            {"code": "GR.1.2", "name": "Estrategia IA", "country": country_name, "value": "Vigente", "unit": "Estado"},
            {"code": "GR.1.3", "name": "Riesgos", "country": country_name, "value": "Propuesto", "unit": "Estado"},
        ])

    logger = AuditLogger(log_dir=tmp_project_dir / "logs", enable_console=False)
    factory = ProcessorFactory(config=sample_config, audit_logger=logger)

    for layer in ["bronze", "silver", "gold"]:
        factory.create_engine(layer).run()

    return TestClient(app)


class TestAPI:
    """Tests para los endpoints de la API."""

    def test_root(self, api_client_with_data: TestClient) -> None:
        """GET / retorna info del proyecto."""
        resp = api_client_with_data.get("/")
        assert resp.status_code == 200
        assert "project" in resp.json()

    def test_health(self, api_client_with_data: TestClient) -> None:
        """GET /api/v1/health retorna estado."""
        resp = api_client_with_data.get("/api/v1/health")
        assert resp.status_code == 200
        data = resp.json()
        assert data["status"] == "ok"

    def test_scores_country(self, api_client_with_data: TestClient) -> None:
        """GET /api/v1/scores/BR retorna score de Brasil."""
        resp = api_client_with_data.get("/api/v1/scores/BR")
        assert resp.status_code == 200
        data = resp.json()
        assert data["pais_id"] == "BR"
        assert 0 <= data["score_total"] <= 100
        assert 1 <= data["nivel_madurez"] <= 5

    def test_scores_not_found(self, api_client_with_data: TestClient) -> None:
        """GET /api/v1/scores/XX retorna 404."""
        resp = api_client_with_data.get("/api/v1/scores/XX")
        assert resp.status_code == 404

    def test_radar(self, api_client_with_data: TestClient) -> None:
        """GET /api/v1/radar/BR retorna datos radar."""
        resp = api_client_with_data.get("/api/v1/radar/BR")
        assert resp.status_code == 200
        data = resp.json()
        assert len(data["labels"]) == 4
        assert len(data["values"]) == 4

    def test_heatmap(self, api_client_with_data: TestClient) -> None:
        """GET /api/v1/heatmap retorna la matriz."""
        resp = api_client_with_data.get("/api/v1/heatmap")
        assert resp.status_code == 200
        data = resp.json()
        assert len(data["dimensiones"]) == 4

    def test_weights(self, api_client_with_data: TestClient) -> None:
        """GET /api/v1/metadata/weights retorna pesos AHP."""
        resp = api_client_with_data.get("/api/v1/metadata/weights")
        assert resp.status_code == 200
        data = resp.json()
        total = sum(data["dimensiones"].values())
        assert abs(total - 1.0) < 0.01

    def test_indicator_detail(self, api_client_with_data: TestClient) -> None:
        """GET /api/v1/indicators/GR.1.1 retorna detalle."""
        resp = api_client_with_data.get("/api/v1/indicators/GR.1.1")
        assert resp.status_code == 200
        data = resp.json()
        assert len(data) >= 1
        assert data[0]["indicador_id"] == "GR.1.1"
