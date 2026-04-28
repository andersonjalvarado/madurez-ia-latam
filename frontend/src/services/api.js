/**
 * Cliente API para el backend FastAPI.
 *
 * Encapsula las llamadas a los 7 endpoints REST del OE3
 * más el endpoint RAG, con manejo de errores consistente.
 *
 * Base URL configurable vía variable de entorno REACT_APP_API_URL
 * o proxy de create-react-app (package.json → "proxy").
 */

import axios from "axios";

const API_BASE = process.env.REACT_APP_API_URL || "";

const api = axios.create({
  baseURL: API_BASE,
  timeout: 30000,
  headers: { "Content-Type": "application/json" },
});

// ── Interceptor de errores ─────────────────────────────────

api.interceptors.response.use(
  (response) => response,
  (error) => {
    const msg = error.response?.data?.detail || error.message || "Error de red";
    console.error(`[API Error] ${error.config?.url}: ${msg}`);
    return Promise.reject(error);
  }
);

// ── Endpoints del modelo (OE3 §6) ─────────────────────────

/**
 * GET /api/v1/scores/{pais}
 * Score total y dimensional para un país.
 */
export const getScoresByCountry = (countryCode) =>
  api.get(`/api/v1/scores/${countryCode}`).then((r) => r.data);

/**
 * GET /api/v1/scores/compare?paises=BR,MX,CO
 * Comparativa entre países seleccionados.
 */
export const getScoresCompare = (countryCodes = ["BR", "MX", "CO"]) =>
  api
    .get("/api/v1/scores/compare", {
      params: { paises: countryCodes.join(",") },
    })
    .then((r) => r.data.paises);

/**
 * GET /api/v1/dimension/{dim}/{pais}
 * Detalle de subdimensiones e indicadores.
 */
export const getDimensionDetail = (dimensionCode, countryCode) =>
  api
    .get(`/api/v1/dimension/${dimensionCode}/${countryCode}`)
    .then((r) => r.data);

/**
 * GET /api/v1/radar/{pais}
 * Datos formateados para gráfico radar.
 */
export const getRadarData = (countryCode) =>
  api.get(`/api/v1/radar/${countryCode}`).then((r) => r.data);

/**
 * GET /api/v1/heatmap
 * Matriz países × dimensiones para heatmap.
 * Normalizes cell fields to { country, dimension, score } for D3.
 */
export const getHeatmapData = () =>
  api.get("/api/v1/heatmap").then((r) =>
    (r.data.data || []).map((cell) => ({
      country: cell.pais_id,
      dimension: cell.dimension_id,
      score: cell.score,
      nivel_madurez: cell.nivel_madurez,
    }))
  );

/**
 * GET /api/v1/indicators/{id}
 * Detalle y trazabilidad de un indicador.
 */
export const getIndicatorDetail = (indicatorId) =>
  api.get(`/api/v1/indicators/${indicatorId}`).then((r) => r.data);

/**
 * GET /api/v1/metadata/weights
 * Pesos AHP actuales del modelo.
 */
export const getWeights = () =>
  api.get("/api/v1/metadata/weights").then((r) => r.data);

// ── Endpoint RAG ───────────────────────────────────────────

/**
 * POST /api/v1/rag/query
 * Consulta RAG en lenguaje natural.
 */
export const queryRAG = (question, country = null, dimension = null) =>
  api
    .post("/api/v1/rag/query", { question, country, dimension })
    .then((r) => r.data);

/**
 * GET /api/v1/rag/status
 * Estado del módulo RAG.
 */
export const getRAGStatus = () =>
  api.get("/api/v1/rag/status").then((r) => r.data);

export default api;
