# Implementation Plan — Modelo de Madurez IA LATAM

## Proyecto: Evaluación de Madurez en Adopción de IA — Sector Financiero Latinoamericano
**Última actualización:** Sesión 2 — Abril 2026

---

## Índice Completo de Scripts

### Capa Shared (src/utils/) — ✅ Sesión 1
| # | Archivo | Descripción | Estado |
|---|---------|-------------|--------|
| 1 | `src/__init__.py` | Init del paquete src | ✅ |
| 2 | `src/utils/__init__.py` | Init de utilidades | ✅ |
| 3 | `src/utils/config_manager.py` | ConfigManager (Singleton) — carga model_config.yaml | ✅ |
| 4 | `src/utils/audit_logger.py` | AuditLogger (Observer) — logging de transformaciones | ✅ |
| 5 | `src/utils/exceptions.py` | Excepciones tipadas del pipeline | ✅ |
| 6 | `src/utils/models.py` | Modelos de datos (dataclasses/Pydantic) | ✅ |
| 7 | `config/model_config.yaml` | Pesos AHP, umbrales, mapeos, benchmarks | ✅ |

### Capa Bronze (src/pipeline/bronze/) — ✅ Sesión 1
| # | Archivo | Descripción | Estado |
|---|---------|-------------|--------|
| 8 | `src/pipeline/__init__.py` | Init del paquete pipeline | ✅ |
| 9 | `src/pipeline/bronze/__init__.py` | Init de Bronze Engine | ✅ |
| 10 | `src/pipeline/bronze/engine.py` | BronzeEngine — orquestador de ingesta | ✅ |
| 11 | `src/pipeline/bronze/excel_repository.py` | ExcelRepository (Repository Pattern) | ✅ |
| 12 | `src/pipeline/bronze/validator.py` | Validador de estructura 15 campos | ✅ |
| 13 | `src/pipeline/bronze/typifier.py` | Tipificador cuali/cuanti | ✅ |

### Capa Silver (src/pipeline/silver/) — ✅ Sesión 1
| # | Archivo | Descripción | Estado |
|---|---------|-------------|--------|
| 14 | `src/pipeline/silver/__init__.py` | Init de Silver Engine | ✅ |
| 15 | `src/pipeline/silver/engine.py` | SilverEngine — orquestador normalización | ✅ |
| 16 | `src/pipeline/silver/qualitative_encoder.py` | Algoritmo 1 — codificación cualitativa | ✅ |
| 17 | `src/pipeline/silver/quantitative_normalizer.py` | Algoritmo 2 — normalización cuantitativa (6 tipos) | ✅ |
| 18 | `src/pipeline/silver/missing_data_handler.py` | Algoritmo 3 — imputación con factor 0.8 | ✅ |
| 19 | `src/pipeline/silver/cross_validator.py` | Validación cruzada IQR | ✅ |

### Capa Gold (src/pipeline/gold/) — ✅ Sesión 1
| # | Archivo | Descripción | Estado |
|---|---------|-------------|--------|
| 20 | `src/pipeline/gold/__init__.py` | Init de Gold Engine | ✅ |
| 21 | `src/pipeline/gold/engine.py` | GoldEngine — orquestador de agregación | ✅ |
| 22 | `src/pipeline/gold/weighted_aggregator.py` | Algoritmo 4 — agregación AHP + IC 95% | ✅ |
| 23 | `src/pipeline/gold/maturity_classifier.py` | Clasificación en 5 niveles de madurez | ✅ |

### API REST (src/api/) — ✅ Sesión 1 + 🔧 Sesión 2
| # | Archivo | Descripción | Estado |
|---|---------|-------------|--------|
| 24 | `src/api/__init__.py` | Init de la API | ✅ |
| 25 | `src/api/main.py` | FastAPI app + 7 endpoints | ✅ (🔧 agregar rag_router) |
| 26 | `src/api/rag_router.py` | Router RAG: POST /rag/query, GET /rag/status, POST /rag/reindex | ✅ Sesión 2 |

### Módulo RAG (src/rag/) — ✅ Sesión 2
| # | Archivo | Descripción | Estado |
|---|---------|-------------|--------|
| 27 | `src/rag/__init__.py` | Init y exports del módulo RAG | ✅ |
| 28 | `src/rag/document_parser.py` | Parser de Excel OE2 + Gold JSON → documentos textuales | ✅ |
| 29 | `src/rag/vectorstore_manager.py` | Gestor ChromaDB — indexación y búsqueda vectorial | ✅ |
| 30 | `src/rag/rag_chain.py` | Cadena LangChain: retriever → prompt → Ollama | ✅ |
| 31 | `src/rag/indexer.py` | Coordinador de indexación offline (Facade) | ✅ |

