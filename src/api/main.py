"""
Punto de entrada de la API REST.

Configura la aplicación FastAPI con CORS, documentación
OpenAPI automática y montaje de rutas.

Ejecutar:
    uvicorn src.api.main:app --host 0.0.0.0 --port 8000 --reload
"""

from __future__ import annotations

from contextlib import asynccontextmanager
from typing import AsyncGenerator

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from src.api.routes import router
from src.api.rag_router import router as rag_router
from src.shared.config import ConfigManager


@asynccontextmanager
async def lifespan(app: FastAPI) -> AsyncGenerator[None, None]:
    """Inicializa ConfigManager al arrancar la API."""
    ConfigManager()
    yield
    ConfigManager.reset()


app = FastAPI(
    title="Modelo de Madurez IA — Sector Financiero LATAM",
    description=(
        "API REST para el Modelo de Evaluación de Madurez en la "
        "Adopción de IA en el Sector Financiero Latinoamericano. "
        "Expone scores por país, dimensión y subdimensión con "
        "trazabilidad completa desde fuentes hasta scores Gold."
    ),
    version="1.0.0",
    lifespan=lifespan,
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

app.include_router(router)
app.include_router(rag_router)

@app.get("/")
def root() -> dict[str, str]:
    """Endpoint raíz con información básica."""
    return {
        "project": "Modelo de Madurez IA — LATAM",
        "version": "1.0.0",
        "docs": "/docs",
    }
