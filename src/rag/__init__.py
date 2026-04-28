"""
Módulo RAG (Retrieval-Augmented Generation).

Permite hacer preguntas en lenguaje natural sobre las plantillas
de datos del OE2 y los resultados calculados del modelo de madurez.

Componentes:
    - document_parser: Extrae texto estructurado de Excel y Gold JSON
    - vectorstore_manager: Gestiona ChromaDB (indexación y búsqueda)
    - rag_chain: Orquesta el pipeline RAG con LangChain + Ollama
    - indexer: Coordinador de indexación offline

Las importaciones son lazy para evitar cargar dependencias pesadas
(langchain, chromadb, sentence-transformers) cuando no se necesitan.
"""


def __getattr__(name: str):
    """Importación lazy de componentes del módulo RAG."""
    if name == "DocumentParser":
        from src.rag.document_parser import DocumentParser
        return DocumentParser
    if name == "VectorStoreManager":
        from src.rag.vectorstore_manager import VectorStoreManager
        return VectorStoreManager
    if name == "RAGChain":
        from src.rag.rag_chain import RAGChain
        return RAGChain
    if name == "RAGIndexer":
        from src.rag.indexer import RAGIndexer
        return RAGIndexer
    raise AttributeError(f"module 'src.rag' has no attribute {name!r}")


__all__ = [
    "DocumentParser",
    "VectorStoreManager",
    "RAGChain",
    "RAGIndexer",
]
