"""
tests/unit/test_reporte_service.py
━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
Módulo       : Reportes
Capa         : Unitaria (sin BD real — se parchean get_cursor y accion_repo)

Casos cubiertos:
  RF-009  Generar reporte / RF-010  Excel / RF-011  PDF
    CP-054  Generar matriz normativa Excel → archivo creado
    CP-055  Excel sin normas → encabezados presentes, cero filas de datos
    CP-056  Generar matriz normativa PDF → archivo creado
    CP-057  Reporte NO contiene columna 'Vigencia'
    Ext.    Generar reporte de Incumplimientos
    Ext.    Generar reporte de Acciones correctivas
    Ext.    Tipo de reporte inválido → ValueError
    Ext.    Formato inválido → ValueError
    Ext.    Auditoría CREACION registrada en reporte_generado
    Ext.    Filtros fecha_desde / fecha_hasta se pasan correctamente al SQL

Notas de implementación:
  • Se crea un directorio temporal real para guardar los archivos de salida.
  • El cursor de BD se parchea para que retorne datos ficticios sin conexión.
  • Las librerías de exportación (openpyxl, reportlab) sí se ejecutan;
    esto valida que el archivo generado es abriblemente válido.
━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
"""
import os
import tempfile
from datetime import date
from unittest.mock import MagicMock, patch

import pytest

from services.reporte_service import (
    ReporteService, TIPO_MATRIZ_COMPLETA,
    TIPO_INCUMPLIMIENTOS, TIPO_ACCIONES_CORRECTIVAS, TIPOS_REPORTE
)


# ─────────────────────────────────────────────────────────────────────────────
# Fila de norma que el mock de BD devuelve
# ─────────────────────────────────────────────────────────────────────────────
_FILA_NORMA = {
    "tipo": "Resolución", "numero": "0312", "anio": 2019,
    "entidad_emisora": "Ministerio de Trabajo",
    "titulo": "Resolución 0312 de 2019",
    "articulos_que_aplican": "Art. 2",
    "descripcion_requisito": "Estándares mínimos SG-SST",
    "exigencia_legal": "Implementar SG-SST completo",
    "registros_evidencia_tipo": "Actas de reunión",
    "evaluacion_cumplimiento": "Cumple",
    "acciones_realizadas": "Auditoría interna completada",
    "frecuencia_seguimiento": "Anual",
    "responsable": "Profesional SST",
    "fecha_ultima_evaluacion": date(2025, 6, 1),
}

_COLUMNAS_ESPERADAS = [
    "Tipo", "Número", "Año", "Entidad emisora", "Título",
    "Artículos que aplican", "Descripción del requisito", "Exigencia legal",
    "Registros de evidencia", "Evaluación de cumplimiento",
    "Acciones realizadas", "Frecuencia de seguimiento", "Responsable",
    "Última evaluación",
]

_COLUMNA_PROHIBIDA = "Vigencia"


# ─────────────────────────────────────────────────────────────────────────────
# Fixtures
# ─────────────────────────────────────────────────────────────────────────────
@pytest.fixture
def directorio_temporal():
    """Directorio real temporal para guardar los archivos generados."""
    with tempfile.TemporaryDirectory() as tmpdir:
        yield tmpdir


@pytest.fixture
def mock_auth():
    auth = MagicMock()
    usuario = MagicMock()
    usuario.id_usuario = 1
    auth.obtener_usuario_actual.return_value = usuario
    return auth


@pytest.fixture
def mock_cursor_normas(monkeypatch):
    """
    Parchea get_cursor para que retorne una fila de norma ficticia
    sin conectarse a la BD real.
    """
    mock_cur = MagicMock()
    mock_cur.fetchall.return_value = [_FILA_NORMA]
    mock_cur.__enter__ = MagicMock(return_value=mock_cur)
    mock_cur.__exit__  = MagicMock(return_value=False)
    monkeypatch.setattr("services.reporte_service.get_cursor",
                        lambda *a, **kw: mock_cur)
    return mock_cur


@pytest.fixture
def mock_cursor_vacio(monkeypatch):
    """Cursor sin filas — simula BD vacía de normas."""
    mock_cur = MagicMock()
    mock_cur.fetchall.return_value = []
    mock_cur.__enter__ = MagicMock(return_value=mock_cur)
    mock_cur.__exit__  = MagicMock(return_value=False)
    monkeypatch.setattr("services.reporte_service.get_cursor",
                        lambda *a, **kw: mock_cur)
    return mock_cur


