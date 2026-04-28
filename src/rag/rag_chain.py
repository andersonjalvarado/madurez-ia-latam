"""
Cadena RAG (Retrieval-Augmented Generation).

Orquesta el flujo completo de consulta:
    1. Recibe pregunta del usuario.
    2. Busca los top-K chunks más relevantes en ChromaDB.
    3. Construye un prompt con contexto para el LLM.
    4. Envía al LLM local vía Ollama.
    5. Retorna respuesta fundamentada con fuentes.

Utiliza LangChain como framework de orquestación y Ollama como
servidor LLM local (mistral:7b o llama3.1:8b).
"""

from __future__ import annotations

import logging
import os
from dataclasses import dataclass, field
from typing import Any

from langchain.chains import RetrievalQA
from langchain.prompts import PromptTemplate
from langchain_ollama import ChatOllama

from src.rag.vectorstore_manager import VectorStoreManager

logger = logging.getLogger(__name__)

# ── Prompt del sistema para el LLM ─────────────────────────────────
SYSTEM_PROMPT_TEMPLATE = """Eres un asistente experto en el Modelo de Evaluación \
de Madurez en Adopción de IA para el Sector Financiero Latinoamericano.

Tu rol es responder preguntas sobre:
- Los datos recolectados de Brasil, México y Colombia.
- Los scores de madurez calculados por el modelo (dimensiones, subdimensiones, total).
- Los indicadores específicos y sus fuentes.
- La metodología del modelo (pesos AHP, normalización, niveles de madurez).

INSTRUCCIONES:
1. Responde SOLO con base en el contexto proporcionado.
2. Si la información no está en el contexto, indica que no tienes datos suficientes.
3. Cita las fuentes cuando sea relevante (indicador, país, fuente primaria).
4. Responde en español.
5. Sé conciso y preciso.

CONTEXTO:
{context}

PREGUNTA:
{question}

RESPUESTA FUNDAMENTADA:"""


@dataclass
class RAGResponse:
    """Respuesta del módulo RAG.

    Attributes:
        answer: Respuesta generada por el LLM.
        sources: Lista de fuentes/chunks utilizados para la respuesta.
        confidence: Score de confianza promedio de los chunks recuperados.
        query: Pregunta original del usuario.
    """

    answer: str
    sources: list[dict[str, Any]] = field(default_factory=list)
    confidence: float = 0.0
    query: str = ""


