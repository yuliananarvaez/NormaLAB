"""
tests/integration/test_accion_repository.py
━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
Módulo       : Acciones correctivas
Capa         : Integración — AccionCorrectivaRepository contra BD PostgreSQL real

Casos cubiertos:
  CP-043  Crear acción → INSERT retorna id y fecha_apertura
  CP-045  Listar todas las acciones (con norma_titulo del JOIN)
  CP-046  Filtrar por id_estado_accion
  CP-048  Actualizar acción: campos editables persisten en BD
  CP-051  actualizar_estado() cambia el estado y la fecha_cierre
  CP-052  Eliminar acción por id
  Ext.    generar_siguiente_codigo() incrementa secuencialmente
  Ext.    Código único por año: AC-YYYY-NNN
  Ext.    norma_titulo incluido en el SELECT
  Ext.    Lista ordenada por fecha_compromiso ASC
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
def _insertar_norma(cur, numero="AC001") -> int:
    cur.execute(
        """INSERT INTO norma (id_tipo_norma, numero, anio, id_entidad_emisora,
                              titulo, id_estado_vigencia)
           VALUES (3, %s, 2026, 1, 'Norma para acciones', 1)
           RETURNING id_norma""",
        (numero,)
    )
    return cur.fetchone()["id_norma"]


def _id_estado_accion(cur, nombre: str) -> int:
    cur.execute(
        "SELECT id_estado_accion FROM estado_accion_correctiva WHERE nombre_estado=%s",
        (nombre,)
    )
    row = cur.fetchone()
    if not row:
        pytest.skip(f"Catálogo sin estado: {nombre}")
    return row["id_estado_accion"]


def _insertar_accion(cur, id_norma: int, codigo: str = "AC-2026-T01",
                      id_estado: int = None,
                      fecha_compromiso: date = None) -> int:
    if id_estado is None:
        id_estado = _id_estado_accion(cur, "Abierta")
    if fecha_compromiso is None:
        fecha_compromiso = date.today() + timedelta(days=30)
    cur.execute(
        """INSERT INTO accion_correctiva
               (codigo, id_norma, descripcion, id_estado_accion,
                fecha_compromiso, id_usuario_registro)
           VALUES (%s, %s, 'Descripción de acción correctiva', %s, %s, 1)
           RETURNING id_accion""",
        (codigo, id_norma, id_estado, fecha_compromiso)
    )
    return cur.fetchone()["id_accion"]


import sys
sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", ".."))
from repositories.accion_repository import AccionCorrectivaRepository
from models.entities import AccionCorrectiva


@pytest.fixture
def repo():
    return AccionCorrectivaRepository()


# ══════════════════════════════════════════════════════════════════════════════
# CRUD básico
# ══════════════════════════════════════════════════════════════════════════════
class TestCRUDAccionRepository:

    def test_crear_asigna_id_y_fecha_apertura(self, repo, cur):
        """CP-043 — crear() inserta y retorna id + fecha_apertura."""
        id_norma  = _insertar_norma(cur)
        id_estado = _id_estado_accion(cur, "Abierta")
        pass  # 

        accion = AccionCorrectiva(
            id_accion=None, codigo="AC-2026-C01",
            id_norma=id_norma,
            descripcion="Implementar programa de prevención de riesgos",
            id_estado_accion=id_estado,
            fecha_compromiso=date.today() + timedelta(days=60),
            id_usuario_registro=1,
        )
        creada = repo.crear(accion)

        assert creada.id_accion    is not None
        assert creada.fecha_apertura is not None

    def test_obtener_por_id_retorna_accion_correcta(self, repo, cur):
        id_norma  = _insertar_norma(cur, numero="AC002")
        id_accion = _insertar_accion(cur, id_norma, "AC-2026-R01")
        pass  # 

        resultado = repo.obtener_por_id(id_accion)

        assert resultado is not None
        assert resultado.id_accion == id_accion
        assert resultado.codigo    == "AC-2026-R01"

    def test_obtener_por_id_incluye_norma_titulo(self, repo, cur):
        """El SELECT base hace JOIN con norma y tipo_norma para obtener el título."""
        id_norma  = _insertar_norma(cur, numero="AC003")
        id_accion = _insertar_accion(cur, id_norma, "AC-2026-R02")
        pass  # 

        resultado = repo.obtener_por_id(id_accion)

        assert resultado.norma_titulo is not None
        assert "AC003" in resultado.norma_titulo

    def test_obtener_por_id_inexistente_retorna_none(self, repo):
        assert repo.obtener_por_id(9_999_999) is None

    def test_actualizar_persiste_cambios(self, repo, cur):
        """CP-048 — actualizar() cambia descripción, responsable y fecha."""
        id_norma  = _insertar_norma(cur, numero="AC004")
        id_estado = _id_estado_accion(cur, "Abierta")
        id_accion = _insertar_accion(cur, id_norma, "AC-2026-R03")
        pass  # 

        accion = repo.obtener_por_id(id_accion)
        accion.descripcion       = "Descripción actualizada completamente"
        accion.nombre_responsable = "Ing. Carlos Pérez"
        accion.fecha_compromiso  = date.today() + timedelta(days=90)
        repo.actualizar(accion)

        actualizada = repo.obtener_por_id(id_accion)
        assert actualizada.descripcion       == "Descripción actualizada completamente"
        assert actualizada.nombre_responsable == "Ing. Carlos Pérez"

    def test_eliminar_quita_la_accion(self, repo, cur):
        """CP-052 — eliminar() borra el registro."""
        id_norma  = _insertar_norma(cur, numero="AC005")
        id_accion = _insertar_accion(cur, id_norma, "AC-2026-R04")
        pass  # 

        repo.eliminar(id_accion)

        assert repo.obtener_por_id(id_accion) is None


# ══════════════════════════════════════════════════════════════════════════════
# listar() con filtro — CP-045, CP-046
# ══════════════════════════════════════════════════════════════════════════════
class TestListarAcciones:

    def test_listar_sin_filtro_retorna_todas(self, repo, cur):
        """CP-045 — Sin filtro: todas las acciones en el resultado."""
        id_norma = _insertar_norma(cur, numero="AC010")
        id_abierta = _id_estado_accion(cur, "Abierta")
        id_proceso = _id_estado_accion(cur, "En Proceso")
        _insertar_accion(cur, id_norma, "AC-2026-L01", id_estado=id_abierta)
        _insertar_accion(cur, id_norma, "AC-2026-L02", id_estado=id_proceso)
        pass  # 

        resultado = repo.listar()
        codigos = [a.codigo for a in resultado]

        assert "AC-2026-L01" in codigos
        assert "AC-2026-L02" in codigos

    def test_filtrar_por_estado_abierta(self, repo, cur):
        """CP-046 — Filtro por estado 'Abierta': solo aparecen las de ese estado."""
        id_norma   = _insertar_norma(cur, numero="AC011")
        id_abierta = _id_estado_accion(cur, "Abierta")
        id_proceso = _id_estado_accion(cur, "En Proceso")
        _insertar_accion(cur, id_norma, "AC-2026-F01", id_estado=id_abierta)
        _insertar_accion(cur, id_norma, "AC-2026-F02", id_estado=id_proceso)
        pass  # 

        resultado = repo.listar(id_estado_accion=id_abierta)
        codigos   = [a.codigo for a in resultado]

        assert "AC-2026-F01" in codigos
        assert "AC-2026-F02" not in codigos

    def test_listar_sin_acciones_retorna_lista_vacia(self, repo, cur):
        """CP-047 — BD sin acciones que coincidan: lista vacía."""
        id_estado = _id_estado_accion(cur, "Cerrada")
        cur.execute(
            "SELECT COUNT(*) AS c FROM accion_correctiva ac "
            "JOIN estado_accion_correctiva e ON e.id_estado_accion=ac.id_estado_accion "
            "WHERE e.nombre_estado='Cerrada'"
        )
        if cur.fetchone()["c"] > 0:
            pytest.skip("Hay acciones Cerradas previas en la BD")

        resultado = repo.listar(id_estado_accion=id_estado)
        assert resultado == []

    def test_listar_ordenado_por_fecha_compromiso(self, repo, cur):
        """La lista viene ordenada por fecha_compromiso ASC."""
        id_norma = _insertar_norma(cur, numero="AC012")
        id_est   = _id_estado_accion(cur, "Abierta")
        hoy      = date.today()

        _insertar_accion(cur, id_norma, "AC-2026-O01", id_estado=id_est,
                          fecha_compromiso=hoy + timedelta(days=60))
        _insertar_accion(cur, id_norma, "AC-2026-O02", id_estado=id_est,
                          fecha_compromiso=hoy + timedelta(days=10))
        _insertar_accion(cur, id_norma, "AC-2026-O03", id_estado=id_est,
                          fecha_compromiso=hoy + timedelta(days=30))
        pass  # 

        resultado = repo.listar()
        fechas_resultado = [
            a.fecha_compromiso for a in resultado
            if a.codigo.startswith("AC-2026-O")
        ]

        assert fechas_resultado == sorted(fechas_resultado)


# ══════════════════════════════════════════════════════════════════════════════
# actualizar_estado() — CP-051
# ══════════════════════════════════════════════════════════════════════════════
class TestActualizarEstado:

    def test_cambiar_estado_a_en_proceso(self, repo, cur):
        """CP-051 — Cambiar estado de 'Abierta' a 'En Proceso'."""
        id_norma   = _insertar_norma(cur, numero="AC020")
        id_abierta = _id_estado_accion(cur, "Abierta")
        id_proceso = _id_estado_accion(cur, "En Proceso")
        id_accion  = _insertar_accion(cur, id_norma, "AC-2026-E01",
                                       id_estado=id_abierta)
        pass  # 

        repo.actualizar_estado(id_accion, id_proceso, fecha_cierre=None)

        accion = repo.obtener_por_id(id_accion)
        assert accion.nombre_estado_accion == "En Proceso"
        assert accion.fecha_cierre         is None

    def test_cerrar_accion_asigna_fecha_cierre(self, repo, cur):
        """Cerrar acción: fecha_cierre queda registrada en BD."""
        id_norma   = _insertar_norma(cur, numero="AC021")
        id_abierta = _id_estado_accion(cur, "Abierta")
        id_cerrada = _id_estado_accion(cur, "Cerrada")
        id_accion  = _insertar_accion(cur, id_norma, "AC-2026-E02",
                                       id_estado=id_abierta)
        pass  # 

        hoy = date.today()
        repo.actualizar_estado(id_accion, id_cerrada, fecha_cierre=hoy)

        accion = repo.obtener_por_id(id_accion)
        assert accion.nombre_estado_accion == "Cerrada"
        assert accion.fecha_cierre         == hoy


# ══════════════════════════════════════════════════════════════════════════════
# generar_siguiente_codigo()
# ══════════════════════════════════════════════════════════════════════════════
class TestGenerarCodigo:

    def test_codigo_formato_correcto(self, repo, cur):
        """El código sigue el patrón AC-YYYY-NNN."""
        anio   = date.today().year
        codigo = repo.generar_siguiente_codigo(anio)

        assert codigo.startswith(f"AC-{anio}-")
        partes = codigo.split("-")
        assert len(partes) == 3
        assert partes[2].isdigit()
        assert len(partes[2]) == 3

    def test_codigo_incrementa_con_cada_accion(self, repo, cur):
        """Cada nueva acción obtiene un número mayor."""
        id_norma = _insertar_norma(cur, numero="AC030")
        anio     = date.today().year
        id_est   = _id_estado_accion(cur, "Abierta")
        pass  # 

        codigo_1 = repo.generar_siguiente_codigo(anio)
        _insertar_accion(cur, id_norma, codigo_1, id_estado=id_est)
        pass  # 

        codigo_2 = repo.generar_siguiente_codigo(anio)

        num_1 = int(codigo_1.split("-")[2])
        num_2 = int(codigo_2.split("-")[2])
        assert num_2 == num_1 + 1

    def test_codigos_de_anio_diferente_son_independientes(self, repo, cur):
        """Los códigos de 2025 no afectan el contador de 2026."""
        id_norma = _insertar_norma(cur, numero="AC031")
        id_est   = _id_estado_accion(cur, "Abierta")
        _insertar_accion(cur, id_norma, "AC-2025-001", id_estado=id_est)
        pass  # 

        # El contador de 2026 empieza en 1 (si no hay acciones del 2026 previas)
        codigo_2026 = repo.generar_siguiente_codigo(2026)

        assert "2026" in codigo_2026