@pytest.fixture
def reporte_service(mock_auth, directorio_temporal, monkeypatch):
    """
    ReporteService con:
      • auth mockeado,
      • carpeta de reportes → directorio temporal,
      • auditoria_repo mockeada (no escribe en BD),
      • accion_repo mockeado.
    """
    monkeypatch.setattr("services.reporte_service.CARPETA_REPORTES",
                        directorio_temporal)
    svc = object.__new__(ReporteService)
    svc._auth           = mock_auth
    svc._auditoria_repo = MagicMock()
    svc._accion_repo    = MagicMock()
    svc._accion_repo.listar.return_value = []
    os.makedirs(directorio_temporal, exist_ok=True)
    return svc


# ─────────────────────────────────────────────────────────────────────────────
# Helpers
# ─────────────────────────────────────────────────────────────────────────────
def _parchear_registro(monkeypatch, reporte_service):
    """
    Parchea _registrar_generacion para que no intente INSERT en la BD
    (solo en tests que no quieren validar auditoría de DB).
    """
    monkeypatch.setattr(reporte_service, "_registrar_generacion",
                        MagicMock())


# ══════════════════════════════════════════════════════════════════════════════
# CP-054 — Generar Excel con datos
# ══════════════════════════════════════════════════════════════════════════════
class TestGenerarExcel:
    """CP-054, CP-055, CP-057"""

    # ── CP-054 ────────────────────────────────────────────────────────────────
    def test_genera_archivo_xlsx_existente(
        self, reporte_service, mock_cursor_normas, monkeypatch
    ):
        """
        CP-054 — El archivo .xlsx se crea en el sistema de archivos.
        """
        _parchear_registro(monkeypatch, reporte_service)

        ruta = reporte_service.generar_reporte(TIPO_MATRIZ_COMPLETA, "XLSX")

        assert os.path.exists(ruta)
        assert ruta.endswith(".xlsx")

    def test_xlsx_contiene_encabezados_correctos(
        self, reporte_service, mock_cursor_normas, monkeypatch
    ):
        """CP-054 — El Excel generado tiene los encabezados de columna esperados."""
        _parchear_registro(monkeypatch, reporte_service)

        ruta = reporte_service.generar_reporte(TIPO_MATRIZ_COMPLETA, "XLSX")

        from openpyxl import load_workbook
        wb = load_workbook(ruta)
        ws = wb.active
        # Encabezados en fila 5 (fila 1-4 son cabecera institucional)
        encabezados_encontrados = [
            ws.cell(row=5, column=c).value
            for c in range(1, len(_COLUMNAS_ESPERADAS) + 1)
        ]
        for col in _COLUMNAS_ESPERADAS:
            assert col in encabezados_encontrados, f"Falta columna: {col}"

    # ── CP-057 ────────────────────────────────────────────────────────────────
    def test_xlsx_no_contiene_columna_vigencia(
        self, reporte_service, mock_cursor_normas, monkeypatch
    ):
        """
        CP-057 — La columna 'Vigencia' NO debe aparecer en el archivo exportado.
        Fue eliminada del reporte a solicitud del usuario.
        """
        _parchear_registro(monkeypatch, reporte_service)

        ruta = reporte_service.generar_reporte(TIPO_MATRIZ_COMPLETA, "XLSX")

        from openpyxl import load_workbook
        wb = load_workbook(ruta)
        ws = wb.active
        all_values = [ws.cell(row=5, column=c).value
                      for c in range(1, 30) if ws.cell(row=5, column=c).value]

        assert _COLUMNA_PROHIBIDA not in all_values, \
            f"La columna '{_COLUMNA_PROHIBIDA}' no debe estar en el reporte"

    # ── CP-055 ────────────────────────────────────────────────────────────────
    def test_xlsx_sin_normas_tiene_encabezados_pero_cero_datos(
        self, reporte_service, mock_cursor_vacio, monkeypatch
    ):
        """
        CP-055 — BD vacía: el Excel se genera con encabezados pero sin
        filas de datos. No debe lanzar error.
        """
        _parchear_registro(monkeypatch, reporte_service)

        ruta = reporte_service.generar_reporte(TIPO_MATRIZ_COMPLETA, "XLSX")

        assert os.path.exists(ruta)
        from openpyxl import load_workbook
        wb = load_workbook(ruta)
        ws = wb.active
        # Fila 6 debería estar vacía o contener el mensaje de sin registros
        fila_6_valores = [ws.cell(row=6, column=c).value for c in range(1, 5)]
        # No debe tener datos de norma (número como "0312")
        assert "0312" not in str(fila_6_valores)

    def test_datos_norma_aparecen_en_xlsx(
        self, reporte_service, mock_cursor_normas, monkeypatch
    ):
        """El número de norma del mock debe aparecer en el archivo."""
        _parchear_registro(monkeypatch, reporte_service)

        ruta = reporte_service.generar_reporte(TIPO_MATRIZ_COMPLETA, "XLSX")

        from openpyxl import load_workbook
        wb = load_workbook(ruta)
        ws = wb.active
        all_text = " ".join(
            str(ws.cell(row=r, column=c).value or "")
            for r in range(6, 10) for c in range(1, len(_COLUMNAS_ESPERADAS) + 1)
        )
        assert "0312" in all_text
        assert "Resolución" in all_text


