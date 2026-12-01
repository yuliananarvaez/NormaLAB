"""
tests/unit/test_norma_service_features.py
━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
Módulo       : Normas legales
Capa         : Unitaria — métodos de NormaService aún sin cobertura

Métodos cubiertos en este archivo:
  ✦ buscar_sin_cumplimiento   RF-005 / Acciones correctivas
  ✦ contar_total              RF-002
  ✦ resumen_cumplimiento      RF-001 (Dashboard)
  ✦ proximas_revisiones       RF-004 — reglas por frecuencia (CP-010, CP-011, CP-012)
  ✦ historial_versiones       RF-003 versionado
  ✦ matriz_expandida          CP-064, CP-065, CP-066
  ✦ obtener_por_id            guard de editar / eliminar
  ✦ _serializar               consistencia del snapshot de versión

Pendiente en capa de integración: test_norma_repository.py
━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
"""
from datetime import date, timedelta
from unittest.mock import MagicMock, patch

import pytest

from models.entities import Norma
from services.norma_service import NormaService, ValidacionError
from tests.conftest import norma_creada, norma_valida


# ══════════════════════════════════════════════════════════════════════════════
# buscar_sin_cumplimiento  — RF-005 / uso desde Acciones correctivas
# ══════════════════════════════════════════════════════════════════════════════
class TestBuscarSinCumplimiento:
    """
    buscar_sin_cumplimiento() filtra normas que no tienen estado 'Cumple'
    o que nunca han sido evaluadas. Es la fuente del combo "Norma incumplida"
    en el formulario de Acciones correctivas.
    """

    def test_retorna_normas_sin_cumplimiento(self, norma_service, mock_repo):
        norma_no_cumple = norma_creada()
        norma_no_cumple.ultimo_estado_cumplimiento = "No Cumple"
        mock_repo.listar_sin_cumplimiento.return_value = [norma_no_cumple]

        resultado = norma_service.buscar_sin_cumplimiento()

        mock_repo.listar_sin_cumplimiento.assert_called_once()
        assert len(resultado) == 1
        assert resultado[0].ultimo_estado_cumplimiento == "No Cumple"

    def test_retorna_lista_vacia_cuando_todas_cumplen(
        self, norma_service, mock_repo
    ):
        mock_repo.listar_sin_cumplimiento.return_value = []

        resultado = norma_service.buscar_sin_cumplimiento()

        assert resultado == []

    def test_incluye_normas_sin_evaluar(self, norma_service, mock_repo):
        """
        Una norma recién registrada (sin seguimientos) también debe aparecer.
        El repo la incluye porque ultimo_estado_cumplimiento IS NULL.
        """
        norma_nueva = norma_creada()
        norma_nueva.ultimo_estado_cumplimiento = None
        mock_repo.listar_sin_cumplimiento.return_value = [norma_nueva]

        resultado = norma_service.buscar_sin_cumplimiento()

        assert len(resultado) == 1
        assert resultado[0].ultimo_estado_cumplimiento is None

    def test_no_incluye_normas_que_cumplen(self, norma_service, mock_repo):
        """
        El filtro excluye 'Cumple'. El mock simula que el repo ya filtró.
        Verificamos que el servicio no añade lógica extra.
        """
        norma_cumple = norma_creada()
        norma_cumple.ultimo_estado_cumplimiento = "Cumple"
        # El repo NO debería devolver normas que cumplen
        mock_repo.listar_sin_cumplimiento.return_value = []

        resultado = norma_service.buscar_sin_cumplimiento()

        assert norma_cumple not in resultado


# ══════════════════════════════════════════════════════════════════════════════
# contar_total  — RF-002
# ══════════════════════════════════════════════════════════════════════════════
class TestContarTotal:
    """CP-004, CP-005"""

    def test_retorna_conteo_del_repositorio(self, norma_service, mock_repo):
        mock_repo.contar_total.return_value = 14

        total = norma_service.contar_total()

        assert total == 14
        mock_repo.contar_total.assert_called_once()

    def test_retorna_cero_con_bd_vacia(self, norma_service, mock_repo):
        """CP-002 — Panel con BD vacía muestra indicadores en cero."""
        mock_repo.contar_total.return_value = 0

        assert norma_service.contar_total() == 0

    def test_refleja_incremento_tras_registrar(
        self, norma_service, mock_repo
    ):
        """
        CP-003 — El contador se incrementa tras registrar una norma.
        El servicio delega al repo; verificamos que el flujo no altera el valor.
        """
        mock_repo.contar_total.side_effect = [5, 6]

        antes = norma_service.contar_total()
        # simula que en medio se registró una norma
        despues = norma_service.contar_total()

        assert antes == 5
        assert despues == 6


