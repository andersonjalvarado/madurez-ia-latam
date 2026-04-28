"""
Validador estructural de la capa Bronze.

Verifica que cada hoja Excel cumple con la plantilla OE2:
15 campos requeridos, formato de código XX.Y.Z, y campos
obligatorios no vacíos (País, Valor Numérico, Fuente Primaria).
"""

from __future__ import annotations

import re
from typing import Any

from src.shared.constants import INDICATOR_CODE_PATTERN, REQUIRED_EXCEL_FIELDS
from src.shared.exceptions import ExcelStructureError, InvalidIndicatorCodeError


class BronzeValidator:
    """Valida la estructura de los registros leídos desde Excel.

    Implementa las validaciones definidas en OE3 §2.1:
    - Presencia de campos requeridos
    - Formato de código de indicador
    - Campos obligatorios no vacíos
    """

    MANDATORY_FIELDS: list[str] = ["País", "Valor Numérico", "Fuente Primaria"]

    def validate_record(
        self,
        record: dict[str, Any],
        filepath: str = "",
        sheet_name: str = "",
    ) -> list[str]:
        """Valida un registro extraído de una hoja Excel.

        Args:
            record: Diccionario con los campos de la plantilla.
            filepath: Ruta del archivo (para mensajes de error).
            sheet_name: Nombre de la hoja (para mensajes de error).

        Returns:
            Lista de advertencias (vacía si todo es válido).

        Raises:
            ExcelStructureError: Si faltan campos requeridos críticos.
            InvalidIndicatorCodeError: Si el código no sigue XX.Y.Z.
        """
        warnings: list[str] = []

        # 1. Verificar campos requeridos
        present_fields = set(record.keys())
        # Excluir campos internos que empiezan con _
        expected = set(REQUIRED_EXCEL_FIELDS)
        missing = expected - present_fields
        # Tolerar la ausencia de campos opcionales
        critical_missing = [f for f in missing if f in self.MANDATORY_FIELDS]
        if critical_missing:
            raise ExcelStructureError(filepath, sheet_name, critical_missing)
        if missing:
            warnings.append(f"Campos opcionales faltantes: {', '.join(missing)}")

        # 2. Validar código de indicador
        code = str(record.get("Código Indicador", "")).strip()
        if code and not re.match(INDICATOR_CODE_PATTERN, code):
            raise InvalidIndicatorCodeError(code)

        # 3. Validar campos obligatorios no vacíos
        for field in self.MANDATORY_FIELDS:
            value = record.get(field)
            if value is None or (isinstance(value, str) and not value.strip()):
                warnings.append(f"Campo obligatorio vacío: '{field}' en {sheet_name}")

        # 4. Validar completitud como valor numérico en [0, 1]
        completitud = record.get("Completitud", 1.0)
        if isinstance(completitud, (int, float)):
            if not 0.0 <= completitud <= 1.0:
                warnings.append(
                    f"Completitud fuera de rango [0,1]: {completitud} en {sheet_name}"
                )

        return warnings

    def validate_batch(
        self,
        records: list[dict[str, Any]],
        filepath: str = "",
    ) -> dict[str, Any]:
        """Valida un lote de registros de un archivo Excel.

        Args:
            records: Lista de registros a validar.
            filepath: Ruta del archivo fuente.

        Returns:
            Dict con 'valid_count', 'warning_count', 'error_count', 'details'.
        """
        stats: dict[str, Any] = {
            "valid_count": 0,
            "warning_count": 0,
            "error_count": 0,
            "details": [],
        }

        for record in records:
            sheet = record.get("_hoja", "unknown")
            try:
                warnings = self.validate_record(record, filepath, sheet)
                if warnings:
                    stats["warning_count"] += len(warnings)
                    stats["details"].extend(warnings)
                stats["valid_count"] += 1
            except (ExcelStructureError, InvalidIndicatorCodeError) as e:
                stats["error_count"] += 1
                stats["details"].append(f"ERROR en {sheet}: {e}")

        return stats