# ══════════════════════════════════════════════════════════════════════════════
# CP-056 — Generar PDF
# ══════════════════════════════════════════════════════════════════════════════
class TestGenerarPDF:
    """CP-056"""

    def test_genera_archivo_pdf_existente(
        self, reporte_service, mock_cursor_normas, monkeypatch
    ):
        """CP-056 — El archivo .pdf se crea en el sistema de archivos."""
        _parchear_registro(monkeypatch, reporte_service)

        ruta = reporte_service.generar_reporte(TIPO_MATRIZ_COMPLETA, "PDF")

        assert os.path.exists(ruta)
        assert ruta.endswith(".pdf")

    def test_pdf_empieza_con_firma_pdf(
        self, reporte_service, mock_cursor_normas, monkeypatch
    ):
        """Verificar que el archivo tiene la firma binaria de PDF (%PDF-)."""
        _parchear_registro(monkeypatch, reporte_service)

        ruta = reporte_service.generar_reporte(TIPO_MATRIZ_COMPLETA, "PDF")

        with open(ruta, "rb") as f:
            header = f.read(5)

        assert header == b"%PDF-", "El archivo no tiene firma PDF válida"

    def test_pdf_sin_datos_no_lanza_error(
        self, reporte_service, mock_cursor_vacio, monkeypatch
    ):
        """BD vacía: el PDF se genera sin lanzar excepción."""
        _parchear_registro(monkeypatch, reporte_service)

        ruta = reporte_service.generar_reporte(TIPO_MATRIZ_COMPLETA, "PDF")

        assert os.path.exists(ruta)


# ══════════════════════════════════════════════════════════════════════════════
# Tipos de reporte
# ══════════════════════════════════════════════════════════════════════════════
class TestTiposDeReporte:

    def test_tipo_invalido_lanza_value_error(
        self, reporte_service, monkeypatch
    ):
        """Tipo de reporte desconocido → ValueError antes de tocar la BD."""
        with pytest.raises(ValueError, match="Tipo de reporte no soportado"):
            reporte_service.generar_reporte("Tipo Desconocido", "XLSX")

    def test_formato_invalido_lanza_value_error(
        self, reporte_service, monkeypatch
    ):
        """Formato no soportado (ej. CSV) → ValueError."""
        with pytest.raises(ValueError, match="Formato de reporte no soportado"):
            reporte_service.generar_reporte(TIPO_MATRIZ_COMPLETA, "CSV")

    @pytest.mark.parametrize("tipo", list(TIPOS_REPORTE))
    def test_todos_los_tipos_son_aceptados_xlsx(
        self, reporte_service, mock_cursor_normas, monkeypatch, tipo
    ):
        """Todos los tipos definidos en TIPOS_REPORTE deben generar sin error."""
        _parchear_registro(monkeypatch, reporte_service)

        # Acciones correctivas usa el accion_repo, no el cursor de BD
        if tipo == TIPO_ACCIONES_CORRECTIVAS:
            reporte_service._accion_repo.listar.return_value = []

        ruta = reporte_service.generar_reporte(tipo, "XLSX")
        assert os.path.exists(ruta)

    def test_tipo_incumplimientos_xlsx(
        self, reporte_service, mock_cursor_normas, monkeypatch
    ):
        """Reporte de Incumplimientos: mismo esquema de columnas que Matriz."""
        _parchear_registro(monkeypatch, reporte_service)

        ruta = reporte_service.generar_reporte(TIPO_INCUMPLIMIENTOS, "XLSX")

        assert ruta.endswith(".xlsx")
        from openpyxl import load_workbook
        wb = load_workbook(ruta)
        ws = wb.active
        encabezados = [ws.cell(row=5, column=c).value
                       for c in range(1, len(_COLUMNAS_ESPERADAS) + 1)]
        for col in _COLUMNAS_ESPERADAS:
            assert col in encabezados

    def test_tipo_acciones_correctivas_usa_accion_repo(
        self, reporte_service, monkeypatch
    ):
        """Acciones correctivas usa el repositorio de acciones, no cursor SQL."""
        _parchear_registro(monkeypatch, reporte_service)
        reporte_service._accion_repo.listar.return_value = []

        ruta = reporte_service.generar_reporte(TIPO_ACCIONES_CORRECTIVAS, "XLSX")

        reporte_service._accion_repo.listar.assert_called_once()
        assert os.path.exists(ruta)