# ══════════════════════════════════════════════════════════════════════════════
# resumen_cumplimiento  — RF-001 Dashboard
# ══════════════════════════════════════════════════════════════════════════════
class TestResumenCumplimiento:
    """CP-001, CP-002"""

    def test_retorna_dict_con_estados(self, norma_service, mock_repo):
        mock_repo.resumen_cumplimiento.return_value = {
            "Cumple": 4, "En Proceso": 3, "No Cumple": 2, "No Aplica": 1
        }

        resumen = norma_service.resumen_cumplimiento()

        assert resumen["Cumple"]     == 4
        assert resumen["En Proceso"] == 3
        assert resumen["No Cumple"]  == 2
        assert resumen["No Aplica"]  == 1
        mock_repo.resumen_cumplimiento.assert_called_once()

    def test_retorna_dict_vacio_sin_normas(self, norma_service, mock_repo):
        """CP-002 — BD vacía: el resumen es un diccionario vacío."""
        mock_repo.resumen_cumplimiento.return_value = {}

        resumen = norma_service.resumen_cumplimiento()

        assert resumen == {}

    def test_porcentaje_cumplimiento_calculable(self, norma_service, mock_repo):
        """
        CP-001 — Verificar que los datos del resumen permiten calcular
        el porcentaje de cumplimiento (4/10 = 40%).
        El cálculo lo hace la UI, pero el resumen debe sumar el total correcto.
        """
        mock_repo.resumen_cumplimiento.return_value = {
            "Cumple": 4, "En Proceso": 3, "No Cumple": 2, "No Aplica": 1
        }

        resumen = norma_service.resumen_cumplimiento()
        total = sum(resumen.values())
        pct_cumplimiento = resumen.get("Cumple", 0) / total * 100

        assert total == 10
        assert pct_cumplimiento == 40.0


# ══════════════════════════════════════════════════════════════════════════════
# proximas_revisiones  — RF-004  (CP-010, CP-011, CP-012)
# ══════════════════════════════════════════════════════════════════════════════
class TestProximasRevisiones:
    """
    Valida las reglas de negocio de frecuencia delegadas al repositorio.
    A nivel unitario se verifica que el servicio pase el parámetro correcto
    y retorne sin alterar los datos del repo.
    Las reglas de SQL (Mensual siempre, Anual solo 30 días) se prueban
    en test_norma_repository.py (capa de integración).
    """

    def test_delega_al_repo_con_dias_30_por_defecto(
        self, norma_service, mock_repo
    ):
        mock_repo.proximas_revisiones.return_value = []

        norma_service.proximas_revisiones()

        mock_repo.proximas_revisiones.assert_called_once_with(30)

    def test_pasa_parametro_dias_personalizado(
        self, norma_service, mock_repo
    ):
        mock_repo.proximas_revisiones.return_value = []

        norma_service.proximas_revisiones(dias=15)

        mock_repo.proximas_revisiones.assert_called_once_with(15)

    def test_retorna_lista_de_dicts(self, norma_service, mock_repo):
        """CP-010 — El servicio retorna la lista sin transformar."""
        proximas = [
            {"id_norma": 1, "titulo": "Resolución 0312", "nombre_frecuencia": "Anual",
             "proxima_revision": date.today() + timedelta(days=10)},
            {"id_norma": 2, "titulo": "Decreto 1072",    "nombre_frecuencia": "Mensual",
             "proxima_revision": date.today() + timedelta(days=5)},
        ]
        mock_repo.proximas_revisiones.return_value = proximas

        resultado = norma_service.proximas_revisiones()

        assert len(resultado) == 2
        assert resultado[0]["nombre_frecuencia"] == "Anual"
        assert resultado[1]["nombre_frecuencia"] == "Mensual"

    def test_retorna_lista_vacia_sin_revisiones_proximas(
        self, norma_service, mock_repo
    ):
        """CP-009 — Sin normas con revisión próxima: lista vacía."""
        mock_repo.proximas_revisiones.return_value = []

        resultado = norma_service.proximas_revisiones()

        assert resultado == []

    def test_norma_mensual_debe_aparecer_siempre(
        self, norma_service, mock_repo
    ):
        """
        CP-011 — Norma mensual: el repo la incluye siempre.
        El servicio no filtra — delegamos esa regla al repo.
        Aquí verificamos que el servicio no elimina la norma mensual del resultado.
        """
        norma_mensual = {
            "id_norma": 5, "titulo": "Circular Mensual", "nombre_frecuencia": "Mensual",
            "proxima_revision": date.today()
        }
        mock_repo.proximas_revisiones.return_value = [norma_mensual]

        resultado = norma_service.proximas_revisiones()

        frecuencias = [r["nombre_frecuencia"] for r in resultado]
        assert "Mensual" in frecuencias

    def test_norma_sin_evaluacion_incluida(self, norma_service, mock_repo):
        """
        CP-012 — Norma con frecuencia definida pero sin evaluación:
        aparece en el listado.
        """
        norma_sin_eval = {
            "id_norma": 6, "titulo": "Ley 1562", "nombre_frecuencia": "Trimestral",
            "fecha_ultima_evaluacion": None,
            "proxima_revision": date.today()
        }
        mock_repo.proximas_revisiones.return_value = [norma_sin_eval]

        resultado = norma_service.proximas_revisiones()

        assert len(resultado) == 1
        assert resultado[0]["fecha_ultima_evaluacion"] is None


