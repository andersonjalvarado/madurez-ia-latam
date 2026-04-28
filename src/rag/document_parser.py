"""
Parser de documentos para el módulo RAG.

Extrae texto estructurado de las plantillas Excel del OE2 y de los
resultados Gold del pipeline Medallion, generando documentos textuales
aptos para segmentación y vectorización.

Cada hoja Excel (1 indicador = 15 campos) se convierte en un documento
con metadatos enriquecidos. Los resultados Gold se formatean como
documentos de análisis comparativo.
"""

from __future__ import annotations

import json
import logging
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

import openpyxl

logger = logging.getLogger(__name__)

# ── Campos esperados en cada hoja Excel (OE2) ──────────────────────
EXCEL_FIELD_ROWS: dict[str, int] = {
    "codigo_indicador": 1,
    "nombre_indicador": 2,
    "pais": 3,
    "valor_numerico": 4,
    "unidad_medida": 5,
    "fuente_primaria": 6,
    "url_fuente": 7,
    "anio_periodo": 8,
    "fecha_recoleccion": 9,
    "tipo_dato": 10,
    "completitud": 11,
    "observaciones": 12,
    "recolectado_por": 13,
    "verificado_por": 14,
}

# ── Mapeo de prefijos de dimensión a nombres completos ──────────────
DIMENSION_NAMES: dict[str, str] = {
    "IT": "Infraestructura Tecnológica",
    "TC": "Talento y Capacidades",
    "GR": "Gobernanza y Regulación",
    "IA": "Innovación y Adopción",
}


@dataclass
class ParsedDocument:
    """Documento parseado listo para segmentación y vectorización.

    Attributes:
        text: Contenido textual completo del documento.
        metadata: Metadatos para filtrado en ChromaDB (país, dimensión, etc.).
        source_type: Origen del documento ('excel' o 'gold').
    """

    text: str
    metadata: dict[str, str] = field(default_factory=dict)
    source_type: str = "excel"