### Orquestación Airflow (airflow/) — ✅ Sesión 2
| # | Archivo | Descripción | Estado |
|---|---------|-------------|--------|
| 32 | `airflow/dags/pipeline_medallion.py` | DAG: Bronze → Silver → Gold → RAG Indexing | ✅ |
| 33 | `airflow/plugins/__init__.py` | Placeholder para plugins custom | ✅ |

### Frontend Dashboard (frontend/) — ✅ Sesión 2
| # | Archivo | Descripción | Estado |
|---|---------|-------------|--------|
| 34 | `frontend/package.json` | Dependencias React + Chart.js + D3 + Tailwind | ✅ |
| 35 | `frontend/tailwind.config.js` | Config Tailwind con tema custom | ✅ |
| 36 | `frontend/postcss.config.js` | Config PostCSS | ✅ |
| 37 | `frontend/public/index.html` | HTML base con Google Fonts | ✅ |
| 38 | `frontend/src/index.js` | Entry point React | ✅ |
| 39 | `frontend/src/index.css` | Tailwind directives + custom components | ✅ |
| 40 | `frontend/src/App.js` | Router con 5 rutas del dashboard | ✅ |
| 41 | `frontend/src/services/api.js` | Cliente Axios — 7 endpoints + RAG | ✅ |
| 42 | `frontend/src/hooks/useApi.js` | Hook de data fetching | ✅ |
| 43 | `frontend/src/components/Layout.js` | Layout con sidebar de navegación | ✅ |
| 44 | `frontend/src/components/StatusIndicators.js` | Loading, Error, Badge, Selectors | ✅ |
| 45 | `frontend/src/components/RadarChart.js` | Radar de 4 dimensiones (Chart.js) | ✅ |
| 46 | `frontend/src/components/HeatmapChart.js` | Heatmap países × dimensiones (D3.js) | ✅ |
| 47 | `frontend/src/components/BarChart.js` | Barras agrupadas comparativas (Chart.js) | ✅ |
| 48 | `frontend/src/components/ChatWidget.js` | Widget de chat RAG | ✅ |
| 49 | `frontend/src/pages/RegionalPage.js` | Vista Regional — heatmap + cards | ✅ |
| 50 | `frontend/src/pages/CountryPage.js` | Vista País — radar + drill-down | ✅ |
| 51 | `frontend/src/pages/ComparePage.js` | Vista Comparativa — radar + barras | ✅ |
| 52 | `frontend/src/pages/IndicatorsPage.js` | Vista Indicadores — tabla + trazabilidad | ✅ |
| 53 | `frontend/src/pages/ChatPage.js` | Vista Chat RAG | ✅ |

### Tests — ✅ Sesión 1 + ✅ Sesión 2
| # | Archivo | Cubre | Estado |
|---|---------|-------|--------|
| 54-75 | `tests/unit/test_*.py` (Sesión 1) | Bronze, Silver, Gold, API, Utils | ✅ 75 tests |
| 76 | `tests/unit/test_document_parser.py` | src/rag/document_parser.py | ✅ Sesión 2 |
| 77 | `tests/unit/test_vectorstore_manager.py` | src/rag/vectorstore_manager.py | ✅ Sesión 2 |
| 78 | `tests/unit/test_rag_chain.py` | src/rag/rag_chain.py | ✅ Sesión 2 |
| 79 | `tests/unit/test_rag_indexer.py` | src/rag/indexer.py | ✅ Sesión 2 |
| 80 | `tests/unit/test_pipeline_medallion_dag.py` | airflow/dags/pipeline_medallion.py | ✅ Sesión 2 |

### Otros
| # | Archivo | Descripción | Estado |
|---|---------|-------------|--------|
| 81 | `run_pipeline.py` | CLI para ejecutar pipeline | ✅ Sesión 1 |
| 82 | `requirements.txt` | Dependencias Python pinned | ✅ Sesión 1 |
| 83 | `pyproject.toml` | Config proyecto + pytest | ✅ Sesión 1 |
| 84 | `.env` | Variables de entorno | ✅ Setup_Guide |
| 85 | `.gitignore` | Exclusiones Git | ✅ Setup_Guide |

---

## Resumen

| Capa | Scripts | Tests | Estado |
|------|---------|-------|--------|
| Shared/Utils | 7 | incluidos en unit tests | ✅ |
| Bronze | 6 | incluidos en unit tests | ✅ |
| Silver | 6 | incluidos en unit tests | ✅ |
| Gold | 4 | incluidos en unit tests | ✅ |
| API | 3 | incluidos en unit tests | ✅ (🔧 mod) |
| RAG | 5 | 4 test files | ✅ |
| Airflow | 2 | 1 test file | ✅ |
| Frontend | 20 | via npm test | ✅ |
| **TOTAL** | **53 Python + 20 JS** | **80+ tests** | **✅ COMPLETO** |
