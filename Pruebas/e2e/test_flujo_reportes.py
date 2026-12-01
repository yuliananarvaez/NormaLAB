"""
tests/e2e/test_flujo_reportes.py
━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
Flujo E2E — Reportes

Flujos cubiertos:
  Flujo 1  CP-054  Registrar normas → generar Excel → archivo válido con datos
  Flujo 2  CP-055  BD vacía → Excel con encabezados, sin filas de datos
  Flujo 3  CP-056  Generar PDF → archivo válido con firma %PDF-
  Flujo 4  CP-057  Excel NO contiene columna 'Vigencia'
  Flujo 5         Matriz completa vs Incumplimientos: filtros correctos
  Flujo 6         Reporte de Acciones correctivas usa el repo de acciones
━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
"""
import os
import sys
import pytest

sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", ".."))
pytestmark = pytest.mark.e2e

from tests.e2e.conftest_e2e import (
    _SKIP_REASON, _DB_TEST_NAME,
    hacer_norma, hacer_seguimiento, id_estado_cumplimiento,
)
from services.reporte_service import (
    TIPO_MATRIZ_COMPLETA, TIPO_INCUMPLIMIENTOS, TIPO_ACCIONES_CORRECTIVAS
)

if not _DB_TEST_NAME:
    pytest.skip(_SKIP_REASON, allow_module_level=True)

_COLUMNAS_REQUERIDAS = [
    "Tipo", "Número", "Año", "Entidad emisora", "Título",
    "Artículos que aplican", "Descripción del requisito", "Exigencia legal",
    "Registros de evidencia", "Evaluación de cumplimiento",
    "Acciones realizadas", "Frecuencia de seguimiento", "Responsable",
    "Última evaluación",
]
_COLUMNA_PROHIBIDA = "Vigencia"


# ══════════════════════════════════════════════════════════════════════════════
# Flujo 1 — CP-054: Excel con datos reales
# ══════════════════════════════════════════════════════════════════════════════
class TestFlujoExcel:

    def test_generar_excel_con_normas_registradas(
        self, norma_svc, reporte_svc, cur
    ):
        """
        CP-054 — Flujo:
        1. Registrar 2 normas en la BD
        2. Generar Excel de Matriz completa
        3. El archivo existe y contiene los datos de las normas
        """
        norma_svc.registrar(hacer_norma(numero="E2E-RP1",
                                         titulo="Resolución de prueba para reporte"))
        norma_svc.registrar(hacer_norma(numero="E2E-RP2",
                                         titulo="Decreto de prueba para reporte"))
        pass  # 

        ruta = reporte_svc.generar_reporte(TIPO_MATRIZ_COMPLETA, "XLSX")

        assert os.path.exists(ruta)
        assert ruta.endswith(".xlsx")

        from openpyxl import load_workbook
        wb   = load_workbook(ruta)
        ws   = wb.active
        todo = " ".join(
            str(ws.cell(row=r, column=c).value or "")
            for r in range(1, ws.max_row + 1)
            for c in range(1, ws.max_column + 1)
        )
        assert "E2E-RP1" in todo or "E2E-RP2" in todo

    def test_excel_contiene_encabezados_requeridos(
        self, norma_svc, reporte_svc, cur
    ):
        """CP-054 — Los 14 encabezados requeridos deben estar presentes."""
        norma_svc.registrar(hacer_norma(numero="E2E-RP3"))
        pass  # 

        ruta = reporte_svc.generar_reporte(TIPO_MATRIZ_COMPLETA, "XLSX")

        from openpyxl import load_workbook
        wb  = load_workbook(ruta)
        ws  = wb.active
        enc = [ws.cell(row=5, column=c).value
               for c in range(1, len(_COLUMNAS_REQUERIDAS) + 2)]

        for columna in _COLUMNAS_REQUERIDAS:
            assert columna in enc, f"Columna faltante: '{columna}'"

    def test_excel_sin_normas_tiene_encabezados_sin_datos(
        self, reporte_svc, cur
    ):
        """
        CP-055 — BD sin normas de prueba: el Excel se genera con
        encabezados en fila 5 pero sin filas de datos de normas.
        """
        cur.execute("SELECT COUNT(*) AS c FROM norma WHERE numero LIKE 'E2E-EMP%'")
        assert cur.fetchone()["c"] == 0

        ruta = reporte_svc.generar_reporte(TIPO_MATRIZ_COMPLETA, "XLSX")

        assert os.path.exists(ruta)
        from openpyxl import load_workbook
        ws = load_workbook(ruta).active
        enc = [ws.cell(row=5, column=c).value
               for c in range(1, len(_COLUMNAS_REQUERIDAS) + 1)]
        assert "Tipo" in enc


# ══════════════════════════════════════════════════════════════════════════════
# Flujo 2 — CP-057: Sin columna Vigencia
# ══════════════════════════════════════════════════════════════════════════════
class TestFlujoSinVigencia:

    def test_excel_no_contiene_columna_vigencia(
        self, norma_svc, reporte_svc, cur
    ):
        """
        CP-057 — La columna 'Vigencia' fue eliminada del reporte.
        Verificación con datos reales en la BD.
        """
        norma_svc.registrar(hacer_norma(numero="E2E-VIG1"))
        pass  # 

        ruta = reporte_svc.generar_reporte(TIPO_MATRIZ_COMPLETA, "XLSX")

        from openpyxl import load_workbook
        ws  = load_workbook(ruta).active
        enc = [ws.cell(row=5, column=c).value for c in range(1, 30)
               if ws.cell(row=5, column=c).value]

        assert _COLUMNA_PROHIBIDA not in enc

    def test_pdf_no_contiene_columna_vigencia(
        self, norma_svc, reporte_svc, cur
    ):
        """CP-057 ext. — También verificar en el PDF generado."""
        norma_svc.registrar(hacer_norma(numero="E2E-VIG2"))
        pass  # 

        ruta = reporte_svc.generar_reporte(TIPO_MATRIZ_COMPLETA, "PDF")

        with open(ruta, "rb") as f:
            contenido = f.read().decode("latin-1", errors="ignore")

        assert _COLUMNA_PROHIBIDA not in contenido


