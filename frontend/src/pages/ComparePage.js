/**
 * Vista Comparativa — Comparación entre países.
 *
 * Muestra:
 *   - Radar superpuesto de 2-3 países.
 *   - Barras agrupadas por dimensión.
 *   - Tabla comparativa de scores.
 *
 * Consume: /api/v1/scores/compare
 */

import React, { useState, useCallback } from "react";
import useApi from "../hooks/useApi";
import { getScoresCompare } from "../services/api";
import RadarChart from "../components/RadarChart";
import BarChart from "../components/BarChart";
import {
  Loading,
  ErrorBanner,
  COUNTRIES,
  DIMENSIONS,
  MaturityBadge,
  scoreToLevel,
  scoreToColor,
} from "../components/StatusIndicators";

export default function ComparePage() {
  const [selected, setSelected] = useState(["BR", "MX", "CO"]);

  const compare = useApi(
    useCallback(() => getScoresCompare(selected), [selected]),
    [selected]
  );

  const toggleCountry = (code) => {
    setSelected((prev) =>
      prev.includes(code)
        ? prev.filter((c) => c !== code)
        : [...prev, code]
    );
  };

  /* ── Preparar datos para los charts ───────────────────── */
  const radarDatasets = (compare.data || []).map((item) => {
    const code = item.pais_id || item.country_code || "";
    const meta = COUNTRIES.find((c) => c.code === code) || {};
    const dims = item.dimensiones || item.dimensions || [];
    const dimScores = DIMENSIONS.map((d) => {
      const found = dims.find((dd) => (dd.dimension_id || dd.dimension) === d.code);
      return found?.score ?? 0;
    });
    return {
      country: meta.name || item.pais || code,
      code,
      scores: dimScores,
    };
  });

  const barLabels = DIMENSIONS.map((d) => d.short);
  const barDatasets = radarDatasets.map((rd) => ({
    label: rd.country,
    code: rd.code,
    data: rd.scores,
  }));

  return (
    <div>
      <h2 className="text-2xl font-display text-brand-950 mb-1">
        Vista Comparativa
      </h2>
      <p className="text-sm text-gray-500 mb-6">
        Comparación dimensional entre países seleccionados
      </p>

      {/* ── Country toggles ────────────────────────────────── */}
      <div className="flex gap-3 mb-8">
        {COUNTRIES.map(({ code, name, flag }) => (
          <button
            key={code}
            onClick={() => toggleCountry(code)}
            className={`px-4 py-2 rounded-lg text-sm font-medium transition-all
              ${
                selected.includes(code)
                  ? "bg-brand-600 text-white shadow-sm"
                  : "bg-gray-100 text-gray-500 hover:bg-gray-200"
              }`}
          >
            {flag} {name}
          </button>
        ))}
      </div>

      {compare.loading ? (
        <Loading />
      ) : compare.error ? (
        <ErrorBanner message={compare.error} onRetry={compare.refetch} />
      ) : (
        <>
          {/* ── Charts ──────────────────────────────────────── */}
          <div className="grid grid-cols-1 lg:grid-cols-2 gap-6 mb-8">
            <div className="card">
              <h3 className="card-header text-center">Perfil Radar</h3>
              <RadarChart datasets={radarDatasets} />
            </div>
            <div className="card">
              <h3 className="card-header text-center">Comparación por Dimensión</h3>
              <BarChart labels={barLabels} datasets={barDatasets} yLabel="Score (0-100)" />
            </div>
          </div>

          {/* ── Comparison table ────────────────────────────── */}
          <div className="card">
            <h3 className="card-header">Tabla Comparativa</h3>
            <div className="overflow-x-auto">
              <table className="w-full text-sm">
                <thead>
                  <tr className="border-b border-gray-100">
                    <th className="text-left py-3 px-2 font-medium text-gray-500">Métrica</th>
                    {radarDatasets.map((rd) => (
                      <th key={rd.code} className="text-center py-3 px-2 font-medium text-gray-500">
                        {COUNTRIES.find((c) => c.code === rd.code)?.flag} {rd.country}
                      </th>
                    ))}
                  </tr>
                </thead>
                <tbody>
                  {/* Score total */}
                  <tr className="border-b border-gray-50 bg-brand-50">
                    <td className="py-3 px-2 font-semibold text-brand-900">Score Total</td>
                    {(compare.data || []).map((item) => (
                      <td
                        key={item.pais_id || item.country_code}
                        className="text-center py-3 px-2 font-mono font-bold text-lg"
                        style={{
                          color: scoreToColor(item.score ?? item.score_total ?? 0),
                        }}
                      >
                        {(item.score ?? item.score_total ?? 0).toFixed(1)}
                      </td>
                    ))}
                  </tr>

                  {/* Nivel de madurez */}
                  <tr className="border-b border-gray-50">
                    <td className="py-3 px-2 text-gray-600">Nivel de Madurez</td>
                    {(compare.data || []).map((item) => {
                      const lvl =
                        item.nivel_madurez ??
                        item.maturity_level ??
                        scoreToLevel(item.score ?? 0);
                      return (
                        <td
                          key={item.pais_id || item.country_code}
                          className="text-center py-3 px-2"
                        >
                          <MaturityBadge level={lvl} />
                        </td>
                      );
                    })}
                  </tr>

                  {/* Por dimensión */}
                  {DIMENSIONS.map((dim, di) => (
                    <tr key={dim.code} className="border-b border-gray-50 hover:bg-gray-50">
                      <td className="py-3 px-2">
                        <span className="font-mono text-xs text-gray-400 mr-1">{dim.code}</span>
                        <span className="text-gray-600">{dim.name}</span>
                      </td>
                      {radarDatasets.map((rd) => (
                        <td key={rd.code} className="text-center py-3 px-2">
                          <span
                            className="font-mono font-semibold"
                            style={{ color: scoreToColor(rd.scores[di]) }}
                          >
                            {rd.scores[di].toFixed(1)}
                          </span>
                        </td>
                      ))}
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          </div>
        </>
      )}
    </div>
  );
}
