"""
tests/integration/test_seguimiento_repository.py
━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
Módulo       : Seguimiento de cumplimiento
Capa         : Integración — SeguimientoRepository contra BD PostgreSQL real

Casos cubiertos:
  CP-026  Registrar seguimiento → INSERT retorna id y fecha_registro
  CP-028  Historial ordenado DESC por fecha_evaluacion, id_seguimiento
  Ext.    obtener_ultimo_por_norma retorna el MÁS RECIENTE (no el primero)
  Ext.    Múltiples seguimientos: el último estado es el que cuenta
  Ext.    eliminar() borra solo el seguimiento indicado
  Ext.    Campos acciones_realizadas y nombre_responsable persisten correctamente
━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
"""
import os
from datetime import date, timedelta

import psycopg2
import psycopg2.extras
import pytest

pytestmark = pytest.mark.integration

_SKIP_REASON = (
    "Pruebas de integración requieren BD PostgreSQL de prueba. "
    "Defina DB_TEST_NAME para habilitarlas."
)
_DB_TEST_NAME = os.getenv("DB_TEST_NAME", "")
if not _DB_TEST_NAME:
    pytest.skip(_SKIP_REASON, allow_module_level=True)

_DB_CONFIG = {
    "host":     os.getenv("DB_TEST_HOST", "localhost"),
    "port":     int(os.getenv("DB_TEST_PORT", "5432")),
    "dbname":   _DB_TEST_NAME,
    "user":     os.getenv("DB_TEST_USER", "normalab_user"),
    "password": os.getenv("DB_TEST_PASSWORD", ""),
    "cursor_factory": psycopg2.extras.RealDictCursor,
}


@pytest.fixture(scope="module")
def pg_conn():
    conn = psycopg2.connect(**_DB_CONFIG)
    conn.autocommit = False
    yield conn
    conn.close()


@pytest.fixture(autouse=True)
def rollback_siempre(pg_conn):
    yield
    pg_conn.rollback()


@pytest.fixture
def cur(pg_conn):
    with pg_conn.cursor() as c:
        yield c


# ─────────────────────────────────────────────────────────────────────────────
# Helpers
# ─────────────────────────────────────────────────────────────────────────────
def _insertar_norma(cur, numero="SEG001") -> int:
    cur.execute(
        """INSERT INTO norma (id_tipo_norma, numero, anio, id_entidad_emisora,
                              titulo, id_estado_vigencia)
           VALUES (3, %s, 2026, 1, 'Norma seguimiento', 1)
           RETURNING id_norma""",
        (numero,)
    )
    return cur.fetchone()["id_norma"]


def _id_estado_c(cur, nombre: str) -> int:
    cur.execute(
        "SELECT id_estado_cumplimiento FROM estado_cumplimiento WHERE nombre_estado=%s",
        (nombre,)
    )
    row = cur.fetchone()
    if not row:
        pytest.skip(f"Catálogo sin: {nombre}")
    return row["id_estado_cumplimiento"]


def _insertar_seguimiento(cur, id_norma: int, id_estado: int,
                            fecha: date = None, acciones: str = "") -> int:
    if fecha is None:
        fecha = date.today()
    cur.execute(
        """INSERT INTO seguimiento_cumplimiento
               (id_norma, id_estado_cumplimiento, fecha_evaluacion,
                nombre_responsable, acciones_realizadas, id_usuario_registro)
           VALUES (%s, %s, %s, 'Profesional SST', %s, 1)
           RETURNING id_seguimiento""",
        (id_norma, id_estado, fecha, acciones)
    )
    return cur.fetchone()["id_seguimiento"]


import sys
sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", ".."))
from repositories.seguimiento_repository import SeguimientoRepository
from models.entities import SeguimientoCumplimiento


@pytest.fixture
def repo():
    return SeguimientoRepository()


