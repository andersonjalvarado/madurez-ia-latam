"""
Algoritmo 1: Codificación de indicadores cualitativos (OE3 §4.1).

Transforma estados textuales ("Vigente", "En progreso", "NO existe")
en valores numéricos ordinales [0-100] usando un diccionario de mapeo
configurable. Implementa ``INormalizationStrategy`` (Strategy Pattern).

Cuando el texto no coincide exactamente, aplica distancia de
Levenshtein normalizada para encontrar la categoría más cercana
y penaliza el factor de calidad a 0.8.
"""

from __future__ import annotations

from typing import Any

from src.shared.config import ConfigManager
from src.shared.constants import QUALITY_FACTOR_IMPUTED, QUALITY_FACTOR_PRIMARY
from src.shared.interfaces import INormalizationStrategy
from src.utils.helpers import normalize_text


class QualitativeEncoder(INormalizationStrategy):
    """Codifica valores cualitativos en escala numérica 0-100.

    Args:
        config: Gestor de configuración con el mapeo cualitativo.
    """

    def __init__(self, config: ConfigManager) -> None:
        self._mapping = config.get_qualitative_mapping()
        # Pre-normalizar las claves del mapeo
        self._normalized_mapping: dict[str, int] = {
            normalize_text(k): v for k, v in self._mapping.items()
        }

    def can_handle(self, tipo_dato: str) -> bool:
        """Indica si esta estrategia maneja datos cualitativos.

        Args:
            tipo_dato: Tipo de dato del indicador.

        Returns:
            True si es cualitativo.
        """
        return tipo_dato.lower() == "cualitativo"

    def normalize(
        self,
        value: Any,
        indicator_id: str,
        **kwargs: Any,
    ) -> tuple[float, float]:
        """Codifica un valor cualitativo a escala 0-100.

        Args:
            value: Texto cualitativo (ej: "Vigente", "En progreso").
            indicator_id: Código del indicador.
            **kwargs: Ignorados.

        Returns:
            Tupla (valor_normalizado, factor_calidad).
            factor_calidad = 1.0 si coincidencia exacta, 0.8 si inferida.
        """
        if value is None or str(value).strip() == "":
            return 0.0, QUALITY_FACTOR_IMPUTED

        text = normalize_text(str(value))

        # 1. Coincidencia exacta
        if text in self._normalized_mapping:
            return float(self._normalized_mapping[text]), QUALITY_FACTOR_PRIMARY

        # 2. Coincidencia por similitud semántica (Levenshtein)
        best_match, best_score = self._find_closest(text)
        if best_score >= 0.6:  # Umbral de similitud mínimo
            return float(self._normalized_mapping[best_match]), QUALITY_FACTOR_IMPUTED

        # 3. Intentar extraer número directamente (para valores mixtos)
        numeric = self._try_extract_numeric(text)
        if numeric is not None:
            clamped = max(0.0, min(100.0, numeric))
            return clamped, QUALITY_FACTOR_IMPUTED

        # 4. Valor no reconocido: asignar 0 con penalización
        return 0.0, QUALITY_FACTOR_IMPUTED

    def _find_closest(self, text: str) -> tuple[str, float]:
        """Encuentra la categoría más cercana por Levenshtein.

        Args:
            text: Texto normalizado a buscar.

        Returns:
            Tupla (mejor_coincidencia, score_similitud).
        """
        best_match = ""
        best_score = 0.0

        for key in self._normalized_mapping:
            score = self._levenshtein_similarity(text, key)
            if score > best_score:
                best_score = score
                best_match = key

        return best_match, best_score

    @staticmethod
    def _levenshtein_similarity(s1: str, s2: str) -> float:
        """Calcula la similitud de Levenshtein normalizada.

        Args:
            s1: Primera cadena.
            s2: Segunda cadena.

        Returns:
            Similitud en [0, 1] donde 1 = idénticos.
        """
        if s1 == s2:
            return 1.0
        len1, len2 = len(s1), len(s2)
        if len1 == 0 or len2 == 0:
            return 0.0

        # Matriz de distancia
        matrix: list[list[int]] = [[0] * (len2 + 1) for _ in range(len1 + 1)]
        for i in range(len1 + 1):
            matrix[i][0] = i
        for j in range(len2 + 1):
            matrix[0][j] = j

        for i in range(1, len1 + 1):
            for j in range(1, len2 + 1):
                cost = 0 if s1[i - 1] == s2[j - 1] else 1
                matrix[i][j] = min(
                    matrix[i - 1][j] + 1,
                    matrix[i][j - 1] + 1,
                    matrix[i - 1][j - 1] + cost,
                )

        distance = matrix[len1][len2]
        max_len = max(len1, len2)
        return 1.0 - (distance / max_len)

    @staticmethod
    def _try_extract_numeric(text: str) -> float | None:
        """Intenta extraer un valor numérico de un texto.

        Args:
            text: Texto a analizar.

        Returns:
            Valor numérico o None.
        """
        cleaned = text.replace(",", ".").replace("%", "").strip()
        try:
            return float(cleaned)
        except (ValueError, TypeError):
            return None

    @property
    def mapping(self) -> dict[str, int]:
        """Acceso al mapeo normalizado (para testing/debug)."""
        return dict(self._normalized_mapping)
