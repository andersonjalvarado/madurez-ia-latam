/**
 * Vista de Indicadores — Explorador con trazabilidad.
 *
 * Muestra:
 *   - Selector de país y dimensión.
 *   - Tabla de indicadores con valor original, normalizado, fuente.
 *   - Panel de detalle con metadatos de trazabilidad.
 *
 * Consume: /api/v1/dimension/{dim}/{pais}, /api/v1/indicators/{id}
 */

import React, { useState, useCallback } from "react";
import useApi from "../hooks/useApi";
import { getDimensionDetail, getIndicatorDetail } from "../services/api";
import {
  Loading,
  ErrorBanner,
  CountrySelector,
  DimensionSelector,
  MaturityBadge,
  scoreToLevel,
  scoreToColor,
} from "../components/StatusIndicators";

export default function IndicatorsPage() {
  const [country, setCountry] = useState("BR");
  const [dimension, setDimension] = useState("GR");
  const [selectedIndicator, setSelectedIndicator] = useState(null);

  const dimData = useApi(
    useCallback(() => getDimensionDetail(dimension, country), [dimension, country]),
    [dimension, country]
  );

  const indicatorDetail = useApi(
    useCallback(
      () =>
        selectedIndicator
          ? getIndicatorDetail(selectedIndicator)
          : Promise.resolve(null),
      [selectedIndicator]
    ),
    [selectedIndicator]
  );

  /* ── Indicators come from the flat `indicadores` array ─── */
  const indicators = (dimData.data?.indicadores || []).map((ind) => ({
    ...ind,
    // Silver records use nombre_indicador; normalise to nombre for the table
    nombre: ind.nombre || ind.nombre_indicador,
  }));

  return (
    <div>
      <h2 className="text-2xl font-display text-brand-950 mb-1">
        Explorador de Indicadores
      </h2>
      <p className="text-sm text-gray-500 mb-6">
        Datos individuales con trazabilidad completa hasta la fuente
      </p>

      {/* ── Filters ────────────────────────────────────────── */}
      <div className="flex flex-wrap gap-4 mb-6">
        <div>
          <label className="block text-xs text-gray-500 mb-1">País</label>
          <CountrySelector value={country} onChange={setCountry} />
        </div>
        <div>
          <label className="block text-xs text-gray-500 mb-1">Dimensión</label>
          <DimensionSelector value={dimension} onChange={setDimension} />
        </div>
      </div>

      {dimData.loading ? (
        <Loading />
      ) : dimData.error ? (
        <ErrorBanner message={dimData.error} onRetry={dimData.refetch} />
      ) : (
        <div className="grid grid-cols-1 lg:grid-cols-3 gap-6">
          {/* ── Indicators table ──────────────────────────── */}
          <div className="lg:col-span-2 card">
            <h3 className="card-header">
              {indicators.length} indicadores encontrados
            </h3>
            <div className="overflow-x-auto">
              <table className="w-full text-sm">
                <thead>
                  <tr className="border-b border-gray-100">
                    <th className="text-left py-2 px-2 font-medium text-gray-500 text-xs">ID</th>
                    <th className="text-left py-2 px-2 font-medium text-gray-500 text-xs">
                      Indicador
                    </th>
                    <th className="text-center py-2 px-2 font-medium text-gray-500 text-xs">
                      Valor Original
                    </th>
                    <th className="text-center py-2 px-2 font-medium text-gray-500 text-xs">
                      Normalizado
                    </th>
                    <th className="text-center py-2 px-2 font-medium text-gray-500 text-xs">
                      Calidad
                    </th>
                  </tr>
                </thead>
                <tbody>
                  {indicators.map((ind) => {
                    const id = ind.indicador_id || ind.indicator_id || ind.id;
                    const isSelected = selectedIndicator === id;
                    return (
                      <tr
                        key={id}
                        onClick={() => setSelectedIndicator(isSelected ? null : id)}
                        className={`border-b border-gray-50 cursor-pointer transition-colors
                          ${isSelected ? "bg-brand-50" : "hover:bg-gray-50"}`}
                      >
                        <td className="py-2 px-2 font-mono text-xs text-brand-600">{id}</td>
                        <td className="py-2 px-2 text-gray-700">
                          {ind.nombre || ind.name || "—"}
                        </td>
                        <td className="text-center py-2 px-2 font-mono text-xs text-gray-600">
                          {ind.valor_crudo || ind.raw_value || "—"}
                        </td>
                        <td className="text-center py-2 px-2">
                          <span
                            className="font-mono font-semibold text-xs"
                            style={{
                              color: scoreToColor(
                                ind.valor_normalizado ?? ind.normalized_value ?? 0
                              ),
                            }}
                          >
                            {(ind.valor_normalizado ?? ind.normalized_value ?? 0).toFixed(1)}
                          </span>
                        </td>
                        <td className="text-center py-2 px-2 font-mono text-xs">
                          {ind.factor_calidad ?? ind.quality_factor ?? 1.0}
                        </td>
                      </tr>
                    );
                  })}
                </tbody>
              </table>
              {indicators.length === 0 && (
                <p className="text-center text-sm text-gray-400 py-8">
                  No se encontraron indicadores para esta selección.
                </p>
              )}
            </div>
          </div>

          {/* ── Detail panel ──────────────────────────────── */}
          <div className="card">
            <h3 className="card-header">Trazabilidad</h3>
            {!selectedIndicator ? (
              <p className="text-sm text-gray-400 text-center py-8">
                Seleccione un indicador para ver su trazabilidad completa.
              </p>
            ) : indicatorDetail.loading ? (
              <Loading message="Cargando detalle..." />
            ) : indicatorDetail.error ? (
              <ErrorBanner message={indicatorDetail.error} />
            ) : indicatorDetail.data ? (
              (() => {
                // API returns an array (one record per country); pick the current country
                const det = Array.isArray(indicatorDetail.data)
                  ? (indicatorDetail.data.find((r) => r.pais_id === country) ||
                      indicatorDetail.data[0])
                  : indicatorDetail.data;
                return det ? (
                  <div className="space-y-4 text-sm">
                    <Field label="Indicador" value={selectedIndicator} mono />
                    <Field label="Nombre" value={det.nombre || det.name} />
                    <Field label="Tipo" value={det.tipo_dato || det.data_type} />
                    <Field
                      label="Valor Original"
                      value={det.valor_crudo || det.raw_value}
                      mono
                    />
                    <Field
                      label="Normalizado"
                      value={`${(
                        det.valor_normalizado ?? det.normalized_value ?? 0
                      ).toFixed(1)} / 100`}
                      mono
                    />
                    <Field label="Fuente" value={det.fuente_primaria || det.source} />
                    <Field
                      label="URL"
                      value={det.url_fuente || det.url}
                      link
                    />
                    <Field label="Período" value={det.periodo || det.period} />
                    <Field
                      label="Observaciones"
                      value={det.observaciones || det.observations}
                    />
                  </div>
                ) : (
                  <p className="text-sm text-gray-400 text-center py-8">
                    Sin datos disponibles.
                  </p>
                );
              })()
            ) : (
              <p className="text-sm text-gray-400 text-center py-8">
                Sin datos disponibles.
              </p>
            )}
          </div>
        </div>
      )}
    </div>
  );
}

/* ── Helper: Field display ──────────────────────────────── */

function Field({ label, value, mono = false, link = false }) {
  if (!value) return null;
  return (
    <div>
      <dt className="text-xs text-gray-400 mb-0.5">{label}</dt>
      <dd className={mono ? "font-mono text-brand-900" : "text-gray-700"}>
        {link ? (
          <a
            href={value}
            target="_blank"
            rel="noopener noreferrer"
            className="text-brand-600 hover:underline break-all"
          >
            {value}
          </a>
        ) : (
          value
        )}
      </dd>
    </div>
  );
}
