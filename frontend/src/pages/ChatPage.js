/**
 * Vista de Asistente IA — Chat RAG.
 *
 * Permite hacer preguntas en lenguaje natural sobre los datos
 * y resultados del modelo de madurez IA.
 *
 * Consume: POST /api/v1/rag/query
 */

import React from "react";
import ChatWidget from "../components/ChatWidget";

export default function ChatPage() {
  return (
    <div>
      <h2 className="text-2xl font-display text-brand-950 mb-1">
        Asistente IA
      </h2>
      <p className="text-sm text-gray-500 mb-6">
        Consulta los datos del modelo en lenguaje natural. Las respuestas se
        fundamentan en las plantillas OE2 y los resultados calculados.
      </p>

      <div className="card">
        <ChatWidget />
      </div>
    </div>
  );
}
