"""
Servicio de Generación de Reportes. RF-009 Generar reporte, RF-010
Exportar a Excel, RF-011 Exportar a PDF. HU-006.

Corrección de exportación: el servicio anterior ignoraba el tipo de
reporte seleccionado (siempre generaba la matriz normativa completa,
sin importar si el usuario eligió "Incumplimientos" o "Acciones
correctivas") y solo exportaba un subconjunto parcial de los campos
de la norma. Esta versión:
  1) genera el contenido correcto según el tipo de reporte elegido,
  2) incluye TODOS los campos almacenados de cada entidad exportada
     (tanto en Excel como en PDF), evitando pérdida de información.
El filtro por Sede fue retirado del módulo de Reportes a solicitud
del usuario (ya no se ofrece esa opción en la interfaz).
"""
import os
from datetime import date, datetime
from typing import Optional

from db.connection import get_cursor
from models.entities import LogAuditoria
from repositories.accion_repository import AccionCorrectivaRepository
from repositories.auditoria_repository import AuditoriaRepository
from services.auth_service import AuthService
from utils import paths

CARPETA_REPORTES = paths.carpeta_reportes()

# Código y versión del formato institucional. Son FIJOS: no cambian con el
# tipo de reporte, la fecha ni el formato (Excel o PDF).
CODIGO_FORMATO = "1.2.2-30.91"
VERSION_FORMATO = "1"

TIPO_MATRIZ_COMPLETA = "Matriz normativa completa"
TIPO_INCUMPLIMIENTOS = "Incumplimientos"
TIPO_ACCIONES_CORRECTIVAS = "Acciones correctivas"
TIPOS_REPORTE = (TIPO_MATRIZ_COMPLETA, TIPO_INCUMPLIMIENTOS, TIPO_ACCIONES_CORRECTIVAS)


