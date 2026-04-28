/**
 * Widget de chat para consultas RAG.
 *
 * Permite al usuario hacer preguntas en lenguaje natural sobre
 * los datos y resultados del modelo de madurez IA.
 *
 * Consume POST /api/v1/rag/query.
 */

import React, { useState, useRef, useEffect } from "react";
import ReactMarkdown from "react-markdown";
import { queryRAG } from "../services/api";

const SUGGESTIONS = [
  "¿Cuál es el estado de la regulación de IA en Brasil?",
  "¿Cómo se compara la infraestructura tecnológica entre los tres países?",
  "¿Por qué Colombia tiene un score más bajo en Innovación y Adopción?",
  "¿Qué fuentes respaldan el indicador GR.1.1 de México?",
];

export default function ChatWidget() {
  const [messages, setMessages] = useState([]);
  const [input, setInput] = useState("");
  const [loading, setLoading] = useState(false);
  const bottomRef = useRef(null);

  useEffect(() => {
    bottomRef.current?.scrollIntoView({ behavior: "smooth" });
  }, [messages]);

  const handleSubmit = async (question) => {
    const q = question || input.trim();
    if (!q || loading) return;

    const userMsg = { role: "user", content: q, timestamp: new Date() };
    setMessages((prev) => [...prev, userMsg]);
    setInput("");
    setLoading(true);

    try {
      const response = await queryRAG(q);
      const aiMsg = {
        role: "assistant",
        content: response.answer,
        sources: response.sources || [],
        confidence: response.confidence,
        timestamp: new Date(),
      };
      setMessages((prev) => [...prev, aiMsg]);
    } catch (err) {
      const errorMsg = {
        role: "assistant",
        content:
          err.response?.status === 503
            ? "El servidor LLM (Ollama) no está disponible. Ejecútelo con `ollama serve`."
            : `Error: ${err.response?.data?.detail || err.message}`,
        isError: true,
        timestamp: new Date(),
      };
      setMessages((prev) => [...prev, errorMsg]);
    } finally {
      setLoading(false);
    }
  };

  return (
    <div className="flex flex-col h-[calc(100vh-12rem)]">
      {/* ── Mensajes ─────────────────────────────────────── */}
      <div className="flex-1 overflow-y-auto scrollbar-thin space-y-4 pr-2">
        {messages.length === 0 && (
          <div className="text-center py-12">
            <p className="text-2xl mb-2">💬</p>
            <h3 className="text-lg font-display text-brand-900 mb-2">
              Asistente IA del Modelo de Madurez
            </h3>
            <p className="text-sm text-gray-500 mb-6 max-w-md mx-auto">
              Haz preguntas sobre los indicadores, scores y datos del modelo.
              Las respuestas se basan en las plantillas OE2 y los resultados
              calculados.
            </p>
            <div className="flex flex-wrap gap-2 justify-center max-w-xl mx-auto">
              {SUGGESTIONS.map((s, i) => (
                <button
                  key={i}
                  onClick={() => handleSubmit(s)}
                  className="text-xs bg-brand-50 text-brand-700 px-3 py-2 rounded-lg
                             hover:bg-brand-100 transition-colors text-left"
                >
                  {s}
                </button>
              ))}
            </div>
          </div>
        )}

        {messages.map((msg, i) => (
          <div
            key={i}
            className={`flex ${msg.role === "user" ? "justify-end" : "justify-start"}`}
          >
            <div
              className={
                msg.role === "user"
                  ? "chat-bubble-user"
                  : msg.isError
                  ? "bg-red-50 text-red-700 rounded-2xl rounded-bl-sm px-4 py-2 max-w-lg"
                  : "chat-bubble-ai"
              }
            >
              {msg.role === "assistant" ? (
                <div className="prose prose-sm max-w-none">
                  <ReactMarkdown>{msg.content}</ReactMarkdown>
                </div>
              ) : (
                <p className="text-sm">{msg.content}</p>
              )}

              {msg.confidence != null && msg.confidence > 0 && (
                <p className="text-xs text-gray-400 mt-2">
                  Confianza: {(msg.confidence * 100).toFixed(0)}%
                  {msg.sources?.length > 0 &&
                    ` · ${msg.sources.length} fuentes`}
                </p>
              )}
            </div>
          </div>
        ))}

        {loading && (
          <div className="flex justify-start">
            <div className="chat-bubble-ai flex items-center gap-2">
              <div className="flex gap-1">
                <span className="w-2 h-2 bg-gray-400 rounded-full animate-bounce" />
                <span
                  className="w-2 h-2 bg-gray-400 rounded-full animate-bounce"
                  style={{ animationDelay: "0.15s" }}
                />
                <span
                  className="w-2 h-2 bg-gray-400 rounded-full animate-bounce"
                  style={{ animationDelay: "0.3s" }}
                />
              </div>
              <span className="text-xs text-gray-400">Consultando...</span>
            </div>
          </div>
        )}
        <div ref={bottomRef} />
      </div>

      {/* ── Input ────────────────────────────────────────── */}
      <div className="mt-4 flex gap-2">
        <input
          value={input}
          onChange={(e) => setInput(e.target.value)}
          onKeyDown={(e) => e.key === "Enter" && handleSubmit()}
          placeholder="Escribe tu pregunta sobre el modelo de madurez..."
          className="input-field flex-1"
          disabled={loading}
        />
        <button
          onClick={() => handleSubmit()}
          disabled={loading || !input.trim()}
          className="btn-primary px-5 disabled:opacity-50"
        >
          Enviar
        </button>
      </div>
    </div>
  );
}
