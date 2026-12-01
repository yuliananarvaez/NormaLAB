import os
import sys
from datetime import date, timedelta
from unittest.mock import MagicMock

import pytest

sys.path.insert(0, os.path.dirname(os.path.dirname(__file__)))


# 1. REGISTRO DE MARKS
def pytest_configure(config):
    """Registra marks para evitar PytestUnknownMarkWarning."""
    config.addinivalue_line("markers",
        "unit: pruebas unitarias — sin BD, todo mockeado")
    config.addinivalue_line("markers",
        "integration: pruebas de integración — requieren DB_TEST_NAME")
    config.addinivalue_line("markers",
        "e2e: pruebas de flujo completo — requieren DB_TEST_NAME")


# 2. CONFIGURACIÓN DE CONEXIÓN A BD DE PRUEBA
_DB_TEST_NAME = os.getenv("DB_TEST_NAME", "")

DB_CONFIG = {
    "host":     os.getenv("DB_TEST_HOST",     "localhost"),
    "port":     int(os.getenv("DB_TEST_PORT", "5432")),
    "dbname":   _DB_TEST_NAME or "normalab_test",
    "user":     os.getenv("DB_TEST_USER",     "normalab_user"),
    "password": os.getenv("DB_TEST_PASSWORD", ""),
}


os.environ["NORMALAB_DB_HOST"]     = DB_CONFIG["host"]
os.environ["NORMALAB_DB_PORT"]     = str(DB_CONFIG["port"])
os.environ["NORMALAB_DB_NAME"]     = DB_CONFIG["dbname"]
os.environ["NORMALAB_DB_USER"]     = DB_CONFIG["user"]
os.environ["NORMALAB_DB_PASSWORD"] = DB_CONFIG["password"]

_SKIP_BD = (
    "Requiere BD PostgreSQL de prueba. "
    "Defina DB_TEST_NAME=normalab_test para habilitarlas."
)

# 3. FIXTURES DE BD — integration/ y e2e/
@pytest.fixture(scope="module")
def pg_conn():
    """
    Conexión a PostgreSQL de prueba (scope=module).
    • Se salta automáticamente si DB_TEST_NAME no está definida.
    • autocommit=False → cada test controla sus commits/rollbacks.
    """
    if not _DB_TEST_NAME:
        pytest.skip(_SKIP_BD)
    try:
        import psycopg2
        import psycopg2.extras
        config = {**DB_CONFIG, "cursor_factory": psycopg2.extras.RealDictCursor}
        conn = psycopg2.connect(**config)
        conn.autocommit = False
    except Exception as exc:
        pytest.skip(f"No se pudo conectar a la BD de prueba: {exc}")
    yield conn
    conn.close()


@pytest.fixture(autouse=False)
def rollback_siempre(pg_conn):
    """
    Revierte la transacción al terminar cada test → BD siempre limpia.
    Activar en integration/e2e añadiendo como parámetro o como autouse local:

        @pytest.fixture(autouse=True)
        def _rollback(rollback_siempre):
            pass
    """
    yield
    pg_conn.rollback()


@pytest.fixture
def cur(pg_conn):
    """Cursor listo para usar dentro de un test de integración/e2e."""
    with pg_conn.cursor() as c:
        yield c


# 4. MOCKS PARA PRUEBAS UNITARIAS
from models.entities import (
    Norma, Usuario, SeguimientoCumplimiento,
    ArticuloAplicable, AccionCorrectiva,
)


@pytest.fixture
def mock_usuario():
    u = MagicMock(spec=Usuario)
    u.id_usuario      = 1
    u.nombre_completo = "Administrador del Sistema"
    u.nombre_rol      = "Administrador"
    return u


@pytest.fixture
def mock_auth(mock_usuario):
    auth = MagicMock()
    auth.verificar_permiso_escritura.return_value = None
    auth.obtener_usuario_actual.return_value      = mock_usuario
    return auth


@pytest.fixture
def mock_auditoria():
    aud = MagicMock()
    aud.registrar.return_value = None
    return aud


