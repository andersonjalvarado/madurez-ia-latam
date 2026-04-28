"""
Clasificador de niveles de madurez (OE1 §4, OE3 §3.3).

Asigna uno de los 5 niveles de madurez a un score dado:
1: Exploratorio   (0-20)
2: Emergente      (21-40)
3: Definido       (41-60)
4: Gestionado     (61-80)
5: Optimizado     (81-100)
"""

from __future__ import annotations

from src.shared.config import ConfigManager


class MaturityClassifier:
    """Clasifica scores en niveles de madurez.

    Args:
        config: Gestor de configuración con definición de niveles.
    """

    def __init__(self, config: ConfigManager) -> None:
        self._levels = config.get_maturity_levels()

    def classify(self, score: float) -> tuple[int, str, str]:
        """Asigna un nivel de madurez a un score.

        Args:
            score: Score en escala 0-100.

        Returns:
            Tupla (nivel, nombre, descripcion).
        """
        clamped = max(0.0, min(100.0, score))

        for level_num in sorted(self._levels.keys()):
            level_info = self._levels[level_num]
            range_min = level_info["range_min"]
            range_max = level_info["range_max"]

            if range_min <= clamped <= range_max:
                return level_num, level_info["name"], level_info["description"]

        # Fallback para score = 100 exacto
        max_level = max(self._levels.keys())
        info = self._levels[max_level]
        return max_level, info["name"], info["description"]

    def get_level_name(self, level: int) -> str:
        """Retorna el nombre de un nivel.

        Args:
            level: Número de nivel (1-5).

        Returns:
            Nombre del nivel.
        """
        return self._levels.get(level, {}).get("name", "Desconocido")

    def get_all_levels(self) -> list[dict[str, any]]:
        """Retorna todos los niveles con sus rangos.

        Returns:
            Lista de dicts con level, name, range_min, range_max, description.
        """
        return [
            {
                "level": k,
                "name": v["name"],
                "range_min": v["range_min"],
                "range_max": v["range_max"],
                "description": v["description"],
            }
            for k, v in sorted(self._levels.items())
        ]
