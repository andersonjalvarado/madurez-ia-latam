/**
 * Componentes UI compartidos para el dashboard.
 */

import React from "react";

/* ── Niveles de madurez ──────────────────────────────────── */

const LEVELS = {
  1: { name: "Exploratorio", color: "badge-level-1" },
  2: { name: "Emergente",    color: "badge-level-2" },
  3: { name: "Definido",     color: "badge-level-3" },
  4: { name: "Gestionado",   color: "badge-level-4" },
  5: { name: "Optimizado",   color: "badge-level-5" },
};

/* ── Países ───────────────────────────────────────────────── */

export const COUNTRIES = [
  { code: "BR", name: "Brasil",   flag: "🇧🇷" },
  { code: "MX", name: "México",   flag: "🇲🇽" },
  { code: "CO", name: "Colombia", flag: "🇨🇴" },
];

export const DIMENSIONS = [
  { code: "IT", name: "Infraestructura Tecnológica", short: "Infra. Tecnol." },
  { code: "TC", name: "Talento y Capacidades",       short: "Talento" },
  { code: "GR", name: "Gobernanza y Regulación",     short: "Gobernanza" },
  { code: "IA", name: "Innovación y Adopción",       short: "Innovación" },
];

/* ── Loading spinner ─────────────────────────────────────── */

export function Loading({ message = "Cargando datos..." }) {
  return (
    <div className="flex flex-col items-center justify-center py-20 text-gray-400">
      <div className="w-10 h-10 border-4 border-brand-200 border-t-brand-600 rounded-full animate-spin mb-4" />
      <p className="text-sm">{message}</p>
    </div>
  );
}

/* ── Error banner ────────────────────────────────────────── */

export function ErrorBanner({ message, onRetry }) {
  return (
    <div className="bg-red-50 border border-red-200 rounded-xl p-5 text-center">
      <p className="text-red-700 font-medium mb-2">Error al cargar datos</p>
      <p className="text-red-500 text-sm mb-3">{message}</p>
      {onRetry && (
        <button onClick={onRetry} className="btn-primary text-sm">
          Reintentar
        </button>
      )}
    </div>
  );
}

/* ── Maturity badge ──────────────────────────────────────── */

export function MaturityBadge({ level }) {
  const info = LEVELS[level] || LEVELS[1];
  return (
    <span className={`badge ${info.color}`}>
      Nivel {level}: {info.name}
    </span>
  );
}

/* ── Score display ───────────────────────────────────────── */

export function ScoreDisplay({ score, lower, upper, size = "lg" }) {
  const textSize = size === "lg" ? "text-4xl" : "text-2xl";
  const ciSize = size === "lg" ? "text-sm" : "text-xs";
  return (
    <div className="text-center">
      <span className={`${textSize} font-display text-brand-900 font-bold`}>
        {typeof score === "number" ? score.toFixed(1) : "—"}
      </span>
      {lower != null && upper != null && (
        <p className={`${ciSize} text-gray-400 mt-1`}>
          IC 95%: [{lower?.toFixed(1)}, {upper?.toFixed(1)}]
        </p>
      )}
    </div>
  );
}

/* ── Country selector ────────────────────────────────────── */

export function CountrySelector({ value, onChange, includeAll = false }) {
  return (
    <select
      value={value}
      onChange={(e) => onChange(e.target.value)}
      className="input-field max-w-xs"
    >
      {includeAll && <option value="">Todos los países</option>}
      {COUNTRIES.map(({ code, name, flag }) => (
        <option key={code} value={code}>
          {flag} {name}
        </option>
      ))}
    </select>
  );
}

/* ── Dimension selector ──────────────────────────────────── */

export function DimensionSelector({ value, onChange }) {
  return (
    <select
      value={value}
      onChange={(e) => onChange(e.target.value)}
      className="input-field max-w-xs"
    >
      {DIMENSIONS.map(({ code, name }) => (
        <option key={code} value={code}>
          {name}
        </option>
      ))}
    </select>
  );
}

/* ── Score color utility ─────────────────────────────────── */

export function scoreToLevel(score) {
  if (score <= 20) return 1;
  if (score <= 40) return 2;
  if (score <= 60) return 3;
  if (score <= 80) return 4;
  return 5;
}

export function scoreToColor(score) {
  const level = scoreToLevel(score);
  const colors = {
    1: "#ef4444",
    2: "#f97316",
    3: "#eab308",
    4: "#22c55e",
    5: "#3b82f6",
  };
  return colors[level];
}
