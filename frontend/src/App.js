/**
 * Componente raíz del Dashboard de Madurez IA LATAM.
 *
 * Define las rutas para las 5 vistas del dashboard (OE3 §6):
 *   /           → Vista Regional (heatmap)
 *   /country    → Vista por País (radar + drill-down)
 *   /compare    → Vista Comparativa (radar superpuesto + barras)
 *   /indicators → Vista de Indicadores (tabla + trazabilidad)
 *   /chat       → Asistente IA (chat RAG)
 */

import React from "react";
import { Routes, Route } from "react-router-dom";
import Layout from "./components/Layout";
import RegionalPage from "./pages/RegionalPage";
import CountryPage from "./pages/CountryPage";
import ComparePage from "./pages/ComparePage";
import IndicatorsPage from "./pages/IndicatorsPage";
import ChatPage from "./pages/ChatPage";

export default function App() {
  return (
    <Layout>
      <Routes>
        <Route path="/" element={<RegionalPage />} />
        <Route path="/country" element={<CountryPage />} />
        <Route path="/compare" element={<ComparePage />} />
        <Route path="/indicators" element={<IndicatorsPage />} />
        <Route path="/chat" element={<ChatPage />} />
      </Routes>
    </Layout>
  );
}