# ══════════════════════════════════════════════════════════════════════════════
# registrar()
# ══════════════════════════════════════════════════════════════════════════════
class TestRegistrarSeguimiento:

    def test_registrar_asigna_id_y_fecha_registro(self, repo, cur):
        """CP-026 — INSERT retorna id_seguimiento y fecha_registro automáticos."""
        id_norma  = _insertar_norma(cur)
        id_estado = _id_estado_c(cur, "Cumple")
        pass  # 

        seg = SeguimientoCumplimiento(
            id_seguimiento=None, id_norma=id_norma,
            id_estado_cumplimiento=id_estado,
            fecha_evaluacion=date.today(),
            id_usuario_registro=1,
            nombre_responsable="Profesional SST",
            acciones_realizadas="Auditoría interna completada",
        )
        creado = repo.registrar(seg)

        assert creado.id_seguimiento is not None
        assert creado.fecha_registro  is not None

    def test_nombre_estado_cumplimiento_viene_del_join(self, repo, cur):
        """El campo nombre_estado_cumplimiento se resuelve por JOIN, no por el caller."""
        id_norma  = _insertar_norma(cur, numero="SEG002")
        id_estado = _id_estado_c(cur, "No Cumple")
        pass  # 

        seg = SeguimientoCumplimiento(
            id_seguimiento=None, id_norma=id_norma,
            id_estado_cumplimiento=id_estado,
            fecha_evaluacion=date.today(),
            id_usuario_registro=1,
        )
        repo.registrar(seg)
        ultimo = repo.obtener_ultimo_por_norma(id_norma)

        assert ultimo.nombre_estado_cumplimiento == "No Cumple"

    def test_acciones_realizadas_persiste_correctamente(self, repo, cur):
        """El campo acciones_realizadas se guarda y recupera exactamente."""
        id_norma  = _insertar_norma(cur, numero="SEG003")
        id_estado = _id_estado_c(cur, "Cumple")
        pass  # 

        texto_acciones = "Se realizó auditoría interna con verificación documental completa."
        seg = SeguimientoCumplimiento(
            id_seguimiento=None, id_norma=id_norma,
            id_estado_cumplimiento=id_estado,
            fecha_evaluacion=date.today(), id_usuario_registro=1,
            acciones_realizadas=texto_acciones,
        )
        repo.registrar(seg)
        recuperado = repo.obtener_ultimo_por_norma(id_norma)

        assert recuperado.acciones_realizadas == texto_acciones


# ══════════════════════════════════════════════════════════════════════════════
# obtener_ultimo_por_norma()
# ══════════════════════════════════════════════════════════════════════════════
class TestObtenerUltimo:

    def test_retorna_none_si_no_hay_seguimientos(self, repo, cur):
        id_norma = _insertar_norma(cur, numero="SEG010")
        pass  # 

        resultado = repo.obtener_ultimo_por_norma(id_norma)

        assert resultado is None

    def test_retorna_el_seguimiento_mas_reciente(self, repo, cur):
        """
        CP-028 ext. — Cuando hay múltiples seguimientos, obtener_ultimo
        retorna el de mayor fecha_evaluacion (o mayor id si misma fecha).
        """
        id_norma   = _insertar_norma(cur, numero="SEG011")
        id_cumple  = _id_estado_c(cur, "Cumple")
        id_no_c    = _id_estado_c(cur, "No Cumple")
        hoy        = date.today()

        _insertar_seguimiento(cur, id_norma, id_no_c,  hoy - timedelta(days=30))
        _insertar_seguimiento(cur, id_norma, id_cumple, hoy)
        pass  # 

        ultimo = repo.obtener_ultimo_por_norma(id_norma)

        assert ultimo.nombre_estado_cumplimiento == "Cumple"

    def test_desempate_por_id_seguimiento_descendente(self, repo, cur):
        """Dos seguimientos con la misma fecha: gana el de mayor id."""
        id_norma   = _insertar_norma(cur, numero="SEG012")
        id_en_proc = _id_estado_c(cur, "En Proceso")
        id_cumple  = _id_estado_c(cur, "Cumple")
        hoy        = date.today()

        _insertar_seguimiento(cur, id_norma, id_en_proc, hoy)
        _insertar_seguimiento(cur, id_norma, id_cumple,  hoy)  # mismo día, id mayor
        pass  # 

        ultimo = repo.obtener_ultimo_por_norma(id_norma)

        assert ultimo.nombre_estado_cumplimiento == "Cumple"