@pytest.fixture
def mock_repo():
    """Mock de NormaRepository con respuestas predeterminadas."""
    repo = MagicMock()
    repo.crear.return_value                   = _norma_creada()
    repo.obtener_por_id.return_value          = _norma_creada()
    repo.listar.return_value                  = [_norma_creada()]
    repo.listar_sin_cumplimiento.return_value = [_norma_creada()]
    repo.actualizar.return_value              = None
    repo.eliminar.return_value                = None
    repo.contar_total.return_value            = 1
    repo.resumen_cumplimiento.return_value    = {"Cumple": 1}
    repo.proximas_revisiones.return_value     = []
    repo.matriz_expandida.return_value        = []
    return repo


# 5. FÁBRICAS DE ENTIDADES Y SERVICIOS MOCKEADOS (unit)
ANIO_ACTUAL = date.today().year


def _norma_valida(**overrides) -> Norma:
    """
    Norma con valores mínimos válidos según NormaService._validar().
    Permite sobrescribir cualquier campo para probar casos negativos.
    """
    defaults = dict(
        id_norma=None,
        id_tipo_norma=3,               # Resolución
        numero="0312",
        anio=2019,
        id_entidad_emisora=1,
        titulo="Resolución 0312 de 2019",
        id_estado_vigencia=1,
        descripcion="Estándares mínimos del SG-SST",
        id_frecuencia_seguimiento=4,   # Anual
        responsable_cargo="Profesional SST",
    )
    defaults.update(overrides)
    return Norma(**defaults)


def _norma_creada(**overrides) -> Norma:
    """Simula repo.crear(): la misma norma con id=1 asignado."""
    n = _norma_valida(**overrides)
    n.id_norma               = 1
    n.nombre_tipo_norma      = "Resolución"
    n.nombre_entidad_emisora = "Ministerio de Trabajo"
    n.nombre_estado_vigencia = "Vigente"
    return n


# Alias públicos para importación directa en los test files
norma_valida = _norma_valida
norma_creada = _norma_creada


@pytest.fixture
def norma_service(mock_auth, mock_auditoria, mock_repo):
    """
    NormaService real con dependencias mockeadas.
    Inyección manual → no abre conexión a BD.
    """
    from services.norma_service import NormaService
    svc = object.__new__(NormaService)
    svc._repo           = mock_repo
    svc._auditoria_repo = mock_auditoria
    svc._auth           = mock_auth
    return svc


# 6. FIXTURES DE SERVICIOS REALES PARA E2E
@pytest.fixture(scope="module")
def auth():
    """AuthService real: usuario de sistema id=1, sin login."""
    if not _DB_TEST_NAME:
        pytest.skip(_SKIP_BD)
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
    """
    ReporteService con carpeta temporal — los archivos se borran al terminar.
    """
    if not _DB_TEST_NAME:
        pytest.skip(_SKIP_BD)
    import services.reporte_service as rs_mod
    rs_mod.CARPETA_REPORTES = str(tmp_path_factory.mktemp("reportes_e2e"))
    from services.reporte_service import ReporteService
    return ReporteService(auth)


# 7. FÁBRICAS PARA BD Y HELPERS DE CATÁLOGOS
def hacer_norma_bd(numero: str = "E2E001", **kw) -> Norma:
    """Norma lista para insertar en la BD de prueba."""
    defaults = dict(
        id_norma=None, id_tipo_norma=3, numero=numero, anio=2026,
        id_entidad_emisora=1,
        titulo=f"Norma BD {numero} — prueba automatizada",
        id_estado_vigencia=1,
        descripcion="Descripción generada por el suite de pruebas",
        id_frecuencia_seguimiento=4,
        responsable_cargo="Profesional SST",
    )
    defaults.update(kw)
    return Norma(**defaults)


def hacer_seguimiento_bd(id_norma: int, id_estado: int = 1,
                          **kw) -> SeguimientoCumplimiento:
    """Seguimiento listo para insertar. id_estado=1 → Cumple por defecto."""
    defaults = dict(
        id_seguimiento=None, id_norma=id_norma,
        id_estado_cumplimiento=id_estado,
        fecha_evaluacion=date.today(), id_usuario_registro=None,
        nombre_responsable="Profesional SST",
        acciones_realizadas="Registrado por suite de pruebas automatizadas",
    )
    defaults.update(kw)
    return SeguimientoCumplimiento(**defaults)