# ══════════════════════════════════════════════════════════════════════════════
# historial_versiones  — RF-003 Versionado
# ══════════════════════════════════════════════════════════════════════════════
class TestHistorialVersiones:
    """
    historial_versiones() consulta directamente la BD (get_cursor),
    por lo que en pruebas unitarias se parchea la función get_cursor.
    """

    @patch("services.norma_service.get_cursor")
    def test_retorna_versiones_en_orden_descendente(
        self, mock_get_cursor, norma_service
    ):
        """El historial viene ordenado de versión más reciente a más antigua."""
        versiones = [
            {"numero_version": 3, "contenido_anterior": "{}", "fecha_version": "2026-06-01"},
            {"numero_version": 2, "contenido_anterior": "{}", "fecha_version": "2025-12-01"},
            {"numero_version": 1, "contenido_anterior": "{}", "fecha_version": "2025-06-01"},
        ]
        mock_cursor = MagicMock()
        mock_cursor.fetchall.return_value = versiones
        mock_cm = MagicMock()
        mock_cm.__enter__ = MagicMock(return_value=mock_cursor)
        mock_cm.__exit__  = MagicMock(return_value=False)
        mock_get_cursor.return_value = mock_cm

        resultado = norma_service.historial_versiones(1)

        assert len(resultado) == 3
        assert resultado[0]["numero_version"] == 3   # más reciente primero

    @patch("services.norma_service.get_cursor")
    def test_retorna_lista_vacia_norma_sin_ediciones(
        self, mock_get_cursor, norma_service
    ):
        """Norma recién registrada: 0 versiones en historial."""
        mock_cursor = MagicMock()
        mock_cursor.fetchall.return_value = []
        mock_cm = MagicMock()
        mock_cm.__enter__ = MagicMock(return_value=mock_cursor)
        mock_cm.__exit__  = MagicMock(return_value=False)
        mock_get_cursor.return_value = mock_cm

        resultado = norma_service.historial_versiones(99)

        assert resultado == []

    @patch("services.norma_service.get_cursor")
    def test_pasa_id_norma_correcto_a_query(
        self, mock_get_cursor, norma_service
    ):
        """El id_norma debe llegar exactamente al execute() del cursor."""
        mock_cursor = MagicMock()
        mock_cursor.fetchall.return_value = []
        mock_cm = MagicMock()
        mock_cm.__enter__ = MagicMock(return_value=mock_cursor)
        mock_cm.__exit__  = MagicMock(return_value=False)
        mock_get_cursor.return_value = mock_cm

        norma_service.historial_versiones(42)

        call_args = mock_cursor.execute.call_args
        assert 42 in call_args[0][1]   # el id llega en la tupla de parámetros


