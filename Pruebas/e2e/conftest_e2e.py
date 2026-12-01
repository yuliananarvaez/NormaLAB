import os
import sys

import psycopg2
import psycopg2.extras
import pytest

sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", ".."))

_DB_TEST_NAME = os.getenv("DB_TEST_NAME", "")
_SKIP_REASON  = (
    "Pruebas E2E requieren BD PostgreSQL de prueba. "
    "Defina DB_TEST_NAME para habilitarlas."
)

_DB_CONFIG = {
    "host":     os.getenv("DB_TEST_HOST",     "localhost"),
    "port":     int(os.getenv("DB_TEST_PORT", "5432")),
    "dbname":   _DB_TEST_NAME or "normalab_test",
    "user":     os.getenv("DB_TEST_USER",     "normalab_user"),
    "password": os.getenv("DB_TEST_PASSWORD", ""),
    "cursor_factory": psycopg2.extras.RealDictCursor,
}


@pytest.fixture(scope="module")
def pg_conn():
    if not _DB_TEST_NAME:
        pytest.skip(_SKIP_REASON)
    conn = psycopg2.connect(**_DB_CONFIG)
    conn.autocommit = False
    yield conn
    conn.close()


@pytest.fixture(autouse=True)
def rollback_siempre(pg_conn):
    """ROLLBACK automático al final de cada test — la BD queda limpia."""
    yield
    pg_conn.rollback()


@pytest.fixture
def cur(pg_conn):
    with pg_conn.cursor() as c:
        yield c

# Servicios reales (E2E sin mocks)
@pytest.fixture(scope="module")
def auth():
    """AuthService real: usuario de sistema id=1, sin login."""
    from services.auth_service import AuthService
    return AuthService()


@pytest.fixture(scope="module")
def norma_svc(auth):
    from services.norma_service import NormaService
    return NormaService(auth)


@pytest.fixture(scope="module")
def cumpl_svc(auth):
    from services.cumplimiento_service import CumplimientoService
    return CumplimientoService(auth)


@pytest.fixture(scope="module")
def art_svc(auth):
    from services.articulo_service import ArticuloService
    return ArticuloService(auth)


@pytest.fixture(scope="module")
def accion_svc(auth):
    from services.accion_service import AccionCorrectivaService
    return AccionCorrectivaService(auth)


@pytest.fixture(scope="module")
def reporte_svc(auth, tmp_path_factory):
    import services.reporte_service as rs_mod
    tmp = str(tmp_path_factory.mktemp("reportes"))
    rs_mod.CARPETA_REPORTES = tmp
    from services.reporte_service import ReporteService
    return ReporteService(auth)


# Fábricas de entidades para los flujos
from datetime import date, timedelta
from models.entities import (
    Norma, SeguimientoCumplimiento, ArticuloAplicable,
    AccionCorrectiva
)


def hacer_norma(numero="E2E001", **kw) -> Norma:
    defaults = dict(
        id_norma=None, id_tipo_norma=3, numero=numero, anio=2026,
        id_entidad_emisora=1,
        titulo=f"Norma E2E {numero} de prueba de flujo completo",
        id_estado_vigencia=1,
        descripcion="Descripción generada por prueba E2E",
        id_frecuencia_seguimiento=4,   # Anual
        responsable_cargo="Profesional SST",
    )
    defaults.update(kw)
    return Norma(**defaults)


def hacer_seguimiento(id_norma: int, id_estado: int = 1, **kw) -> SeguimientoCumplimiento:
    defaults = dict(
        id_seguimiento=None, id_norma=id_norma,
        id_estado_cumplimiento=id_estado,
        fecha_evaluacion=date.today(), id_usuario_registro=None,
        nombre_responsable="Profesional SST",
        acciones_realizadas="Verificado en auditoría interna",
    )
    defaults.update(kw)
    return SeguimientoCumplimiento(**defaults)


def hacer_articulo(id_norma: int, numero="2.2.4.6.8",
                    id_estado: int = 3, **kw) -> ArticuloAplicable:
    defaults = dict(
        id_articulo=None, id_norma=id_norma,
        numero_articulo=numero,
        descripcion="Artículo de prueba E2E con descripción completa",
        id_estado_cumplimiento=id_estado,
    )
    defaults.update(kw)
    return ArticuloAplicable(**defaults)


def hacer_accion(id_norma: int, id_estado: int = 1, **kw) -> AccionCorrectiva:
    defaults = dict(
        id_accion=None, codigo="",
        id_norma=id_norma,
        descripcion="Implementar programa de prevención de riesgos laborales",
        id_estado_accion=id_estado,
        fecha_compromiso=date.today() + timedelta(days=60),
        nombre_responsable="Coordinador SST",
        id_usuario_registro=None,
    )
    defaults.update(kw)
    return AccionCorrectiva(**defaults)


def id_estado_cumplimiento(cur, nombre: str) -> int:
    cur.execute(
        "SELECT id_estado_cumplimiento FROM estado_cumplimiento WHERE nombre_estado=%s",
        (nombre,)
    )
    row = cur.fetchone()
    if not row:
        pytest.skip(f"Estado de cumplimiento no encontrado: {nombre}")
    return row["id_estado_cumplimiento"]


def id_estado_accion(cur, nombre: str) -> int:
    cur.execute(
        "SELECT id_estado_accion FROM estado_accion_correctiva WHERE nombre_estado=%s",
        (nombre,)
    )
    row = cur.fetchone()
    if not row:
        pytest.skip(f"Estado de acción no encontrado: {nombre}")
    return row["id_estado_accion"]
