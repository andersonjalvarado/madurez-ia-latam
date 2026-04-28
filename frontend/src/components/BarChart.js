/**
 * Gráfico de barras agrupadas para comparación entre países.
 *
 * Muestra scores por dimensión lado a lado para 2-3 países.
 * Consume datos del endpoint /api/v1/scores/compare.
 */

import React from "react";
import {
  Chart as ChartJS,
  CategoryScale,
  LinearScale,
  BarElement,
  Tooltip,
  Legend,
} from "chart.js";
import { Bar } from "react-chartjs-2";

ChartJS.register(CategoryScale, LinearScale, BarElement, Tooltip, Legend);

const COUNTRY_COLORS = {
  BR: "#3b82f6",
  MX: "#22c55e",
  CO: "#f97316",
};

/**
 * @param {Object} props
 * @param {Array} props.labels - Etiquetas del eje X (ej: dimensiones).
 * @param {Array} props.datasets - Array de { label, code, data: number[] }.
 * @param {string} props.yLabel - Etiqueta del eje Y.
 */
export default function BarChart({ labels = [], datasets = [], yLabel = "Score" }) {
  if (!datasets.length) return null;

  const chartData = {
    labels,
    datasets: datasets.map(({ label, code, data }) => ({
      label,
      data,
      backgroundColor: COUNTRY_COLORS[code] || "#6b7280",
      borderRadius: 6,
      borderSkipped: false,
      maxBarThickness: 40,
    })),
  };

  const options = {
    responsive: true,
    maintainAspectRatio: true,
    plugins: {
      legend: {
        position: "bottom",
        labels: {
          font: { family: "DM Sans", size: 12 },
          padding: 20,
          usePointStyle: true,
          pointStyle: "rectRounded",
        },
      },
      tooltip: {
        backgroundColor: "#1a1e4f",
        titleFont: { family: "DM Sans", size: 13 },
        bodyFont: { family: "JetBrains Mono", size: 12 },
        padding: 12,
        cornerRadius: 8,
        callbacks: {
          label: (ctx) => `${ctx.dataset.label}: ${ctx.parsed.y.toFixed(1)}`,
        },
      },
    },
    scales: {
      y: {
        min: 0,
        max: 100,
        title: {
          display: true,
          text: yLabel,
          font: { family: "DM Sans", size: 12 },
          color: "#6b7280",
        },
        ticks: {
          font: { family: "JetBrains Mono", size: 10 },
          color: "#9ca3af",
        },
        grid: { color: "rgba(156, 163, 175, 0.15)" },
      },
      x: {
        ticks: {
          font: { family: "DM Sans", size: 11 },
          color: "#374151",
        },
        grid: { display: false },
      },
    },
  };

  return <Bar data={chartData} options={options} />;
}