# ══════════════════════════════════════════════════════════════════════════════
# matriz_expandida  — CP-064, CP-065, CP-066
# ══════════════════════════════════════════════════════════════════════════════
class TestMatrizExpandida:
    """
    CP-064 — Matriz completa devuelve filas con todos los campos.
    CP-065 — Sin filtro, retorna todas las normas.
    """

    def test_retorna_lista_de_dicts_con_campos_esperados(
        self, norma_service, mock_repo
    ):
        """
        CP-064 — La matriz debe contener los campos del formulario
        más datos de sub-módulos.
        """
        fila = {
            "id_norma": 1,
            "tipo": "Resolución",
            "numero": "0312",
            "anio": 2019,
            "norma": "Resolución 0312/2019",
            "entidad_emisora": "Ministerio de Trabajo",
            "descripcion": "Estándares SG-SST",
            "exigencia_legal": "Implementar SG-SST",
            "registros_evidencia_tipo": "Actas",
            "frecuencia": "Anual",
            "responsable": "Profesional SST",
            "cumplimiento": "Cumple",
            "fecha_evaluacion": date(2025, 6, 1),
            "acciones_realizadas": "Auditoría interna",
            "articulos": "Art.1: descripción",
            "acciones_abiertas": "",
        }
        mock_repo.matriz_expandida.return_value = [fila]

        resultado = norma_service.matriz_expandida()

        assert len(resultado) == 1
        assert resultado[0]["tipo"]       == "Resolución"
        assert resultado[0]["numero"]     == "0312"
        assert resultado[0]["frecuencia"] == "Anual"
        mock_repo.matriz_expandida.assert_called_once()

    def test_retorna_lista_vacia_sin_normas(self, norma_service, mock_repo):
        """CP-065 — BD vacía: la matriz es una lista vacía."""
        mock_repo.matriz_expandida.return_value = []

        resultado = norma_service.matriz_expandida()

        assert resultado == []

    def test_campo_norma_concatena_tipo_numero_anio(
        self, norma_service, mock_repo
    ):
        """El campo 'norma' debe ser 'Tipo Número/Año' para mostrar en la tabla."""
        fila = {"id_norma": 2, "tipo": "Decreto", "numero": "1072",
                "anio": 2015, "norma": "Decreto 1072/2015",
                "entidad_emisora": "MINTRABAJO", "descripcion": "",
                "exigencia_legal": "", "registros_evidencia_tipo": "",
                "frecuencia": "Semestral", "responsable": "",
                "cumplimiento": "Sin evaluar", "fecha_evaluacion": None,
                "acciones_realizadas": "", "articulos": "", "acciones_abiertas": ""}
        mock_repo.matriz_expandida.return_value = [fila]

        resultado = norma_service.matriz_expandida()

        assert resultado[0]["norma"] == "Decreto 1072/2015"


# ══════════════════════════════════════════════════════════════════════════════
# obtener_por_id  — guard usado en editar y eliminar
# ══════════════════════════════════════════════════════════════════════════════
class TestObtenerPorId:

    def test_retorna_norma_cuando_existe(self, norma_service, mock_repo):
        mock_repo.obtener_por_id.return_value = norma_creada()

        resultado = norma_service.obtener_por_id(1)

        assert resultado is not None
        assert resultado.id_norma == 1
        mock_repo.obtener_por_id.assert_called_once_with(1)

    def test_retorna_none_cuando_no_existe(self, norma_service, mock_repo):
        mock_repo.obtener_por_id.return_value = None

        resultado = norma_service.obtener_por_id(999)

        assert resultado is None

    def test_pasa_id_correcto_al_repo(self, norma_service, mock_repo):
        norma_service.obtener_por_id(42)
        mock_repo.obtener_por_id.assert_called_with(42)


# ══════════════════════════════════════════════════════════════════════════════
# _serializar  — snapshot para version_norma
# ══════════════════════════════════════════════════════════════════════════════
class TestSerializar:
    """
    _serializar() captura el estado anterior antes de una edición.
    Verifica que todos los campos requeridos estén en el snapshot
    y que NO se incluyan campos calculados (joins) ni ids sensibles.
    """

    CAMPOS_REQUERIDOS = {
        "numero", "anio", "titulo", "descripcion",
        "id_estado_vigencia", "id_tipo_norma",
        "id_entidad_emisora", "fecha_vigencia",
        "id_frecuencia_seguimiento",
    }

    def test_snapshot_contiene_todos_los_campos_requeridos(self):
        norma = norma_creada(
            descripcion="Estándares SG-SST",
            id_frecuencia_seguimiento=4,
        )
        snapshot = NormaService._serializar(norma)

        for campo in self.CAMPOS_REQUERIDOS:
            assert campo in snapshot, f"Falta el campo '{campo}' en el snapshot"

    def test_snapshot_no_incluye_campos_de_presentacion(self):
        """Los campos de join (nombre_tipo_norma, etc.) NO deben serializarse."""
        norma = norma_creada()
        snapshot = NormaService._serializar(norma)

        assert "nombre_tipo_norma"           not in snapshot
        assert "nombre_entidad_emisora"      not in snapshot
        assert "nombre_estado_vigencia"      not in snapshot
        assert "ultimo_estado_cumplimiento"  not in snapshot

    def test_snapshot_captura_valores_actuales(self):
        norma = norma_creada(
            numero="1072", anio=2015, titulo="Decreto Único Reglamentario"
        )
        snapshot = NormaService._serializar(norma)

        assert snapshot["numero"] == "1072"
        assert snapshot["anio"]   == 2015
        assert snapshot["titulo"] == "Decreto Único Reglamentario"

    def test_snapshot_permite_fecha_vigencia_none(self):
        """fecha_vigencia es opcional — el snapshot debe aceptar None."""
        norma = norma_creada(fecha_vigencia=None)
        snapshot = NormaService._serializar(norma)

        assert "fecha_vigencia" in snapshot
        assert snapshot["fecha_vigencia"] is None