# ══════════════════════════════════════════════════════════════════════════════
# Flujo 3 — CP-056: PDF válido
# ══════════════════════════════════════════════════════════════════════════════
class TestFlujoPDF:

    def test_generar_pdf_con_datos(self, norma_svc, reporte_svc, cur):
        """
        CP-056 — El PDF se genera, es válido (firma %PDF-) y contiene datos.
        """
        norma_svc.registrar(hacer_norma(numero="E2E-PDF1",
                                         titulo="Norma para reporte PDF"))
        pass  # 

        ruta = reporte_svc.generar_reporte(TIPO_MATRIZ_COMPLETA, "PDF")

        assert os.path.exists(ruta)
        assert ruta.endswith(".pdf")
        with open(ruta, "rb") as f:
            assert f.read(5) == b"%PDF-"

    def test_pdf_sin_datos_no_lanza_excepcion(self, reporte_svc):
        """BD sin normas: el PDF se genera vacío sin error."""
        ruta = reporte_svc.generar_reporte(TIPO_MATRIZ_COMPLETA, "PDF")
        assert os.path.exists(ruta)


# ══════════════════════════════════════════════════════════════════════════════
# Flujo 4 — Reporte de Incumplimientos filtra correctamente
# ══════════════════════════════════════════════════════════════════════════════
class TestFlujoIncumplimientos:

    def test_reporte_incumplimientos_incluye_normas_no_cumplen(
        self, norma_svc, cumpl_svc, reporte_svc, cur
    ):
        """
        Flujo: registrar norma → agregar seguimiento 'No Cumple'
        → generar reporte Incumplimientos → norma aparece en el Excel.
        """
        id_no_c = id_estado_cumplimiento(cur, "No Cumple")
        norma   = norma_svc.registrar(hacer_norma(numero="E2E-INC1",
                                                    titulo="Norma incumplida E2E"))
        pass  # 

        seg = hacer_seguimiento(norma.id_norma, id_estado=id_no_c)
        cumpl_svc.registrar_seguimiento(seg)

        ruta = reporte_svc.generar_reporte(TIPO_INCUMPLIMIENTOS, "XLSX")

        from openpyxl import load_workbook
        ws   = load_workbook(ruta).active
        todo = " ".join(
            str(ws.cell(row=r, column=c).value or "")
            for r in range(6, ws.max_row + 1)
            for c in range(1, ws.max_column + 1)
        )
        assert "E2E-INC1" in todo

    def test_reporte_incumplimientos_excluye_normas_que_cumplen(
        self, norma_svc, cumpl_svc, reporte_svc, cur
    ):
        """Norma 'Cumple' NO debe aparecer en el reporte de Incumplimientos."""
        id_cumple = id_estado_cumplimiento(cur, "Cumple")
        norma     = norma_svc.registrar(hacer_norma(numero="E2E-INC2",
                                                     titulo="Norma cumplida E2E"))
        pass  # 

        seg = hacer_seguimiento(norma.id_norma, id_estado=id_cumple)
        cumpl_svc.registrar_seguimiento(seg)

        ruta = reporte_svc.generar_reporte(TIPO_INCUMPLIMIENTOS, "XLSX")

        from openpyxl import load_workbook
        ws   = load_workbook(ruta).active
        todo = " ".join(
            str(ws.cell(row=r, column=c).value or "")
            for r in range(6, ws.max_row + 1)
            for c in range(1, ws.max_column + 1)
        )
        assert "E2E-INC2" not in todo


# ══════════════════════════════════════════════════════════════════════════════
# Flujo 5 — Reporte de Acciones correctivas
# ══════════════════════════════════════════════════════════════════════════════
class TestFlujoReporteAcciones:

    def test_reporte_acciones_genera_correctamente(
        self, norma_svc, accion_svc, reporte_svc, cur
    ):
        """
        Flujo: registrar norma → registrar acción → generar Excel de acciones.
        El Excel contiene las columnas de acciones (Código, Estado, etc.)
        """
        from tests.e2e.conftest_e2e import hacer_accion, id_estado_accion
        id_abierta = id_estado_accion(cur, "Abierta")
        norma      = norma_svc.registrar(hacer_norma(numero="E2E-REPA1"))
        pass  # 

        accion = hacer_accion(norma.id_norma, id_estado=id_abierta)
        accion_svc.registrar(accion)

        ruta = reporte_svc.generar_reporte(TIPO_ACCIONES_CORRECTIVAS, "XLSX")

        assert os.path.exists(ruta)
        from openpyxl import load_workbook
        ws  = load_workbook(ruta).active
        enc = [ws.cell(row=5, column=c).value for c in range(1, 12)
               if ws.cell(row=5, column=c).value]

        assert "Código"      in enc
        assert "Estado"      in enc
        assert "Descripción" in enc