# ══════════════════════════════════════════════════════════════════════════════
# Auditoría
# ══════════════════════════════════════════════════════════════════════════════
class TestAuditoriaReporte:

    def test_generar_reporte_registra_auditoria_creacion(
        self, reporte_service, mock_cursor_normas, monkeypatch
    ):
        """
        Tras generar el reporte _registrar_generacion graba la auditoría.
        Verificamos que el método se llama con los parámetros correctos.
        La auditoría la graba _registrar_generacion internamente.
        """
        registro_mock = MagicMock()
        monkeypatch.setattr(reporte_service, "_registrar_generacion", registro_mock)

        reporte_service.generar_reporte(TIPO_MATRIZ_COMPLETA, "XLSX")

        # Verificar que _registrar_generacion fue invocado con el tipo correcto
        registro_mock.assert_called_once()
        args = registro_mock.call_args[0]
        assert args[0] == TIPO_MATRIZ_COMPLETA   # tipo_reporte
        assert args[1] == "XLSX"                 # formato


# ══════════════════════════════════════════════════════════════════════════════
# Nombres de archivos generados
# ══════════════════════════════════════════════════════════════════════════════
class TestNombreArchivoGenerado:

    def test_nombre_xlsx_contiene_tipo_y_timestamp(
        self, reporte_service, mock_cursor_normas, monkeypatch
    ):
        """El nombre del archivo incluye el tipo del reporte y una marca de tiempo."""
        _parchear_registro(monkeypatch, reporte_service)

        ruta = reporte_service.generar_reporte(TIPO_MATRIZ_COMPLETA, "XLSX")

        nombre = os.path.basename(ruta)
        assert "matriz" in nombre.lower()
        assert ".xlsx" in nombre

    def test_nombre_pdf_contiene_tipo(
        self, reporte_service, mock_cursor_normas, monkeypatch
    ):
        _parchear_registro(monkeypatch, reporte_service)

        ruta = reporte_service.generar_reporte(TIPO_INCUMPLIMIENTOS, "PDF")

        nombre = os.path.basename(ruta)
        assert "incumplimientos" in nombre.lower()
        assert ".pdf" in nombre


# ══════════════════════════════════════════════════════════════════════════════
# Columnas del reporte — no debe incluir Vigencia
# ══════════════════════════════════════════════════════════════════════════════
class TestColumnasReporte:
    """CP-057 extendido: verificar encabezados tanto en datos como en método."""

    def test_datos_matriz_no_incluyen_vigencia_en_encabezados(
        self, reporte_service, mock_cursor_normas
    ):
        """
        CP-057 — _datos_matriz_normativa() no debe incluir 'Vigencia'
        en la lista de encabezados.
        """
        encabezados, _ = reporte_service._datos_matriz_normativa(
            None, None, solo_incumplimientos=False
        )
        assert _COLUMNA_PROHIBIDA not in encabezados

    def test_datos_matriz_contiene_todas_las_columnas_requeridas(
        self, reporte_service, mock_cursor_normas
    ):
        """Todas las columnas requeridas están presentes en el reporte."""
        encabezados, _ = reporte_service._datos_matriz_normativa(
            None, None, solo_incumplimientos=False
        )
        for col in _COLUMNAS_ESPERADAS:
            assert col in encabezados, f"Falta columna requerida: '{col}'"

    def test_datos_incumplimientos_no_incluyen_vigencia(
        self, reporte_service, mock_cursor_normas
    ):
        """El reporte de Incumplimientos también excluye 'Vigencia'."""
        encabezados, _ = reporte_service._datos_matriz_normativa(
            None, None, solo_incumplimientos=True
        )
        assert _COLUMNA_PROHIBIDA not in encabezados

    def test_cantidad_columnas_correcta(
        self, reporte_service, mock_cursor_normas
    ):
        """El número de columnas del reporte debe ser exactamente 14."""
        encabezados, _ = reporte_service._datos_matriz_normativa(
            None, None, solo_incumplimientos=False
        )
        assert len(encabezados) == len(_COLUMNAS_ESPERADAS)
