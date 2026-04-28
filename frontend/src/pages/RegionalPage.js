/**
 * Vista Regional — Panorama general.
 *
 * Muestra:
 *   - Cards con score total y nivel de madurez por país.
 *   - Heatmap países × dimensiones (D3.js).
 *
 * Consume: /api/v1/heatmap, /api/v1/scores/compare
 */

import React from "react";
import useApi from "../hooks/useApi";
import { getHeatmapData, getScoresCompare } from "../services/api";
import HeatmapChart from "../components/HeatmapChart";
import {
  Loading,
  ErrorBanner,
  MaturityBadge,
  ScoreDisplay,
  COUNTRIES,
  scoreToLevel,
} from "../components/StatusIndicators";

export default function RegionalPage() {
  const heatmap = useApi(getHeatmapData);
  const compare = useApi(getScoresCompare);

  if (heatmap.loading || compare.loading) return <Loading />;
  if (heatmap.error) return <ErrorBanner message={heatmap.error} onRetry={heatmap.refetch} />;

  /* ── Construir cards por país a partir de compare data ────── */
  const countrySummaries = (compare.data || []).map((item) => {
    const meta = COUNTRIES.find((c) => c.code === (item.pais_id || item.country_code)) || {};
    return {
      code: item.pais_id || item.country_code || "",
      name: item.pais || item.country || meta.name || "—",
      flag: meta.flag || "🏳️",
      score: item.score ?? item.score_total ?? 0,
      lower: item.score_lower ?? item.ic_lower ?? null,
      upper: item.score_upper ?? item.ic_upper ?? null,
      level: item.nivel_madurez ?? item.maturity_level ?? scoreToLevel(item.score ?? 0),
    };
  });

  return (
    <div>
      <h2 className="text-2xl font-display text-brand-950 mb-1">
        Vista Regional
      </h2>
      <p className="text-sm text-gray-500 mb-8">
        Panorama comparativo de madurez IA en el sector financiero latinoamericano
      </p>

      {/* ── Country cards ──────────────────────────────────── */}
      <div className="grid grid-cols-1 sm:grid-cols-3 gap-4 mb-10">
        {countrySummaries.map((c) => (
          <div key={c.code} className="card text-center">
            <p className="text-3xl mb-2">{c.flag}</p>
            <h3 className="font-display text-brand-900 text-lg mb-3">
              {c.name}
            </h3>
            <ScoreDisplay
              score={c.score}
              lower={c.lower}
              upper={c.upper}
              size="lg"
            />
            <div className="mt-3">
              <MaturityBadge level={c.level} />
            </div>
          </div>
        ))}
      </div>

      {/* ── Heatmap ────────────────────────────────────────── */}
      <div className="card">
        <h3 className="card-header">Mapa de Calor — Países × Dimensiones</h3>
        <HeatmapChart data={heatmap.data || []} width={650} height={320} />
      </div>
    </div>
  );
}