def hacer_articulo_bd(id_norma: int, numero: str = "2.2.4.6.8",
                       id_estado: int = 3, **kw) -> ArticuloAplicable:
    """Artículo listo para insertar. id_estado=3 → En Proceso por defecto."""
    defaults = dict(
        id_articulo=None, id_norma=id_norma,
        numero_articulo=numero,
        descripcion="Artículo de prueba automatizada con descripción completa",
        id_estado_cumplimiento=id_estado,
    )
    defaults.update(kw)
    return ArticuloAplicable(**defaults)


def hacer_accion_bd(id_norma: int, id_estado: int = 1,
                     **kw) -> AccionCorrectiva:
    """Acción correctiva lista para insertar. id_estado=1 → Abierta por defecto."""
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


def obtener_id_estado_cumplimiento(cur, nombre: str) -> int:
    """Retorna el id del estado de cumplimiento. Salta el test si no existe."""
    cur.execute(
        "SELECT id_estado_cumplimiento FROM estado_cumplimiento "
        "WHERE nombre_estado = %s", (nombre,)
    )
    row = cur.fetchone()
    if not row:
        pytest.skip(f"Estado de cumplimiento '{nombre}' no encontrado.")
    return row["id_estado_cumplimiento"]


def obtener_id_estado_accion(cur, nombre: str) -> int:
    """Retorna el id del estado de acción correctiva."""
    cur.execute(
        "SELECT id_estado_accion FROM estado_accion_correctiva "
        "WHERE nombre_estado = %s", (nombre,)
    )
    row = cur.fetchone()
    if not row:
        pytest.skip(f"Estado de acción '{nombre}' no encontrado.")
    return row["id_estado_accion"]


def obtener_id_frecuencia(cur, nombre: str) -> int:
    """Retorna el id de la frecuencia de seguimiento."""
    cur.execute(
        "SELECT id_frecuencia FROM frecuencia_seguimiento "
        "WHERE nombre_frecuencia = %s", (nombre,)
    )
    row = cur.fetchone()
    if not row:
        pytest.skip(f"Frecuencia '{nombre}' no encontrada.")
    return row["id_frecuencia"]
# 8. LOS REPOSITORIOS USAN LA MISMA CONEXIÓN DEL TEST (rollback)
class _ConexionDePrueba:
    """
    Envuelve la conexión del test usando SAVEPOINTS:
      • cada vez que el repositorio pide conexión se abre un savepoint;
      • commit() no hace nada (el test se revierte al final);
      • rollback() solo deshace hasta el savepoint, no todo el test.
    """
    def __init__(self, conn):
        self._conn = conn
        self._contador = 0
        self._activos = []

    def _ejecutar(self, sentencia):
        with self._conn.cursor() as c:
            c.execute(sentencia)

    def abrir_savepoint(self):
        self._contador += 1
        nombre = f"sp_test_{self._contador}"
        self._ejecutar(f"SAVEPOINT {nombre}")
        self._activos.append(nombre)

    def cerrar_savepoint(self):
        if self._activos:
            self._ejecutar(f"RELEASE SAVEPOINT {self._activos.pop()}")

    def commit(self):
        pass

    def rollback(self):
        if self._activos:
            self._ejecutar(f"ROLLBACK TO SAVEPOINT {self._activos[-1]}")
        else:
            self._conn.rollback()

    def __getattr__(self, nombre):
        return getattr(self._conn, nombre)


class _PoolDePrueba:
    """Reemplaza al SimpleConnectionPool: entrega la conexión del test con savepoint."""
    def __init__(self, conn):
        self._conn = _ConexionDePrueba(conn)

    def getconn(self):
        self._conn.abrir_savepoint()
        return self._conn

    def putconn(self, conn):
        self._conn.cerrar_savepoint()

    def closeall(self):
        pass
@pytest.fixture(autouse=True)
def _repositorios_usan_conexion_de_prueba(request, monkeypatch):
    """
    En pruebas de integration/ y e2e/, db.connection entrega la conexión
    pg_conn del test (sin commit real) y todo se revierte al terminar.
    """
    ruta = str(request.node.path).replace("\\", "/").lower()
    es_bd = ("/integration/" in ruta or "/e2e/" in ruta
             or "pg_conn" in request.fixturenames)
    if not es_bd:
        yield
        return

    import db.connection as db_conn
    pg_conn = request.getfixturevalue("pg_conn")
    monkeypatch.setattr(db_conn, "_connection_pool", _PoolDePrueba(pg_conn))
    yield
    pg_conn.rollback()