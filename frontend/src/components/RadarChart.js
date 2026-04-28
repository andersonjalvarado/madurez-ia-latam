/**
 * Gráfico Radar de dimensiones.
 *
 * Muestra el perfil dimensional de un país (4 ejes: IT, TC, GR, IA)
 * o superpone múltiples países para comparación.
 *
 * Consume datos del endpoint /api/v1/radar/{pais}.
 */

import React from "react";
import {
  Chart as ChartJS,
  RadialLinearScale,
  PointElement,
  LineElement,
  Filler,
  Tooltip,
  Legend,
} from "chart.js";
import { Radar } from "react-chartjs-2";

ChartJS.register(RadialLinearScale, PointElement, LineElement, Filler, Tooltip, Legend);

const COUNTRY_COLORS = {
  BR: { bg: "rgba(59, 130, 246, 0.15)", border: "#3b82f6" },
  MX: { bg: "rgba(34, 197, 94, 0.15)", border: "#22c55e" },
  CO: { bg: "rgba(249, 115, 22, 0.15)", border: "#f97316" },
};

const DIMENSION_LABELS = [
  "Infraestructura Tecnológica",
  "Talento y Capacidades",
  "Gobernanza y Regulación",
  "Innovación y Adopción",
];

/**
 * @param {Object} props
 * @param {Array} props.datasets - Array de { country, code, scores: [IT, TC, GR, IA] }
 * @param {boolean} props.showLegend - Mostrar leyenda (default: true)
 */
export default function RadarChart({ datasets = [], showLegend = true }) {
  if (!datasets.length) return null;

  const chartData = {
    labels: DIMENSION_LABELS,
    datasets: datasets.map(({ country, code, scores }) => {
      const colors = COUNTRY_COLORS[code] || COUNTRY_COLORS.BR;
      return {
        label: country,
        data: scores,
        backgroundColor: colors.bg,
        borderColor: colors.border,
        borderWidth: 2,
        pointBackgroundColor: colors.border,
        pointBorderColor: "#fff",
        pointBorderWidth: 2,
        pointRadius: 5,
        pointHoverRadius: 7,
      };
    }),
  };

  const options = {
    responsive: true,
    maintainAspectRatio: true,
    plugins: {
      legend: {
        display: showLegend,
        position: "bottom",
        labels: {
          font: { family: "DM Sans", size: 12 },
          padding: 20,
          usePointStyle: true,
          pointStyle: "circle",
        },
      },
      tooltip: {
        backgroundColor: "#1a1e4f",
        titleFont: { family: "DM Sans", size: 13 },
        bodyFont: { family: "DM Sans", size: 12 },
        padding: 12,
        cornerRadius: 8,
        callbacks: {
          label: (ctx) => `${ctx.dataset.label}: ${ctx.parsed.r.toFixed(1)}`,
        },
      },
    },
    scales: {
      r: {
        min: 0,
        max: 100,
        ticks: {
          stepSize: 20,
          font: { family: "JetBrains Mono", size: 10 },
          color: "#9ca3af",
          backdropColor: "transparent",
        },
        pointLabels: {
          font: { family: "DM Sans", size: 12, weight: "500" },
          color: "#374151",
        },
        grid: {
          color: "rgba(156, 163, 175, 0.2)",
        },
        angleLines: {
          color: "rgba(156, 163, 175, 0.2)",
        },
      },
    },
  };

  return (
    <div className="w-full max-w-lg mx-auto">
      <Radar data={chartData} options={options} />
    </div>
  );
}
