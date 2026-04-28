/**
 * Layout principal del dashboard.
 *
 * Sidebar de navegación + área de contenido.
 * Implementa las 5 vistas definidas en OE3 §6.
 */

import React from "react";
import { NavLink } from "react-router-dom";

const NAV_ITEMS = [
  { to: "/",           label: "Regional",     icon: "🌎" },
  { to: "/country",    label: "Por País",     icon: "📊" },
  { to: "/compare",    label: "Comparativa",  icon: "⚖️" },
  { to: "/indicators", label: "Indicadores",  icon: "🔍" },
  { to: "/chat",       label: "Asistente IA", icon: "💬" },
];

export default function Layout({ children }) {
  return (
    <div className="min-h-screen flex flex-col">
      {/* ── Header ─────────────────────────────────────────── */}
      <header className="bg-brand-950 text-white shadow-lg">
        <div className="max-w-7xl mx-auto px-4 sm:px-6 lg:px-8 py-4 flex items-center justify-between">
          <div>
            <h1 className="text-xl font-display text-gold-300 tracking-wide">
              Madurez IA LATAM
            </h1>
            <p className="text-xs text-brand-300 mt-0.5">
              Evaluación de Madurez en Adopción de IA — Sector Financiero
            </p>
          </div>
          <div className="text-xs text-brand-400">
            Pontificia Universidad Javeriana · 2026
          </div>
        </div>
      </header>

      <div className="flex flex-1">
        {/* ── Sidebar ────────────────────────────────────────── */}
        <nav className="w-56 bg-white border-r border-gray-100 py-6 px-3 hidden md:block">
          <ul className="space-y-1">
            {NAV_ITEMS.map(({ to, label, icon }) => (
              <li key={to}>
                <NavLink
                  to={to}
                  end={to === "/"}
                  className={({ isActive }) =>
                    `nav-link flex items-center gap-3 ${
                      isActive ? "nav-link-active" : "nav-link-inactive"
                    }`
                  }
                >
                  <span className="text-base">{icon}</span>
                  <span>{label}</span>
                </NavLink>
              </li>
            ))}
          </ul>

          <div className="mt-10 px-3 pt-6 border-t border-gray-100">
            <p className="text-xs text-gray-400 leading-relaxed">
              Modelo de 4 dimensiones, 20 subdimensiones y 60 indicadores
              evaluados para Brasil, México y Colombia.
            </p>
          </div>
        </nav>

        {/* ── Mobile nav ─────────────────────────────────────── */}
        <nav className="md:hidden fixed bottom-0 left-0 right-0 bg-white border-t border-gray-200 z-50">
          <ul className="flex justify-around py-2">
            {NAV_ITEMS.map(({ to, label, icon }) => (
              <li key={to}>
                <NavLink
                  to={to}
                  end={to === "/"}
                  className={({ isActive }) =>
                    `flex flex-col items-center text-xs ${
                      isActive ? "text-brand-600" : "text-gray-500"
                    }`
                  }
                >
                  <span className="text-lg">{icon}</span>
                  <span className="mt-0.5">{label}</span>
                </NavLink>
              </li>
            ))}
          </ul>
        </nav>

        {/* ── Content ────────────────────────────────────────── */}
        <main className="flex-1 p-6 lg:p-8 pb-20 md:pb-8 overflow-y-auto bg-gray-50">
          <div className="max-w-6xl mx-auto">{children}</div>
        </main>
      </div>
    </div>
  );
}