# ══════════════════════════════════════════════════════════════════════════════
# listar_historial_por_norma()
# ══════════════════════════════════════════════════════════════════════════════
class TestHistorialSeguimiento:

    def test_historial_vacio_sin_seguimientos(self, repo, cur):
        id_norma = _insertar_norma(cur, numero="SEG020")
        pass  # 

        assert repo.listar_historial_por_norma(id_norma) == []

    def test_historial_incluye_todos_los_seguimientos(self, repo, cur):
        """CP-028 — El historial muestra todos los registros de la norma."""
        id_norma  = _insertar_norma(cur, numero="SEG021")
        id_cumple = _id_estado_c(cur, "Cumple")
        id_no_c   = _id_estado_c(cur, "No Cumple")
        hoy       = date.today()

        _insertar_seguimiento(cur, id_norma, id_cumple, hoy - timedelta(days=60))
        _insertar_seguimiento(cur, id_norma, id_no_c,  hoy - timedelta(days=30))
        _insertar_seguimiento(cur, id_norma, id_cumple, hoy)
        pass  # 

        historial = repo.listar_historial_por_norma(id_norma)

        assert len(historial) == 3

    def test_historial_ordenado_desc_por_fecha(self, repo, cur):
        """CP-028 — El más reciente aparece primero."""
        id_norma  = _insertar_norma(cur, numero="SEG022")
        id_cumple = _id_estado_c(cur, "Cumple")
        hoy       = date.today()

        _insertar_seguimiento(cur, id_norma, id_cumple, hoy - timedelta(days=30))
        _insertar_seguimiento(cur, id_norma, id_cumple, hoy)
        pass  # 

        historial = repo.listar_historial_por_norma(id_norma)
        fechas    = [s.fecha_evaluacion for s in historial]

        assert fechas == sorted(fechas, reverse=True)

    def test_historial_no_mezcla_normas(self, repo, cur):
        id_norma_a = _insertar_norma(cur, numero="SEG023")
        id_norma_b = _insertar_norma(cur, numero="SEG024")
        id_cumple  = _id_estado_c(cur, "Cumple")

        _insertar_seguimiento(cur, id_norma_a, id_cumple)
        _insertar_seguimiento(cur, id_norma_b, id_cumple)
        pass  # 

        historial_a = repo.listar_historial_por_norma(id_norma_a)
        ids_norma   = {s.id_norma for s in historial_a}

        assert ids_norma == {id_norma_a}


# ══════════════════════════════════════════════════════════════════════════════
# eliminar()
# ══════════════════════════════════════════════════════════════════════════════
class TestEliminarSeguimiento:

    def test_eliminar_borra_solo_el_indicado(self, repo, cur):
        id_norma  = _insertar_norma(cur, numero="SEG030")
        id_cumple = _id_estado_c(cur, "Cumple")
        hoy       = date.today()

        id_s1 = _insertar_seguimiento(cur, id_norma, id_cumple,
                                       hoy - timedelta(days=10))
        id_s2 = _insertar_seguimiento(cur, id_norma, id_cumple, hoy)
        pass  # 

        repo.eliminar(id_s1)

        historial = repo.listar_historial_por_norma(id_norma)
        ids = [s.id_seguimiento for s in historial]

        assert id_s1 not in ids
        assert id_s2 in ids

    def test_eliminar_todos_deja_historial_vacio(self, repo, cur):
        id_norma  = _insertar_norma(cur, numero="SEG031")
        id_cumple = _id_estado_c(cur, "Cumple")
        id_s      = _insertar_seguimiento(cur, id_norma, id_cumple)
        pass  # 

        repo.eliminar(id_s)

        assert repo.listar_historial_por_norma(id_norma) == []
