"""
Funciones auxiliares del proyecto.

Utilidades para manejo de archivos, fechas, hashing y I/O
de JSON Lines usadas por múltiples capas del pipeline.
"""

from __future__ import annotations

import json
from datetime import datetime
from pathlib import Path
from typing import Any


def write_jsonl(records: list[dict[str, Any]], filepath: str | Path) -> int:
    """Escribe una lista de registros en formato JSON Lines.

    Args:
        records: Lista de diccionarios a serializar.
        filepath: Ruta del archivo de salida.

    Returns:
        Número de registros escritos.
    """
    path = Path(filepath)
    path.parent.mkdir(parents=True, exist_ok=True)
    with open(path, "w", encoding="utf-8") as f:
        for record in records:
            f.write(json.dumps(record, ensure_ascii=False, default=str) + "\n")
    return len(records)


def read_jsonl(filepath: str | Path) -> list[dict[str, Any]]:
    """Lee un archivo JSON Lines y retorna lista de diccionarios.

    Args:
        filepath: Ruta del archivo a leer.

    Returns:
        Lista de diccionarios deserializados.
    """
    path = Path(filepath)
    if not path.exists():
        return []
    records: list[dict[str, Any]] = []
    with open(path, "r", encoding="utf-8") as f:
        for line in f:
            line = line.strip()
            if line:
                records.append(json.loads(line))
    return records


def write_json(data: Any, filepath: str | Path) -> None:
    """Escribe datos en formato JSON con indentación.

    Args:
        data: Datos a serializar.
        filepath: Ruta del archivo de salida.
    """
    path = Path(filepath)
    path.parent.mkdir(parents=True, exist_ok=True)
    with open(path, "w", encoding="utf-8") as f:
        json.dump(data, f, ensure_ascii=False, indent=2, default=str)


def read_json(filepath: str | Path) -> Any:
    """Lee un archivo JSON.

    Args:
        filepath: Ruta del archivo a leer.

    Returns:
        Datos deserializados.
    """
    with open(Path(filepath), "r", encoding="utf-8") as f:
        return json.load(f)


def parse_date(value: Any) -> str:
    """Convierte un valor a string de fecha ISO.

    Maneja objetos datetime, strings con varios formatos,
    y valores None.

    Args:
        value: Valor a convertir.

    Returns:
        String ISO de la fecha, o cadena vacía si no se puede parsear.
    """
    if value is None or value == "":
        return ""
    if isinstance(value, datetime):
        return value.date().isoformat()
    if hasattr(value, "isoformat"):
        return value.isoformat()
    s = str(value).strip()
    # Intentar parsear formatos comunes
    for fmt in ("%Y-%m-%d", "%Y-%m-%d %H:%M:%S", "%d/%m/%Y", "%Y"):
        try:
            return datetime.strptime(s.split(" ")[0] if " " in s else s, fmt).date().isoformat()
        except (ValueError, IndexError):
            continue
    return s


def try_parse_float(value: Any) -> float | None:
    """Intenta convertir un valor a float.

    Maneja cadenas con comas, porcentajes, y formatos numéricos
    usados en los datos del proyecto.

    Args:
        value: Valor a convertir.

    Returns:
        Float si la conversión fue exitosa, None en caso contrario.
    """
    if value is None or value == "":
        return None
    if isinstance(value, (int, float)):
        return float(value)
    s = str(value).strip()
    # Eliminar caracteres no numéricos comunes
    s = s.replace(",", ".").replace("%", "").replace("$", "").replace(" ", "")
    try:
        return float(s)
    except (ValueError, TypeError):
        return None


def normalize_text(text: str) -> str:
    """Normaliza texto para comparación: minúsculas, sin espacios extras.

    Args:
        text: Texto a normalizar.

    Returns:
        Texto normalizado.
    """
    return " ".join(str(text).lower().strip().split())


def now_iso() -> str:
    """Retorna la fecha/hora actual en formato ISO.

    Returns:
        String ISO de la fecha/hora actual.
    """
    return datetime.now().isoformat()
