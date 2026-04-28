/**
 * Vista por País — Perfil dimensional + drill-down.
 *
 * Muestra:
 *   - Selector de país.
 *   - Radar chart de 4 dimensiones.
 *   - Tabla de subdimensiones con scores.
 *   - Drill-down a indicadores individuales.
 *
 * Consume: /api/v1/scores/{pais}, /api/v1/radar/{pais},
 *          /api/v1/dimension/{dim}/{pais}
 */

import React, { useState, useCallback } from "react";
import useApi from "../hooks/useApi";
import { getScoresByCountry, getDimensionDetail } from "../services/api";
import RadarChart from "../components/RadarChart";
import {
  Loading,
  ErrorBanner,
  CountrySelector,
  MaturityBadge,
  ScoreDisplay,
  COUNTRIES,
  DIMENSIONS,
  scoreToColor,
  scoreToLevel,
} from "../components/StatusIndicators";

export default function CountryPage() {
  const [country, setCountry] = useState("BR");
  const [selectedDim, setSelectedDim] = useState(null);

  const scores = useApi(
    useCallback(() => getScoresByCountry(country), [country]),
    [country]
  );

  const dimDetail = useApi(
    useCallback(
      () => (selectedDim ? getDimensionDetail(selectedDim, country) : Promise.resolve(null)),
      [selectedDim, country]
    ),
    [selectedDim, country]
  );

  const countryMeta = COUNTRIES.find((c) => c.code === country) || {};

  /* ── Construir datos del radar ─────────────────────────── */
  const radarDatasets = [];
  if (scores.data) {
    const dims = scores.data.dimensiones || scores.data.dimensions || [];
    const dimScores = DIMENSIONS.map((d) => {
      const found = dims.find(
        (dd) => (dd.dimension_id || dd.dimension) === d.code
      );
      return found?.score ?? 0;
    });
    radarDatasets.push({
      country: countryMeta.name || country,
      code: country,
      scores: dimScores,
    });
  }

  return (
    <div>
      <div className="flex items-center justify-between mb-8">
        <div>
          <h2 className="text-2xl font-display text-brand-950 mb-1">
            Perfil por País
          </h2>
          <p className="text-sm text-gray-500">
            Análisis dimensional detallado
          </p>
        </div>
        <CountrySelector value={country} onChange={setCountry} />
      </div>

      {scores.loading ? (
        <Loading />
      ) : scores.error ? (
        <ErrorBanner message={scores.error} onRetry={scores.refetch} />
      ) : (
        <>
          {/* ── Score total + radar ──────────────────────────── */}
          <div className="grid grid-cols-1 lg:grid-cols-2 gap-6 mb-8">
            <div className="card text-center flex flex-col items-center justify-center">
              <p className="text-4xl mb-3">{countryMeta.flag}</p>
              <h3 className="font-display text-xl text-brand-900 mb-4">
                {countryMeta.name}
              </h3>
              <ScoreDisplay
                score={scores.data?.score ?? scores.data?.score_total}
                lower={scores.data?.score_lower ?? scores.data?.ic_lower}
                upper={scores.data?.score_upper ?? scores.data?.ic_upper}
                size="lg"
              />
              <div className="mt-3">
                <MaturityBadge
                  level={
                    scores.data?.nivel_madurez ??
                    scores.data?.maturity_level ??
                    scoreToLevel(scores.data?.score ?? 0)
                  }
                />
              </div>
            </div>

            <div className="card">
              <h3 className="card-header text-center">Perfil Dimensional</h3>
              <RadarChart datasets={radarDatasets} showLegend={false} />
            </div>
          </div>

          {/* ── Dimensiones table ────────────────────────────── */}
          <div className="card">
            <h3 className="card-header">Scores por Dimensión</h3>
            <div className="overflow-x-auto">
              <table className="w-full text-sm">
                <thead>
                  <tr className="border-b border-gray-100">
                    <th className="text-left py-3 px-2 font-medium text-gray-500">Dimensión</th>
                    <th className="text-center py-3 px-2 font-medium text-gray-500">Score</th>
                    <th className="text-center py-3 px-2 font-medium text-gray-500">Nivel</th>
                    <th className="text-center py-3 px-2 font-medium text-gray-500">Peso AHP</th>
                    <th className="text-right py-3 px-2 font-medium text-gray-500">Detalle</th>
                  </tr>
                </thead>
                <tbody>
                  {DIMENSIONS.map((dim) => {
                    const dims = scores.data?.dimensiones || scores.data?.dimensions || [];
                    const found = dims.find(
                      (d) => (d.dimension_id || d.dimension) === dim.code
                    );
                    const s = found?.score ?? 0;
                    const weights = { IT: 0.25, TC: 0.30, GR: 0.20, IA: 0.25 };

                    return (
                      <tr key={dim.code} className="border-b border-gray-50 hover:bg-gray-50">
                        <td className="py-3 px-2">
                          <span className="font-medium text-brand-900">{dim.code}</span>
                          <span className="text-gray-500 ml-2">{dim.name}</span>
                        </td>
                        <td className="text-center py-3 px-2">
                          <span
                            className="font-mono font-semibold"
                            style={{ color: scoreToColor(s) }}
                          >
                            {s.toFixed(1)}
                          </span>
                        </td>
                        <td className="text-center py-3 px-2">
                          <MaturityBadge level={scoreToLevel(s)} />
                        </td>
                        <td className="text-center py-3 px-2 font-mono text-gray-400">
                          {(weights[dim.code] * 100).toFixed(0)}%
                        </td>
                        <td className="text-right py-3 px-2">
                          <button
                            onClick={() =>
                              setSelectedDim(selectedDim === dim.code ? null : dim.code)
                            }
                            className="text-brand-600 hover:text-brand-800 text-xs font-medium"
                          >
                            {selectedDim === dim.code ? "Cerrar" : "Ver subdimensiones →"}
                          </button>
                        </td>
                      </tr>
                    );
                  })}
                </tbody>
              </table>
            </div>
          </div>

          {/* ── Drill-down subdimensiones ────────────────────── */}
          {selectedDim && (
            <div className="card mt-6">
              <h3 className="card-header">
                Subdimensiones de{" "}
                {DIMENSIONS.find((d) => d.code === selectedDim)?.name || selectedDim}
              </h3>
              {dimDetail.loading ? (
                <Loading message="Cargando subdimensiones..." />
              ) : dimDetail.error ? (
                <ErrorBanner message={dimDetail.error} />
              ) : dimDetail.data ? (
                <div className="space-y-3">
                  {(dimDetail.data.subdimensiones || dimDetail.data.subdimensions || []).map(
                    (sub) => (
                      <div
                        key={sub.subdimension_id || sub.id}
                        className="flex items-center justify-between p-3 bg-gray-50 rounded-lg"
                      >
                        <div>
                          <span className="font-mono text-xs text-gray-400 mr-2">
                            {sub.subdimension_id || sub.id}
                          </span>
                          <span className="text-sm font-medium text-brand-900">
                            {sub.nombre || sub.name}
                          </span>
                        </div>
                        <div className="flex items-center gap-3">
                          <span
                            className="font-mono font-semibold text-sm"
                            style={{ color: scoreToColor(sub.score ?? 0) }}
                          >
                            {(sub.score ?? 0).toFixed(1)}
                          </span>
                          <MaturityBadge level={scoreToLevel(sub.score ?? 0)} />
                        </div>
                      </div>
                    )
                  )}
                </div>
              ) : (
                <p className="text-sm text-gray-400">Sin datos disponibles.</p>
              )}
            </div>
          )}
        </>
      )}
    </div>
  );
}
