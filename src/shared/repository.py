"""
Repositorio de datos Excel (Repository Pattern).

Abstrae el acceso a los archivos Excel organizados por país
y dimensión, siguiendo el formato de plantillas del OE2.
Cada archivo sigue el patrón ``{DIM}_{País}.xlsx`` con 15 hojas
(una por indicador), cada una con 2 columnas (Campo/Valor)
y 15 filas de campos de metadatos.
"""

from __future__ import annotations

import hashlib
import re
from pathlib import Path
from typing import Any

import openpyxl

from src.shared.constants import CountryID, DimensionID, INDICATOR_CODE_PATTERN
from src.shared.exceptions import (
    ExcelFileNotFoundError,
    ExcelStructureError,
    InvalidIndicatorCodeError,
)
from src.shared.interfaces import IRepository


# Mapeo de nombres de país en español a códigos
_COUNTRY_NAME_MAP: dict[str, str] = {
    "brasil": "BR",
    "méxico": "MX",
    "mexico": "MX",
    "colombia": "CO",
}


class ExcelRepository(IRepository):
    """Repositorio para lectura de archivos Excel del OE2.

    Lee archivos con el patrón ``{DIM}_{País}.xlsx`` desde
    el directorio ``data/raw/excel/``.  Cada archivo contiene
    15 hojas (una por indicador de la dimensión), con el formato
    de 2 columnas (Campo, Valor) y 15 filas de metadatos.

    Args:
        base_path: Ruta al directorio ``data/raw/excel/``.
    """

    def __init__(self, base_path: str | Path) -> None:
        self._base_path = Path(base_path)
        if not self._base_path.exists():
            self._base_path.mkdir(parents=True, exist_ok=True)

    def list_available_files(self) -> list[dict[str, str]]:
        """Lista los archivos Excel disponibles.

        Returns:
            Lista de dicts con 'dimension', 'country', 'filepath'.
        """
        result: list[dict[str, str]] = []
        pattern = re.compile(r"^([A-Z]{2})_(\w+)\.xlsx$")
        for filepath in sorted(self._base_path.glob("*.xlsx")):
            match = pattern.match(filepath.name)
            if match:
                dim_code = match.group(1)
                country_name = match.group(2)
                country_code = self._resolve_country_code(country_name)
                result.append({
                    "dimension": dim_code,
                    "country": country_code,
                    "filepath": str(filepath),
                })
        return result

    def read_indicators(self, dimension: str, country: str) -> list[dict[str, Any]]:
        """Lee todos los indicadores de una dimensión/país.

        Busca el archivo ``{dimension}_{country_name}.xlsx`` y
        extrae los datos de cada hoja siguiendo el formato de
        plantilla OE2.

        Args:
            dimension: Código de dimensión (IT, TC, GR, IA).
            country: Código de país (BR, MX, CO) o nombre completo.

        Returns:
            Lista de diccionarios con los 14 campos de la plantilla.

        Raises:
            ExcelFileNotFoundError: Si el archivo no existe.
            ExcelStructureError: Si la estructura no es válida.
        """
        filepath = self._find_file(dimension, country)
        if filepath is None:
            raise ExcelFileNotFoundError(
                f"{dimension}_{country}.xlsx en {self._base_path}"
            )

        wb = openpyxl.load_workbook(str(filepath), data_only=True, read_only=True)
        indicators: list[dict[str, Any]] = []

        try:
            for sheet_name in wb.sheetnames:
                record = self._read_sheet(wb[sheet_name], sheet_name, str(filepath))
                if record:
                    record["_archivo_origen"] = str(filepath)
                    record["_hoja"] = sheet_name
                    indicators.append(record)
        finally:
            wb.close()

        return indicators

    def get_file_hash(self, filepath: str) -> str:
        """Calcula el hash MD5 de un archivo.

        Args:
            filepath: Ruta al archivo.

        Returns:
            Hash MD5 como cadena hexadecimal.
        """
        h = hashlib.md5()
        with open(filepath, "rb") as f:
            for chunk in iter(lambda: f.read(8192), b""):
                h.update(chunk)
        return h.hexdigest()

    # ---- Métodos internos ----

    def _find_file(self, dimension: str, country: str) -> Path | None:
        """Busca un archivo Excel por dimensión y país.

        Intenta varias convenciones de nombre:
        ``GR_Brasil.xlsx``, ``GR_BR.xlsx``, etc.

        Args:
            dimension: Código de dimensión.
            country: Código o nombre de país.

        Returns:
            Path al archivo encontrado, o None.
        """
        country_names = self._get_country_variants(country)
        for name in country_names:
            candidate = self._base_path / f"{dimension}_{name}.xlsx"
            if candidate.exists():
                return candidate
        return None

    def _get_country_variants(self, country: str) -> list[str]:
        """Genera variantes del nombre de país para búsqueda de archivos.

        Args:
            country: Código o nombre de país.

        Returns:
            Lista de posibles nombres de archivo.
        """
        name_map = {
            "BR": ["Brasil", "brazil", "BR"],
            "MX": ["México", "Mexico", "mexico", "MX"],
            "CO": ["Colombia", "colombia", "CO"],
        }
        code = country.upper()
        if code in name_map:
            return name_map[code]
        return [country, country.capitalize(), country.upper()]

    def _resolve_country_code(self, name: str) -> str:
        """Resuelve un nombre de país a su código ISO-2.

        Args:
            name: Nombre del país en cualquier formato.

        Returns:
            Código ISO-2 (BR, MX, CO).
        """
        lower = name.lower().strip()
        return _COUNTRY_NAME_MAP.get(lower, name.upper()[:2])

    def _read_sheet(
        self,
        sheet: Any,
        sheet_name: str,
        filepath: str,
    ) -> dict[str, Any] | None:
        """Lee una hoja de Excel con formato Campo/Valor.

        Cada hoja tiene columna A = nombres de campo,
        columna B = valores.  Se mapean a un diccionario.

        Args:
            sheet: Objeto worksheet de openpyxl.
            sheet_name: Nombre de la hoja (ej: "GR.1.1").
            filepath: Ruta al archivo (para mensajes de error).

        Returns:
            Diccionario con los campos extraídos, o None si la hoja está vacía.
        """
        data: dict[str, Any] = {}

        for row in sheet.iter_rows(min_row=1, max_col=2, values_only=True):
            if row[0] is None:
                continue
            field_name = str(row[0]).strip()
            field_value = row[1]
            # Convertir valores de fecha a string
            if hasattr(field_value, "isoformat"):
                field_value = field_value.isoformat()
            elif field_value is None:
                field_value = ""
            data[field_name] = field_value

        if not data:
            return None

        # Validar que el campo 'Código Indicador' siga el patrón XX.Y.Z
        code = str(data.get("Código Indicador", ""))
        if code and not re.match(INDICATOR_CODE_PATTERN, code):
            # Intentar con nombre de hoja
            if re.match(INDICATOR_CODE_PATTERN, sheet_name):
                data["Código Indicador"] = sheet_name

        # Normalizar el campo Completitud a float
        completitud = data.get("Completitud", 1.0)
        if isinstance(completitud, str):
            try:
                completitud = float(completitud.replace("%", "").strip())
                if completitud > 1:
                    completitud = completitud / 100.0
            except (ValueError, AttributeError):
                completitud = 1.0
        data["Completitud"] = float(completitud) if completitud else 1.0

        return data