class DocumentParser:
    """Parsea plantillas Excel OE2 y resultados Gold en documentos textuales.

    Implementa el Strategy Pattern: cada tipo de fuente (Excel, Gold JSON)
    tiene su propia lógica de extracción, pero expone una interfaz uniforme.

    Args:
        excel_dir: Directorio con las 12 plantillas Excel (data/raw/excel/).
        gold_dir: Directorio con los 3 archivos Gold JSON (data/gold/).
    """

    def __init__(self, excel_dir: str | Path, gold_dir: str | Path) -> None:
        self._excel_dir = Path(excel_dir)
        self._gold_dir = Path(gold_dir)

    # ── API pública ─────────────────────────────────────────────────

    def parse_all(self) -> list[ParsedDocument]:
        """Parsea todas las fuentes disponibles y retorna documentos unificados.

        Returns:
            Lista de ParsedDocument listos para segmentación.
        """
        documents: list[ParsedDocument] = []
        documents.extend(self.parse_excel_templates())
        documents.extend(self.parse_gold_results())
        logger.info(
            "DocumentParser: %d documentos parseados en total "
            "(%d Excel + %d Gold)",
            len(documents),
            len([d for d in documents if d.source_type == "excel"]),
            len([d for d in documents if d.source_type == "gold"]),
        )
        return documents

    def parse_excel_templates(self) -> list[ParsedDocument]:
        """Parsea las plantillas Excel del OE2.

        Itera sobre cada archivo .xlsx en el directorio de Excel,
        extrae los 15 campos de cada hoja y genera un documento textual.

        Returns:
            Lista de ParsedDocument, uno por indicador (hoja Excel).
        """
        documents: list[ParsedDocument] = []

        if not self._excel_dir.exists():
            logger.warning(
                "Directorio Excel no encontrado: %s", self._excel_dir
            )
            return documents

        xlsx_files = sorted(self._excel_dir.glob("*.xlsx"))
        if not xlsx_files:
            logger.warning(
                "No se encontraron archivos .xlsx en %s", self._excel_dir
            )
            return documents

        for xlsx_path in xlsx_files:
            try:
                file_docs = self._parse_single_excel(xlsx_path)
                documents.extend(file_docs)
                logger.debug(
                    "Parseado %s: %d indicadores", xlsx_path.name, len(file_docs)
                )
            except Exception as exc:
                logger.error(
                    "Error parseando %s: %s", xlsx_path.name, exc
                )

        return documents

    def parse_gold_results(self) -> list[ParsedDocument]:
        """Parsea los resultados Gold (scores calculados) como documentos.

        Genera documentos textuales a partir de:
            - gold_scores_total.json (score total por país)
            - gold_scores_dimension.json (scores por dimensión)
            - gold_scores_subdimension.json (scores por subdimensión)

        Returns:
            Lista de ParsedDocument con resultados Gold.
        """
        documents: list[ParsedDocument] = []

        if not self._gold_dir.exists():
            logger.warning(
                "Directorio Gold no encontrado: %s", self._gold_dir
            )
            return documents

        # ── Scores totales ──
        total_path = self._gold_dir / "gold_scores_total.json"
        if total_path.exists():
            documents.extend(self._parse_gold_total(total_path))

        # ── Scores por dimensión ──
        dim_path = self._gold_dir / "gold_scores_dimension.json"
        if dim_path.exists():
            documents.extend(self._parse_gold_dimension(dim_path))

        # ── Scores por subdimensión ──
        subdim_path = self._gold_dir / "gold_scores_subdimension.json"
        if subdim_path.exists():
            documents.extend(self._parse_gold_subdimension(subdim_path))

        return documents

    # ── Métodos internos: Excel ─────────────────────────────────────

    def _parse_single_excel(self, xlsx_path: Path) -> list[ParsedDocument]:
        """Parsea un archivo Excel completo (todas sus hojas).

        Args:
            xlsx_path: Ruta al archivo .xlsx.

        Returns:
            Lista de ParsedDocument, uno por hoja.
        """
        documents: list[ParsedDocument] = []
        wb = openpyxl.load_workbook(xlsx_path, read_only=True, data_only=True)

        # Extraer dimensión y país del nombre del archivo (ej: GR_Brasil.xlsx)
        file_stem = xlsx_path.stem  # "GR_Brasil"
        parts = file_stem.split("_")
        dim_code = parts[0] if len(parts) >= 2 else "XX"
        country = parts[1] if len(parts) >= 2 else "Desconocido"
        dim_name = DIMENSION_NAMES.get(dim_code, dim_code)

        for sheet_name in wb.sheetnames:
            try:
                ws = wb[sheet_name]
                doc = self._parse_sheet(ws, dim_code, dim_name, country, xlsx_path.name)
                if doc:
                    documents.append(doc)
            except Exception as exc:
                logger.warning(
                    "Error parseando hoja '%s' de %s: %s",
                    sheet_name, xlsx_path.name, exc,
                )

        wb.close()
        return documents

    def _parse_sheet(
        self,
        ws: Any,
        dim_code: str,
        dim_name: str,
        country: str,
        file_name: str,
    ) -> ParsedDocument | None:
        """Parsea una hoja individual de Excel (1 indicador = 15 campos).

        Args:
            ws: Worksheet de openpyxl.
            dim_code: Código de dimensión (IT, TC, GR, IA).
            dim_name: Nombre completo de la dimensión.
            country: Nombre del país.
            file_name: Nombre del archivo fuente.

        Returns:
            ParsedDocument con el texto estructurado del indicador.
        """

        def _cell_value(row: int, col: int = 2) -> str:
            """Extrae el valor de una celda como string limpio."""
            val = ws.cell(row=row, column=col).value
            return str(val).strip() if val is not None else ""

        # Extraer campos clave
        indicator_code = _cell_value(EXCEL_FIELD_ROWS["codigo_indicador"])
        indicator_name = _cell_value(EXCEL_FIELD_ROWS["nombre_indicador"])
        value = _cell_value(EXCEL_FIELD_ROWS["valor_numerico"])
        unit = _cell_value(EXCEL_FIELD_ROWS["unidad_medida"])
        source = _cell_value(EXCEL_FIELD_ROWS["fuente_primaria"])
        url = _cell_value(EXCEL_FIELD_ROWS["url_fuente"])
        period = _cell_value(EXCEL_FIELD_ROWS["anio_periodo"])
        data_type = _cell_value(EXCEL_FIELD_ROWS["tipo_dato"])
        completeness = _cell_value(EXCEL_FIELD_ROWS["completitud"])
        observations = _cell_value(EXCEL_FIELD_ROWS["observaciones"])

        if not indicator_code and not indicator_name:
            return None

        # Construir texto estructurado
        text_parts = [
            f"Indicador {indicator_code} - {indicator_name}",
            f"País: {country}",
            f"Dimensión: {dim_name} ({dim_code})",
            f"Valor: {value}",
        ]

        if unit:
            text_parts.append(f"Unidad: {unit}")
        if source:
            text_parts.append(f"Fuente: {source}")
        if url:
            text_parts.append(f"URL: {url}")
        if period:
            text_parts.append(f"Período: {period}")
        if data_type:
            text_parts.append(f"Tipo de dato: {data_type}")
        if completeness:
            text_parts.append(f"Completitud: {completeness}")
        if observations:
            text_parts.append(f"Observaciones: {observations}")

        text = "\n".join(text_parts)

        # Extraer subdimensión del código (ej: "GR.1.1" → "GR.1")
        subdim_id = ".".join(indicator_code.split(".")[:2]) if "." in indicator_code else ""

        metadata = {
            "source_type": "excel",
            "country": country,
            "country_code": self._country_to_code(country),
            "dimension": dim_code,
            "dimension_name": dim_name,
            "subdimension": subdim_id,
            "indicator_id": indicator_code,
            "indicator_name": indicator_name,
            "data_type": data_type.lower() if data_type else "unknown",
            "file_name": file_name,
        }

        return ParsedDocument(text=text, metadata=metadata, source_type="excel")

    # ── Métodos internos: Gold ──────────────────────────────────────

    def _parse_gold_total(self, path: Path) -> list[ParsedDocument]:
        """Parsea gold_scores_total.json en documentos textuales.

        Args:
            path: Ruta al archivo JSON.

        Returns:
            Lista de ParsedDocument con scores totales por país.
        """
        documents: list[ParsedDocument] = []
        try:
            data = json.loads(path.read_text(encoding="utf-8"))
            records = data if isinstance(data, list) else [data]

            for record in records:
                country = record.get("pais", record.get("country", "Desconocido"))
                country_code = record.get("pais_id", record.get("country_code", ""))
                score = record.get("score", record.get("score_total", 0))
                score_lower = record.get("score_lower", record.get("ic_lower", 0))
                score_upper = record.get("score_upper", record.get("ic_upper", 0))
                level = record.get("nivel_madurez", record.get("maturity_level", 0))
                level_name = record.get("nombre_nivel", record.get("level_name", ""))

                text = (
                    f"Score total de madurez IA para {country}: {score:.2f}\n"
                    f"Intervalo de confianza 95%: [{score_lower:.2f}, {score_upper:.2f}]\n"
                    f"Nivel de madurez: {level} - {level_name}\n"
                    f"Interpretación: {country} se encuentra en el nivel "
                    f"'{level_name}' del modelo de madurez en adopción de IA "
                    f"para el sector financiero latinoamericano."
                )

                metadata = {
                    "source_type": "gold_total",
                    "country": country,
                    "country_code": country_code,
                    "level": "total",
                    "score": str(round(score, 2)),
                    "maturity_level": str(level),
                }
                documents.append(
                    ParsedDocument(text=text, metadata=metadata, source_type="gold")
                )

        except Exception as exc:
            logger.error("Error parseando gold_scores_total.json: %s", exc)

        return documents

    def _parse_gold_dimension(self, path: Path) -> list[ParsedDocument]:
        """Parsea gold_scores_dimension.json en documentos textuales.

        Args:
            path: Ruta al archivo JSON.

        Returns:
            Lista de ParsedDocument con scores por dimensión y país.
        """
        documents: list[ParsedDocument] = []
        try:
            data = json.loads(path.read_text(encoding="utf-8"))
            records = data if isinstance(data, list) else [data]

            for record in records:
                country = record.get("pais", record.get("country", "Desconocido"))
                country_code = record.get("pais_id", record.get("country_code", ""))
                dim_id = record.get("dimension_id", record.get("dimension", ""))
                dim_name = DIMENSION_NAMES.get(dim_id, dim_id)
                score = record.get("score", 0)
                score_lower = record.get("score_lower", record.get("ic_lower", 0))
                score_upper = record.get("score_upper", record.get("ic_upper", 0))

                text = (
                    f"Score de {dim_name} ({dim_id}) para {country}: {score:.2f}\n"
                    f"Intervalo de confianza 95%: [{score_lower:.2f}, {score_upper:.2f}]\n"
                    f"Esta dimensión evalúa aspectos de {dim_name.lower()} "
                    f"en el contexto de adopción de IA en el sector financiero."
                )

                metadata = {
                    "source_type": "gold_dimension",
                    "country": country,
                    "country_code": country_code,
                    "dimension": dim_id,
                    "dimension_name": dim_name,
                    "level": "dimension",
                    "score": str(round(score, 2)),
                }
                documents.append(
                    ParsedDocument(text=text, metadata=metadata, source_type="gold")
                )

        except Exception as exc:
            logger.error("Error parseando gold_scores_dimension.json: %s", exc)

        return documents

    def _parse_gold_subdimension(self, path: Path) -> list[ParsedDocument]:
        """Parsea gold_scores_subdimension.json en documentos textuales.

        Args:
            path: Ruta al archivo JSON.

        Returns:
            Lista de ParsedDocument con scores por subdimensión y país.
        """
        documents: list[ParsedDocument] = []
        try:
            data = json.loads(path.read_text(encoding="utf-8"))
            records = data if isinstance(data, list) else [data]

            for record in records:
                country = record.get("pais", record.get("country", "Desconocido"))
                country_code = record.get("pais_id", record.get("country_code", ""))
                subdim_id = record.get("subdimension_id", record.get("subdimension", ""))
                dim_id = subdim_id.split(".")[0] if "." in subdim_id else ""
                dim_name = DIMENSION_NAMES.get(dim_id, dim_id)
                score = record.get("score", 0)
                subdim_name = record.get("nombre", record.get("name", subdim_id))

                text = (
                    f"Score de subdimensión {subdim_id} ({subdim_name}) "
                    f"para {country}: {score:.2f}\n"
                    f"Pertenece a la dimensión {dim_name} ({dim_id})."
                )

                metadata = {
                    "source_type": "gold_subdimension",
                    "country": country,
                    "country_code": country_code,
                    "dimension": dim_id,
                    "subdimension": subdim_id,
                    "level": "subdimension",
                    "score": str(round(score, 2)),
                }
                documents.append(
                    ParsedDocument(text=text, metadata=metadata, source_type="gold")
                )

        except Exception as exc:
            logger.error("Error parseando gold_scores_subdimension.json: %s", exc)

        return documents

    # ── Utilidades ──────────────────────────────────────────────────

    @staticmethod
    def _country_to_code(country: str) -> str:
        """Convierte nombre de país a código ISO de 2 letras.

        Args:
            country: Nombre del país en español.

        Returns:
            Código de 2 letras (BR, MX, CO) o cadena vacía.
        """
        mapping = {
            "brasil": "BR",
            "méxico": "MX",
            "mexico": "MX",
            "colombia": "CO",
        }
        return mapping.get(country.lower().strip(), "")
