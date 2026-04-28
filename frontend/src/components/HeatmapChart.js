/**
 * Heatmap de países × dimensiones usando D3.js.
 *
 * Renderiza una matriz de calor donde el color de cada celda
 * codifica el score (0-100) del cruce país/dimensión.
 *
 * Consume datos del endpoint /api/v1/heatmap.
 */

import React, { useRef, useEffect } from "react";
import * as d3 from "d3";

const MARGIN = { top: 30, right: 30, bottom: 50, left: 140 };

/**
 * @param {Object} props
 * @param {Array} props.data - Array de { country, dimension, dimension_name, score }
 * @param {number} props.width - Ancho del SVG (default: 600)
 * @param {number} props.height - Alto del SVG (default: 300)
 */
export default function HeatmapChart({ data = [], width = 600, height = 300 }) {
  const svgRef = useRef(null);

  useEffect(() => {
    if (!data.length || !svgRef.current) return;

    const svg = d3.select(svgRef.current);
    svg.selectAll("*").remove();

    const innerW = width - MARGIN.left - MARGIN.right;
    const innerH = height - MARGIN.top - MARGIN.bottom;

    const countries = [...new Set(data.map((d) => d.country))];
    const dimensions = [...new Set(data.map((d) => d.dimension_name || d.dimension))];

    const x = d3.scaleBand().domain(countries).range([0, innerW]).padding(0.08);
    const y = d3.scaleBand().domain(dimensions).range([0, innerH]).padding(0.08);

    const color = d3
      .scaleSequential()
      .domain([0, 100])
      .interpolator(d3.interpolateRgbBasis(["#fecaca", "#fde68a", "#bbf7d0", "#93c5fd"]));

    const g = svg
      .append("g")
      .attr("transform", `translate(${MARGIN.left},${MARGIN.top})`);

    // Celdas
    g.selectAll("rect")
      .data(data)
      .join("rect")
      .attr("x", (d) => x(d.country))
      .attr("y", (d) => y(d.dimension_name || d.dimension))
      .attr("width", x.bandwidth())
      .attr("height", y.bandwidth())
      .attr("rx", 6)
      .attr("fill", (d) => color(d.score))
      .attr("stroke", "#fff")
      .attr("stroke-width", 2)
      .style("cursor", "pointer")
      .on("mouseover", function () {
        d3.select(this).attr("stroke", "#1a1e4f").attr("stroke-width", 3);
      })
      .on("mouseout", function () {
        d3.select(this).attr("stroke", "#fff").attr("stroke-width", 2);
      });

    // Scores dentro de celdas
    g.selectAll("text.score")
      .data(data)
      .join("text")
      .attr("class", "score")
      .attr("x", (d) => x(d.country) + x.bandwidth() / 2)
      .attr("y", (d) => y(d.dimension_name || d.dimension) + y.bandwidth() / 2)
      .attr("text-anchor", "middle")
      .attr("dominant-baseline", "central")
      .attr("font-family", "JetBrains Mono")
      .attr("font-size", "13px")
      .attr("font-weight", "600")
      .attr("fill", (d) => (d.score > 60 ? "#1e3a5f" : "#78350f"))
      .text((d) => d.score?.toFixed(1));

    // Eje X (países)
    g.append("g")
      .attr("transform", `translate(0,${innerH})`)
      .call(d3.axisBottom(x).tickSize(0))
      .select(".domain")
      .remove();

    g.selectAll(".tick text")
      .attr("font-family", "DM Sans")
      .attr("font-size", "12px")
      .attr("fill", "#374151");

    // Eje Y (dimensiones)
    g.append("g")
      .call(d3.axisLeft(y).tickSize(0))
      .select(".domain")
      .remove();

    g.selectAll(".tick text")
      .attr("font-family", "DM Sans")
      .attr("font-size", "11px")
      .attr("fill", "#374151");
  }, [data, width, height]);

  return (
    <svg
      ref={svgRef}
      width={width}
      height={height}
      className="mx-auto"
      viewBox={`0 0 ${width} ${height}`}
    />
  );
}