class RAGChain:
    """Cadena RAG que conecta ChromaDB → Prompt → Ollama.

    Implementa el patrón Strategy para el componente de retrieval,
    permitiendo intercambiar estrategias de búsqueda (similarity,
    MMR, filtered) sin modificar el resto del pipeline.

    Args:
        vectorstore_manager: Instancia del gestor de ChromaDB.
        ollama_base_url: URL base del servidor Ollama.
        ollama_model: Nombre del modelo LLM a usar.
        retrieval_k: Número de chunks a recuperar por consulta.
        temperature: Temperatura de generación del LLM (0.0 = determinista).
    """

    def __init__(
        self,
        vectorstore_manager: VectorStoreManager,
        ollama_base_url: str | None = None,
        ollama_model: str | None = None,
        retrieval_k: int = 5,
        temperature: float = 0.1,
    ) -> None:
        self._vs_manager = vectorstore_manager
        self._ollama_base_url = (
            ollama_base_url
            or os.getenv("OLLAMA_BASE_URL", "http://localhost:11434")
        )
        self._ollama_model = (
            ollama_model or os.getenv("OLLAMA_MODEL", "mistral:7b")
        )
        self._retrieval_k = retrieval_k
        self._temperature = temperature

        # Inicialización lazy del LLM y la cadena
        self._llm: ChatOllama | None = None
        self._qa_chain: RetrievalQA | None = None

    # ── Propiedades con inicialización lazy ─────────────────────────

    @property
    def llm(self) -> ChatOllama:
        """LLM Ollama inicializado de forma lazy.

        Returns:
            Instancia de ChatOllama configurada.
        """
        if self._llm is None:
            logger.info(
                "Inicializando LLM Ollama: model=%s, base_url=%s",
                self._ollama_model,
                self._ollama_base_url,
            )
            self._llm = ChatOllama(
                model=self._ollama_model,
                base_url=self._ollama_base_url,
                temperature=self._temperature,
            )
        return self._llm

    @property
    def qa_chain(self) -> RetrievalQA:
        """Cadena RetrievalQA inicializada de forma lazy.

        Returns:
            Cadena LangChain que conecta retriever → prompt → LLM.
        """
        if self._qa_chain is None:
            prompt = PromptTemplate(
                template=SYSTEM_PROMPT_TEMPLATE,
                input_variables=["context", "question"],
            )

            retriever = self._vs_manager.as_retriever(k=self._retrieval_k)

            self._qa_chain = RetrievalQA.from_chain_type(
                llm=self.llm,
                chain_type="stuff",
                retriever=retriever,
                return_source_documents=True,
                chain_type_kwargs={"prompt": prompt},
            )
            logger.info("Cadena RAG inicializada correctamente.")
        return self._qa_chain

    # ── API pública ─────────────────────────────────────────────────

    def query(self, question: str) -> RAGResponse:
        """Ejecuta una consulta RAG completa.

        Flujo:
            1. Vectoriza la pregunta con sentence-transformers.
            2. Busca los top-K chunks más relevantes en ChromaDB.
            3. Inyecta el contexto en el prompt del LLM.
            4. Genera la respuesta con Ollama.
            5. Formatea y retorna la respuesta con fuentes.

        Args:
            question: Pregunta en lenguaje natural del usuario.

        Returns:
            RAGResponse con respuesta, fuentes y confianza.

        Raises:
            ConnectionError: Si Ollama no está disponible.
            ValueError: Si la pregunta está vacía.
        """
        if not question or not question.strip():
            raise ValueError("La pregunta no puede estar vacía.")

        question = question.strip()
        logger.info("Procesando consulta RAG: '%s'", question[:80])

        try:
            result = self.qa_chain.invoke({"query": question})
        except Exception as exc:
            error_msg = str(exc)
            if "connection" in error_msg.lower() or "refused" in error_msg.lower():
                logger.error(
                    "Ollama no disponible en %s: %s",
                    self._ollama_base_url,
                    exc,
                )
                raise ConnectionError(
                    f"No se pudo conectar al servidor Ollama en "
                    f"{self._ollama_base_url}. Verifique que Ollama "
                    f"está ejecutándose con 'ollama serve'."
                ) from exc
            logger.error("Error en cadena RAG: %s", exc)
            raise

        # Extraer respuesta
        answer = result.get("result", "No se pudo generar una respuesta.")

        # Extraer y formatear fuentes
        source_docs = result.get("source_documents", [])
        sources: list[dict[str, Any]] = []
        confidence_scores: list[float] = []

        for doc in source_docs:
            source_info: dict[str, Any] = {
                "content": doc.page_content[:200],
                "metadata": doc.metadata,
            }
            sources.append(source_info)

        # Calcular confianza basada en búsqueda directa
        search_results = self._vs_manager.similarity_search(
            question, k=self._retrieval_k
        )
        for sr in search_results:
            confidence_scores.append(sr.get("score", 0.0))

        avg_confidence = (
            sum(confidence_scores) / len(confidence_scores)
            if confidence_scores
            else 0.0
        )

        response = RAGResponse(
            answer=answer,
            sources=sources,
            confidence=round(avg_confidence, 4),
            query=question,
        )

        logger.info(
            "Respuesta RAG generada: confianza=%.4f, fuentes=%d",
            response.confidence,
            len(response.sources),
        )
        return response

    def query_with_filter(
        self,
        question: str,
        country: str | None = None,
        dimension: str | None = None,
    ) -> RAGResponse:
        """Ejecuta una consulta RAG con filtrado por metadatos.

        Busca primero los chunks filtrados, luego genera con el LLM.

        Args:
            question: Pregunta del usuario.
            country: Código de país para filtrar (BR, MX, CO).
            dimension: Código de dimensión para filtrar (IT, TC, GR, IA).

        Returns:
            RAGResponse con respuesta filtrada.
        """
        filter_meta: dict[str, str] = {}
        if country:
            filter_meta["country_code"] = country.upper()
        if dimension:
            filter_meta["dimension"] = dimension.upper()

        # Búsqueda con filtro
        results = self._vs_manager.similarity_search(
            question, k=self._retrieval_k, filter_metadata=filter_meta or None
        )

        if not results:
            return RAGResponse(
                answer="No se encontraron datos relevantes con los filtros aplicados.",
                sources=[],
                confidence=0.0,
                query=question,
            )

        # Construir contexto manualmente
        context = "\n\n---\n\n".join(r["content"] for r in results)
        prompt_text = SYSTEM_PROMPT_TEMPLATE.format(
            context=context, question=question
        )

        try:
            llm_response = self.llm.invoke(prompt_text)
            answer = (
                llm_response.content
                if hasattr(llm_response, "content")
                else str(llm_response)
            )
        except Exception as exc:
            logger.error("Error generando respuesta filtrada: %s", exc)
            raise

        confidence_scores = [r["score"] for r in results if "score" in r]
        avg_confidence = (
            sum(confidence_scores) / len(confidence_scores)
            if confidence_scores
            else 0.0
        )

        return RAGResponse(
            answer=answer,
            sources=[{"content": r["content"][:200], "metadata": r["metadata"]} for r in results],
            confidence=round(avg_confidence, 4),
            query=question,
        )

    # ── Verificación de salud ───────────────────────────────────────

    def health_check(self) -> dict[str, Any]:
        """Verifica el estado de los componentes RAG.

        Returns:
            Diccionario con el estado de Ollama, ChromaDB y embeddings.
        """
        status: dict[str, Any] = {
            "ollama_url": self._ollama_base_url,
            "ollama_model": self._ollama_model,
            "ollama_available": False,
            "vectorstore_stats": {},
            "embeddings_loaded": self._vs_manager._embeddings is not None,
        }

        # Verificar Ollama
        try:
            test_response = self.llm.invoke("Responde solo 'ok'.")
            status["ollama_available"] = True
        except Exception as exc:
            status["ollama_error"] = str(exc)

        # Estadísticas del vectorstore
        status["vectorstore_stats"] = self._vs_manager.get_collection_stats()

        return status
