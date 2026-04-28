"""
Tests unitarios para airflow/dags/pipeline_medallion.py.

Verifica la estructura del DAG, las dependencias entre tareas
y la configuración sin ejecutar las tareas reales.
"""

from __future__ import annotations

import sys
from pathlib import Path
from unittest.mock import MagicMock, patch

import pytest

# ── Setup: agregar directorio del DAG al path ──────────────────────
_dag_dir = str(Path(__file__).resolve().parents[2] / "airflow" / "dags")
if _dag_dir not in sys.path:
    sys.path.insert(0, _dag_dir)


# ── Fixtures ────────────────────────────────────────────────────────


@pytest.fixture
def dag():
    """Importa y retorna el DAG de pipeline Medallion."""
    # Necesitamos importar dinámicamente para evitar problemas
    # con la inicialización de Airflow en el entorno de test
    try:
        from airflow.models import DagBag

        dagbag = DagBag(
            dag_folder=_dag_dir,
            include_examples=False,
        )
        dag = dagbag.dags.get("pipeline_medallion_madurez_ia")
        return dag
    except ImportError:
        pytest.skip("Apache Airflow no instalado en entorno de test")


# ── Tests: Estructura del DAG ──────────────────────────────────────


class TestDAGStructure:
    """Tests para la estructura y configuración del DAG."""

    def test_dag_loaded(self, dag):
        """Verifica que el DAG se carga sin errores."""
        assert dag is not None
        assert dag.dag_id == "pipeline_medallion_madurez_ia"

    def test_dag_tags(self, dag):
        """Verifica los tags del DAG."""
        assert "madurez-ia" in dag.tags
        assert "medallion" in dag.tags
        assert "pipeline" in dag.tags

    def test_dag_schedule(self, dag):
        """Verifica que el schedule es manual (None)."""
        assert dag.schedule_interval is None

    def test_dag_catchup_disabled(self, dag):
        """Verifica que catchup está deshabilitado."""
        assert dag.catchup is False

    def test_dag_has_four_tasks(self, dag):
        """Verifica que el DAG tiene exactamente 4 tareas."""
        assert len(dag.tasks) == 4

    def test_task_ids(self, dag):
        """Verifica los IDs de las tareas."""
        task_ids = {task.task_id for task in dag.tasks}
        expected = {"bronze_engine", "silver_engine", "gold_engine", "rag_indexing"}
        assert task_ids == expected


class TestDAGDependencies:
    """Tests para las dependencias entre tareas."""

    def test_bronze_is_first(self, dag):
        """Verifica que Bronze no tiene dependencias upstream."""
        bronze = dag.get_task("bronze_engine")
        assert len(bronze.upstream_list) == 0

    def test_silver_depends_on_bronze(self, dag):
        """Verifica que Silver depende de Bronze."""
        silver = dag.get_task("silver_engine")
        upstream_ids = {t.task_id for t in silver.upstream_list}
        assert "bronze_engine" in upstream_ids

    def test_gold_depends_on_silver(self, dag):
        """Verifica que Gold depende de Silver."""
        gold = dag.get_task("gold_engine")
        upstream_ids = {t.task_id for t in gold.upstream_list}
        assert "silver_engine" in upstream_ids

    def test_rag_depends_on_gold(self, dag):
        """Verifica que RAG depende de Gold."""
        rag = dag.get_task("rag_indexing")
        upstream_ids = {t.task_id for t in rag.upstream_list}
        assert "gold_engine" in upstream_ids

    def test_rag_is_last(self, dag):
        """Verifica que RAG no tiene tareas downstream."""
        rag = dag.get_task("rag_indexing")
        assert len(rag.downstream_list) == 0

    def test_sequential_execution_order(self, dag):
        """Verifica el orden completo: Bronze → Silver → Gold → RAG."""
        bronze = dag.get_task("bronze_engine")
        silver = dag.get_task("silver_engine")
        gold = dag.get_task("gold_engine")
        rag = dag.get_task("rag_indexing")

        # Bronze → Silver
        assert silver in bronze.downstream_list
        # Silver → Gold
        assert gold in silver.downstream_list
        # Gold → RAG
        assert rag in gold.downstream_list


class TestDAGDefaultArgs:
    """Tests para los argumentos por defecto del DAG."""

    def test_owner(self, dag):
        """Verifica el propietario del DAG."""
        assert dag.default_args.get("owner") == "anderson_alvarado"

    def test_retries(self, dag):
        """Verifica la configuración de reintentos."""
        assert dag.default_args.get("retries") == 1

    def test_email_on_failure_disabled(self, dag):
        """Verifica que no se envían emails en falla."""
        assert dag.default_args.get("email_on_failure") is False


# ── Tests: Funciones callable (sin ejecutar el pipeline real) ──────


class TestTaskCallables:
    """Tests para las funciones callable de cada tarea."""

    @patch("src.pipeline.bronze.engine.BronzeEngine")
    def test_bronze_callable_returns_stats(self, MockEngine):
        """Verifica que run_bronze_engine retorna estadísticas."""
        mock_engine = MockEngine.return_value
        mock_engine.run.return_value = {
            "files_processed": 12,
            "indicators_extracted": 180,
            "validation_errors": 0,
        }

        from airflow.dags.pipeline_medallion import run_bronze_engine

        result = run_bronze_engine(ti=MagicMock())

        assert result["status"] == "success"
        assert result["files_processed"] == 12

    @patch("src.pipeline.silver.engine.SilverEngine")
    def test_silver_callable_returns_stats(self, MockEngine):
        """Verifica que run_silver_engine retorna estadísticas."""
        mock_engine = MockEngine.return_value
        mock_engine.run.return_value = {
            "indicators_normalized": 180,
            "qualitative_coded": 42,
            "quantitative_normalized": 138,
            "missing_imputed": 3,
        }

        from airflow.dags.pipeline_medallion import run_silver_engine

        result = run_silver_engine(ti=MagicMock())

        assert result["status"] == "success"
        assert result["indicators_normalized"] == 180

    @patch("src.pipeline.gold.engine.GoldEngine")
    def test_gold_callable_returns_stats(self, MockEngine):
        """Verifica que run_gold_engine retorna estadísticas."""
        mock_engine = MockEngine.return_value
        mock_engine.run.return_value = {
            "countries_processed": 3,
            "scores_calculated": 63,
        }

        from airflow.dags.pipeline_medallion import run_gold_engine

        result = run_gold_engine(ti=MagicMock())

        assert result["status"] == "success"
        assert result["countries_processed"] == 3

    @patch("src.rag.indexer.RAGIndexer")
    def test_rag_callable_returns_stats(self, MockIndexer):
        """Verifica que run_rag_indexing retorna estadísticas."""
        from src.rag.indexer import IndexingResult

        mock_indexer = MockIndexer.return_value
        mock_indexer.run_full_indexing.return_value = IndexingResult(
            total_documents=50,
            total_chunks=200,
            excel_documents=40,
            gold_documents=10,
            duration_seconds=15.3,
            success=True,
        )

        from airflow.dags.pipeline_medallion import run_rag_indexing

        result = run_rag_indexing(ti=MagicMock())

        assert result["status"] == "success"
        assert result["total_chunks"] == 200