class ReporteService:

    def __init__(self, auth_service: AuthService):
        self._auth = auth_service
        self._auditoria_repo = AuditoriaRepository()
        self._accion_repo = AccionCorrectivaRepository()
        os.makedirs(CARPETA_REPORTES, exist_ok=True)

    def verificar_datos(self, tipo_reporte: str,
                          fecha_desde=None, fecha_hasta=None) -> tuple[bool, int]:
        """
        Consulta cuántos registros devuelven los filtros SIN generar ningún archivo.
        Retorna (tiene_datos: bool, cantidad: int).
        Llamar ANTES de generar_reporte para evitar crear archivos vacíos.
        """
        if tipo_reporte not in TIPOS_REPORTE:
            return False, 0
        try:
            if tipo_reporte == TIPO_ACCIONES_CORRECTIVAS:
                _, filas = self._datos_acciones_correctivas(fecha_desde, fecha_hasta)
            elif tipo_reporte == TIPO_INCUMPLIMIENTOS:
                _, filas = self._datos_matriz_normativa(
                    fecha_desde, fecha_hasta, solo_incumplimientos=True)
            else:
                _, filas = self._datos_matriz_normativa(
                    fecha_desde, fecha_hasta, solo_incumplimientos=False)
            return len(filas) > 0, len(filas)
        except Exception:
            return False, 0

    def generar_reporte(self, tipo_reporte: str, formato: str,
                          fecha_desde: Optional[date] = None,
                          fecha_hasta: Optional[date] = None) -> str:
        """RF-009/RF-010/RF-011. Genera el reporte solicitado y devuelve la ruta
        del archivo. `tipo_reporte` determina QUÉ datos se exportan; `formato`
        determina el archivo de salida (XLSX o PDF)."""
        if tipo_reporte not in TIPOS_REPORTE:
            raise ValueError(f"Tipo de reporte no soportado: {tipo_reporte}")
        if formato not in ("XLSX", "PDF"):
            raise ValueError(f"Formato de reporte no soportado: {formato}")

        if tipo_reporte == TIPO_ACCIONES_CORRECTIVAS:
            encabezados, filas = self._datos_acciones_correctivas(fecha_desde, fecha_hasta)
        elif tipo_reporte == TIPO_INCUMPLIMIENTOS:
            encabezados, filas = self._datos_matriz_normativa(
                fecha_desde, fecha_hasta, solo_incumplimientos=True)
        else:
            encabezados, filas = self._datos_matriz_normativa(
                fecha_desde, fecha_hasta, solo_incumplimientos=False)

        # ── Verificar que hay datos antes de generar el archivo ────────────
        if not filas:
            raise ValueError(
                "No se encontraron datos con los filtros aplicados.\n"
                "Cambie el rango de fechas o el tipo de reporte e intente nuevamente.")

        marca_tiempo = datetime.now().strftime("%Y%m%d_%H%M%S")
        nombre_base = tipo_reporte.lower().replace(" ", "_")
        if formato == "XLSX":
            ruta = os.path.join(CARPETA_REPORTES, f"{nombre_base}_{marca_tiempo}.xlsx")
            self._exportar_xlsx(tipo_reporte, encabezados, filas, ruta)
        else:
            ruta = os.path.join(CARPETA_REPORTES, f"{nombre_base}_{marca_tiempo}.pdf")
            self._exportar_pdf(tipo_reporte, encabezados, filas, ruta)

        self._registrar_generacion(tipo_reporte, formato, fecha_desde, fecha_hasta, ruta)
        return ruta

    # ------------------------------------------------------------------
    # Obtención de datos completos (todas las columnas almacenadas)
    # ------------------------------------------------------------------
    def _datos_matriz_normativa(self, fecha_desde, fecha_hasta,
                                  solo_incumplimientos: bool) -> tuple[list[str], list[list]]:
        condiciones, parametros = [], []
        if fecha_desde:
            condiciones.append("n.fecha_registro::date >= %s")
            parametros.append(fecha_desde)
        if fecha_hasta:
            condiciones.append("n.fecha_registro::date <= %s")
            parametros.append(fecha_hasta)
        if solo_incumplimientos:
            condiciones.append("ultimo.nombre_estado = 'No Cumple'")

        sql = """
            SELECT t.nombre_tipo AS tipo, n.numero, n.anio, e.nombre AS entidad_emisora,
                   n.titulo, n.articulos_que_aplican, n.descripcion AS descripcion_requisito,
                   n.exigencia_legal, n.registros_evidencia_tipo,
                   COALESCE(ultimo.nombre_estado, 'Sin evaluar') AS evaluacion_cumplimiento,
                   COALESCE(ultimo.acciones_realizadas, '') AS acciones_realizadas,
                   COALESCE(ultimo.acciones_mejora, '') AS acciones_mejora,
                   f.nombre_frecuencia AS frecuencia_seguimiento,
                   n.responsable_cargo AS responsable,
                   n.fecha_ultima_evaluacion
            FROM norma n
            JOIN tipo_norma t ON t.id_tipo_norma = n.id_tipo_norma
            JOIN entidad_emisora e ON e.id_entidad = n.id_entidad_emisora
            LEFT JOIN frecuencia_seguimiento f ON f.id_frecuencia = n.id_frecuencia_seguimiento
            LEFT JOIN LATERAL (
                SELECT ec.nombre_estado, sc.acciones_realizadas, sc.acciones_mejora
                FROM seguimiento_cumplimiento sc
                JOIN estado_cumplimiento ec ON ec.id_estado_cumplimiento = sc.id_estado_cumplimiento
                WHERE sc.id_norma = n.id_norma
                ORDER BY sc.fecha_evaluacion DESC, sc.id_seguimiento DESC LIMIT 1
            ) ultimo ON TRUE
        """
        if condiciones:
            sql += " WHERE " + " AND ".join(condiciones)
        sql += " ORDER BY n.titulo"

        with get_cursor() as cur:
            cur.execute(sql, tuple(parametros))
            registros = [dict(row) for row in cur.fetchall()]

        encabezados = ["Tipo", "Número", "Año", "Entidad emisora", "Norma",
                        "Artículos que aplican", "Título de la norma", "Objeto",
                        "Registros de evidencia", "Evaluación de cumplimiento",
                        "Acciones ejecutadas", "Acciones de mejora",
                        "Frecuencia de seguimiento", "Responsable",
                        "Última evaluación"]
        filas = [[
            r["tipo"], r["numero"], r["anio"], r["entidad_emisora"], r["titulo"],
            r["articulos_que_aplican"] or "", r["descripcion_requisito"] or "",
            r["exigencia_legal"] or "", r["registros_evidencia_tipo"] or "",
            r["evaluacion_cumplimiento"], r["acciones_realizadas"] or "",
            r["acciones_mejora"] or "",
            r["frecuencia_seguimiento"] or "",
            r["responsable"] or "",
            str(r["fecha_ultima_evaluacion"] or ""),
        ] for r in registros]
        return encabezados, filas

    def _datos_acciones_correctivas(self, fecha_desde, fecha_hasta) -> tuple[list[str], list[list]]:
        acciones = self._accion_repo.listar()
        if fecha_desde:
            acciones = [a for a in acciones if a.fecha_apertura and a.fecha_apertura >= fecha_desde]
        if fecha_hasta:
            acciones = [a for a in acciones if a.fecha_apertura and a.fecha_apertura <= fecha_hasta]

        encabezados = ["Código", "Norma relacionada", "Seguimiento (fecha)",
                        "Acciones de mejora del seguimiento", "Descripción de la acción",
                        "Estado", "Responsable", "Fecha de apertura", "Fecha límite",
                        "Fecha de cierre"]
        filas = [[
            a.codigo, a.norma_titulo, str(a.fecha_seguimiento or ""),
            a.acciones_mejora or "", a.descripcion,
            a.nombre_estado_accion, a.nombre_responsable or "", str(a.fecha_apertura or ""),
            str(a.fecha_compromiso or ""), str(a.fecha_cierre or ""),
        ] for a in acciones]
        return encabezados, filas

    # ------------------------------------------------------------------
    # Exportación (incluye siempre todas las columnas recibidas)
    # ------------------------------------------------------------------
    @staticmethod
    def _exportar_xlsx(titulo: str, encabezados: list[str], filas: list[list], ruta: str) -> None:
        """Genera un archivo Excel con cabecera profesional inspirada en el
        template R34-MATRIZ_LEGAL_SST: logo institucional en A1, título
        corporativo en B1 (fusionado), metadatos (Código, Versión, Emisión,
        Página) en filas 2-3, encabezados de columna en azul institucional
        (#153D64, texto blanco/negrita) en fila 4, y datos desde fila 5.
        """
        from openpyxl import Workbook
        from openpyxl.styles import Alignment, Border, Font, PatternFill, Side
        from openpyxl.utils import get_column_letter
        from openpyxl.drawing.image import Image as XLImage
        from datetime import datetime
        import os

        # Colores institucionales (extraídos del template)
        AZUL_HEADER = "153D64"   # Encabezados de columna
        AZUL_TITULO = "02468F"   # Fondo del bloque de título
        DORADO = "FFCF01"        # Línea decorativa dorada

        wb = Workbook()
        hoja = wb.active
        hoja.title = titulo[:31]

        num_cols = max(len(encabezados), 1)
        ultima_col_letra = get_column_letter(num_cols)

        # ---- Ajustar ancho de columnas A = logo (fija), resto = auto ------
        hoja.column_dimensions["A"].width = 18

        # ---- Bloque de logo (fila 1, col A) --------------------------------
        logo_path = paths.ruta_asset("logo_universidad.png")
        if os.path.exists(logo_path):
            try:
                img = XLImage(logo_path)
                img.width, img.height = 120, 80
                img.anchor = "A1"
                hoja.add_image(img)
            except Exception:
                pass

        # ---- Fila 1: título corporativo ------------------------------------
        hoja.merge_cells(f"B1:{ultima_col_letra}1")
        celda_titulo = hoja["B1"]
        celda_titulo.value = ("MATRIZ DE REQUISITOS LEGALES SG-SST\n"
                                "INSTITUCIÓN UNIVERSITARIA COLEGIO MAYOR DEL CAUCA")
        celda_titulo.font = Font(name="Arial", bold=True, size=14, color="FFFFFF")
        celda_titulo.fill = PatternFill("solid", fgColor=AZUL_TITULO)
        celda_titulo.alignment = Alignment(horizontal="center", vertical="center",
                                              wrap_text=True)
        hoja.row_dimensions[1].height = 55

        # ---- Fila 2: metadatos (etiquetas) ---------------------------------
        hoja.row_dimensions[2].height = 20
        metadatos = [("B", "Código"), ("D", "Versión"), ("F", "Emisión"), ("H", "Fecha"),
                      ("J", "Tipo de reporte")]
        for col, etq in metadatos:
            c = hoja[f"{col}2"]
            c.value = etq
            c.font = Font(name="Arial", bold=True, size=10)
            c.alignment = Alignment(horizontal="center", vertical="center")
            c.fill = PatternFill("solid", fgColor="D9E2F3")

        # ---- Fila 3: valores de metadatos ----------------------------------
        hoja.row_dimensions[3].height = 18
        hoja["B3"].value = CODIGO_FORMATO
        hoja["D3"].value = VERSION_FORMATO
        hoja["F3"].value = datetime.now().strftime("%Y-%m-%d")
        hoja["H3"].value = datetime.now().strftime("%d/%m/%Y %H:%M")
        hoja["J3"].value = titulo
        for col in ["B", "D", "F", "H", "J"]:
            hoja[f"{col}3"].font = Font(name="Arial", size=10)
            hoja[f"{col}3"].alignment = Alignment(horizontal="center", vertical="center")

        # ---- Fila 4: línea decorativa dorada (optional) --------------------
        hoja.row_dimensions[4].height = 4
        for col_idx in range(1, num_cols + 2):
            cld = hoja.cell(row=4, column=col_idx)
            cld.fill = PatternFill("solid", fgColor=DORADO)

        # ---- Fila 5: encabezados de columnas (azul institucional) ----------
        hoja.row_dimensions[5].height = 35
        borde_fino = Border(
            left=Side(style="thin", color="FFFFFF"),
            right=Side(style="thin", color="FFFFFF"),
            top=Side(style="thin", color="FFFFFF"),
            bottom=Side(style="thin", color="FFFFFF"),
        )
        for col_idx, texto_enc in enumerate(encabezados, start=1):
            celda = hoja.cell(row=5, column=col_idx)
            celda.value = texto_enc
            celda.font = Font(name="Arial", bold=True, size=10, color="FFFFFF")
            celda.fill = PatternFill("solid", fgColor=AZUL_HEADER)
            celda.alignment = Alignment(horizontal="center", vertical="center",
                                           wrap_text=True)
            celda.border = borde_fino

        # ---- Datos a partir de fila 6 -------------------------------------
        borde_datos = Border(
            left=Side(style="thin", color="CCCCCC"),
            right=Side(style="thin", color="CCCCCC"),
            top=Side(style="thin", color="CCCCCC"),
            bottom=Side(style="thin", color="CCCCCC"),
        )
        if not filas:
            hoja.append(["(Sin registros para los filtros seleccionados)"])
        else:
            for fila_idx, fila in enumerate(filas):
                row_num = 6 + fila_idx
                bg_color = "FFFFFF" if fila_idx % 2 == 0 else "EEF2F7"
                for col_idx, valor in enumerate(fila, start=1):
                    celda = hoja.cell(row=row_num, column=col_idx)
                    celda.value = str(valor) if valor not in (None, "") else ""
                    celda.font = Font(name="Arial", size=9)
                    celda.fill = PatternFill("solid", fgColor=bg_color)
                    celda.alignment = Alignment(vertical="top", wrap_text=True)
                    celda.border = borde_datos
                hoja.row_dimensions[row_num].height = 40

        # ---- Ancho de columnas (auto-ajuste) --------------------------------
        for col_idx, enc in enumerate(encabezados, start=1):
            col_letra = get_column_letter(col_idx)
            if col_letra == "A":
                continue
            max_ancho = len(enc) + 2
            for fila in filas:
                val = str(fila[col_idx - 1]) if col_idx - 1 < len(fila) else ""
                max_ancho = max(max_ancho, min(len(val.split("\n")[0]), 50))
            hoja.column_dimensions[col_letra].width = max(12, min(max_ancho + 2, 55))

        # ---- Nota al pie --------------------------------------------------
        fila_pie = (6 + len(filas)) if filas else 7
        hoja.cell(row=fila_pie + 1, column=1).value = (
            f"Generado por NormaLAB · {datetime.now().strftime('%d/%m/%Y %H:%M')} · "
            "Institución Universitaria Colegio Mayor del Cauca · SG-SST")
        hoja.cell(row=fila_pie + 1, column=1).font = Font(name="Arial", size=8,
                                                             italic=True, color="777777")

        wb.save(ruta)

    @staticmethod
    def _exportar_pdf(titulo: str, encabezados: list[str], filas: list[list], ruta: str) -> None:
        """Genera un PDF con cabecera profesional: logo institucional, título
        corporativo, metadatos y tabla de datos con estilos consistentes con
        el template Excel de referencia."""
        from reportlab.lib import colors
        from reportlab.lib.pagesizes import landscape, letter
        from reportlab.lib.styles import getSampleStyleSheet, ParagraphStyle
        from reportlab.lib.units import cm
        from reportlab.platypus import (Image, Paragraph, SimpleDocTemplate,
                                          Spacer, Table, TableStyle)
        from datetime import datetime
        import os

        AZUL_INST = colors.HexColor("#02468F")
        AZUL_ENCAB = colors.HexColor("#153D64")
        DORADO_INST = colors.HexColor("#FFCF01")

        documento = SimpleDocTemplate(ruta, pagesize=landscape(letter),
                                        leftMargin=1.5 * cm, rightMargin=1.5 * cm,
                                        topMargin=1.5 * cm, bottomMargin=1.5 * cm)

        estilos = getSampleStyleSheet()
        estilo_titulo = ParagraphStyle("titulo",
                                         fontName="Helvetica-Bold", fontSize=14,
                                         textColor=colors.white, alignment=1)
        estilo_sub = ParagraphStyle("sub", fontName="Helvetica", fontSize=8,
                                       textColor=colors.white, alignment=1)
        estilo_meta = ParagraphStyle("meta", fontName="Helvetica", fontSize=8,
                                        textColor=colors.HexColor("#333333"), alignment=0)
        estilo_celda = ParagraphStyle("celda", fontName="Helvetica", fontSize=7.5,
                                        textColor=colors.HexColor("#1F2937"),
                                        leading=10, spaceBefore=1, spaceAfter=1)
        estilo_pie = ParagraphStyle("pie", fontName="Helvetica-Oblique", fontSize=7,
                                       textColor=colors.grey, alignment=1)

        elementos = []

        # ---- Cabecera: logo + título + metadatos --------------------------
        logo_path = paths.ruta_asset("logo_universidad.png")
        celda_logo = ""
        if os.path.exists(logo_path):
            try:
                img = Image(logo_path, width=2.5 * cm, height=2.0 * cm)
                celda_logo = img
            except Exception:
                celda_logo = Paragraph("UNIMAYOR", estilo_sub)
        else:
            celda_logo = Paragraph("UNIMAYOR", estilo_sub)

        texto_titulo = Paragraph(
            "MATRIZ DE REQUISITOS LEGALES SG-SST<br/>"
            "<font size='10'>INSTITUCIÓN UNIVERSITARIA COLEGIO MAYOR DEL CAUCA</font>",
            estilo_titulo)
        texto_tipo = Paragraph(titulo, estilo_sub)

        tabla_cabecera = Table(
            [[celda_logo, [texto_titulo, Spacer(1, 4), texto_tipo]]],
            colWidths=[3.5 * cm, None])
        tabla_cabecera.setStyle(TableStyle([
            ("BACKGROUND", (0, 0), (-1, -1), AZUL_INST),
            ("VALIGN", (0, 0), (-1, -1), "MIDDLE"),
            ("TOPPADDING", (0, 0), (-1, -1), 10),
            ("BOTTOMPADDING", (0, 0), (-1, -1), 10),
            ("LEFTPADDING", (0, 0), (0, -1), 8),
        ]))
        elementos.append(tabla_cabecera)

        # Línea dorada decorativa
        tabla_linea_dorada = Table([[""] * 2], colWidths=[None, None])
        tabla_linea_dorada.setStyle(TableStyle([
            ("BACKGROUND", (0, 0), (-1, -1), DORADO_INST),
            ("TOPPADDING", (0, 0), (-1, -1), 1),
            ("BOTTOMPADDING", (0, 0), (-1, -1), 1),
        ]))
        elementos.append(tabla_linea_dorada)

        # Fila de metadatos
        ahora = datetime.now()
        tabla_meta = Table(
            [[Paragraph(f"<b>Código:</b> {CODIGO_FORMATO}", estilo_meta),
              Paragraph(f"<b>Versión:</b> {VERSION_FORMATO}", estilo_meta),
              Paragraph(f"<b>Fecha generación:</b> {ahora.strftime('%d/%m/%Y %H:%M')}", estilo_meta),
              Paragraph(f"<b>Tipo reporte:</b> {titulo}", estilo_meta)]],
            colWidths=["*"] * 4)
        tabla_meta.setStyle(TableStyle([
            ("BACKGROUND", (0, 0), (-1, -1), colors.HexColor("#D9E2F3")),
            ("TOPPADDING", (0, 0), (-1, -1), 4),
            ("BOTTOMPADDING", (0, 0), (-1, -1), 4),
            ("LEFTPADDING", (0, 0), (-1, -1), 6),
        ]))
        elementos.append(tabla_meta)
        elementos.append(Spacer(1, 8))

        # ---- Tabla de datos -----------------------------------------------
        if not filas:
            elementos.append(Paragraph("Sin registros para los filtros seleccionados.",
                                          estilos["BodyText"]))
        else:
            datos = [[Paragraph(str(h), ParagraphStyle("hdr", fontName="Helvetica-Bold",
                                                          fontSize=7.5, textColor=colors.white,
                                                          alignment=1))
                       for h in encabezados]]
            for fila in filas:
                datos.append([Paragraph(str(v) if v not in (None, "") else "—", estilo_celda)
                               for v in fila])

            ancho_pg = landscape(letter)[0] - 3 * cm
            ancho_col = ancho_pg / len(encabezados)

            tabla = Table(datos, repeatRows=1, colWidths=[ancho_col] * len(encabezados))
            tabla.setStyle(TableStyle([
                ("BACKGROUND", (0, 0), (-1, 0), AZUL_ENCAB),
                ("TEXTCOLOR", (0, 0), (-1, 0), colors.white),
                ("ROWBACKGROUNDS", (0, 1), (-1, -1),
                  [colors.white, colors.HexColor("#EEF2F7")]),
                ("GRID", (0, 0), (-1, -1), 0.4, colors.HexColor("#CCCCCC")),
                ("VALIGN", (0, 0), (-1, -1), "TOP"),
                ("TOPPADDING", (0, 0), (-1, -1), 4),
                ("BOTTOMPADDING", (0, 0), (-1, -1), 4),
                ("LEFTPADDING", (0, 0), (-1, -1), 4),
            ]))
            elementos.append(tabla)

        elementos.append(Spacer(1, 12))
        elementos.append(Paragraph(
            f"Generado por NormaLAB · {ahora.strftime('%d/%m/%Y %H:%M')} · "
            "Institución Universitaria Colegio Mayor del Cauca · SG-SST",
            estilo_pie))
        documento.build(elementos)

    # ------------------------------------------------------------------
    def _registrar_generacion(self, tipo_reporte: str, formato: str,
                                fecha_desde, fecha_hasta, ruta: str) -> None:
        usuario = self._auth.obtener_usuario_actual()
        with get_cursor(commit=True) as cur:
            cur.execute(
                """
                INSERT INTO reporte_generado (tipo_reporte, formato, fecha_desde, fecha_hasta,
                                                ruta_archivo, id_usuario)
                VALUES (%s, %s, %s, %s, %s, %s)
                """,
                (tipo_reporte, formato, fecha_desde, fecha_hasta, ruta,
                 usuario.id_usuario),
            )
        self._auditoria_repo.registrar(LogAuditoria(
            id_log=None, id_usuario=usuario.id_usuario, tipo_operacion="CREACION",
            entidad_afectada="reporte_generado", id_entidad_afectada=None,
            descripcion_registro=f"Reporte: {tipo_reporte} ({formato})",
        ))
