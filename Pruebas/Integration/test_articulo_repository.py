"""
tests/integration/test_articulo_repository.py
━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
Módulo       : Artículos aplicables
Capa         : Integración — ArticuloRepository contra BD PostgreSQL real

Estrategia de aislamiento:
  • Cada test revierte su transacción al finalizar (ROLLBACK automático).
  • Los catálogos (estado_cumplimiento, tipo_norma, etc.) deben existir.

Cómo ejecutar:
    export DB_TEST_NAME=normalab_test
    pytest tests/integration/test_articulo_repository.py -v -m integration

Casos cubiertos:
  CP-029  Registrar artículo con datos completos (INSERT + RETURNING)
  CP-030  Registrar artículo duplicado → ValueError antes de tocar la BD
  CP-031  Registrar sin campos obligatorios (validado en service, no repo)
  CP-032  Listar artículos de norma con registros
  CP-033  Listar artículos de norma sin registros → lista vacía
  CP-034  Ver detalle: cantidad_evidencias refleja adjuntos reales
  CP-035  Actualizar estado de artículo (UPDATE correcto)
  CP-038  Eliminar artículo (DELETE + CASCADE sobre evidencias)
  Ext.    listar_todos() incluye norma_titulo en el resultado
  Ext.    listar_por_norma filtra correctamente por texto e id_estado
  Ext.    agregar_evidencia asocia archivo al artículo
━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
"""
import os
from datetime import date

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


# ─────────────────────────────────────────────────────────────────────────────
# Fixtures de conexión
# ─────────────────────────────────────────────────────────────────────────────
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
def _insertar_norma(cur, numero="ART001") -> int:
    cur.execute(
        """INSERT INTO norma (id_tipo_norma, numero, anio, id_entidad_emisora,
                              titulo, id_estado_vigencia)
           VALUES (3, %s, 2026, 1, 'Norma para artículos', 1)
           RETURNING id_norma""",
        (numero,)
    )
    return cur.fetchone()["id_norma"]


def _id_estado_cumplimiento(cur, nombre: str) -> int:
    cur.execute(
        "SELECT id_estado_cumplimiento FROM estado_cumplimiento WHERE nombre_estado=%s",
        (nombre,)
    )
    row = cur.fetchone()
    if not row:
        pytest.skip(f"Catálogo sin estado: {nombre}")
    return row["id_estado_cumplimiento"]


def _insertar_articulo(cur, id_norma: int, numero="2.2.4.6.8",
                        id_estado: int = None) -> int:
    if id_estado is None:
        id_estado = _id_estado_cumplimiento(cur, "En Proceso")
    cur.execute(
        """INSERT INTO articulo_aplicable
               (id_norma, numero_articulo, descripcion, id_estado_cumplimiento)
           VALUES (%s, %s, 'Descripción de prueba', %s)
           RETURNING id_articulo""",
        (id_norma, numero, id_estado)
    )
    return cur.fetchone()["id_articulo"]


import sys
sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", ".."))
from repositories.articulo_repository import ArticuloRepository
from models.entities import ArticuloAplicable


@pytest.fixture
def repo():
    return ArticuloRepository()


# ══════════════════════════════════════════════════════════════════════════════
# CRUD básico
# ══════════════════════════════════════════════════════════════════════════════
class TestCRUDArticuloRepository:

    def test_registrar_asigna_id(self, repo, cur):
        """CP-029 — registrar() inserta y retorna id asignado por la BD."""
        id_norma  = _insertar_norma(cur)
        id_estado = _id_estado_cumplimiento(cur, "En Proceso")
        pass  # 

        art = ArticuloAplicable(
            id_articulo=None, id_norma=id_norma,
            numero_articulo="2.2.4.6.8",
            descripcion="Rendición de cuentas del SG-SST",
            id_estado_cumplimiento=id_estado,
        )
        creado = repo.registrar(art)

        assert creado.id_articulo is not None
        assert isinstance(creado.id_articulo, int)

    def test_obtener_por_id_retorna_articulo_correcto(self, repo, cur):
        id_norma   = _insertar_norma(cur, numero="ART002")
        id_articulo = _insertar_articulo(cur, id_norma)
        pass  # 

        resultado = repo.obtener_por_id(id_articulo)

        assert resultado is not None
        assert resultado.id_articulo  == id_articulo
        assert resultado.numero_articulo == "2.2.4.6.8"

    def test_obtener_por_id_inexistente_retorna_none(self, repo):
        assert repo.obtener_por_id(9_999_999) is None

    def test_actualizar_persiste_cambios(self, repo, cur):
        """CP-035 — Actualizar estado de artículo."""
        id_norma    = _insertar_norma(cur, numero="ART003")
        id_en_proc  = _id_estado_cumplimiento(cur, "En Proceso")
        id_cumple   = _id_estado_cumplimiento(cur, "Cumple")
        id_art      = _insertar_articulo(cur, id_norma, id_estado=id_en_proc)
        pass  # 

        art = repo.obtener_por_id(id_art)
        art.id_estado_cumplimiento = id_cumple
        art.descripcion = "Descripción actualizada"
        repo.actualizar(art)

        actualizado = repo.obtener_por_id(id_art)
        assert actualizado.id_estado_cumplimiento == id_cumple
        assert actualizado.descripcion == "Descripción actualizada"
        assert actualizado.nombre_estado_cumplimiento == "Cumple"

    def test_eliminar_quita_el_articulo(self, repo, cur):
        """CP-038 — Eliminar artículo: ya no recuperable."""
        id_norma = _insertar_norma(cur, numero="ART004")
        id_art   = _insertar_articulo(cur, id_norma)
        pass  # 

        repo.eliminar(id_art)

        assert repo.obtener_por_id(id_art) is None

    def test_eliminar_aplica_cascade_sobre_evidencias(self, repo, cur):
        """Las evidencias del artículo también se eliminan por CASCADE."""
        id_norma = _insertar_norma(cur, numero="ART005")
        id_art   = _insertar_articulo(cur, id_norma)
        cur.execute(
            """INSERT INTO evidencia (id_articulo, nombre_archivo, ruta_archivo,
                                      tipo_archivo, tamano_bytes, id_usuario_carga)
               VALUES (%s, 'doc.pdf', '/tmp/doc.pdf', 'pdf', 1024, 1)""",
            (id_art,)
        )
        pass  # 

        repo.eliminar(id_art)

        cur.execute("SELECT COUNT(*) AS c FROM evidencia WHERE id_articulo=%s", (id_art,))
        assert cur.fetchone()["c"] == 0


# ══════════════════════════════════════════════════════════════════════════════
# Registro de artículo duplicado — CP-030
# ══════════════════════════════════════════════════════════════════════════════
class TestDuplicadoArticulo:

    def test_registrar_duplicado_lanza_value_error(self, repo, cur):
        """
        CP-030 — El pre-check detecta el duplicado ANTES del INSERT.
        El mensaje de error llega al usuario como ValueError, no como
        error de BD en la terminal.
        """
        id_norma  = _insertar_norma(cur, numero="ART010")
        id_estado = _id_estado_cumplimiento(cur, "En Proceso")
        _insertar_articulo(cur, id_norma, numero="2.2.1")
        pass  # 

        art_dup = ArticuloAplicable(
            id_articulo=None, id_norma=id_norma,
            numero_articulo="2.2.1",
            descripcion="Intento de duplicado",
            id_estado_cumplimiento=id_estado,
        )

        with pytest.raises(ValueError) as exc_info:
            repo.registrar(art_dup)

        assert "ya existe en esta norma" in str(exc_info.value)

    def test_mismo_numero_en_norma_diferente_es_valido(self, repo, cur):
        """El número de artículo solo debe ser único por norma, no globalmente."""
        id_norma_a = _insertar_norma(cur, numero="ART011")
        id_norma_b = _insertar_norma(cur, numero="ART012")
        id_estado  = _id_estado_cumplimiento(cur, "En Proceso")
        _insertar_articulo(cur, id_norma_a, numero="2.2.1")
        pass  # 

        art_b = ArticuloAplicable(
            id_articulo=None, id_norma=id_norma_b,
            numero_articulo="2.2.1",   # mismo número, otra norma
            descripcion="Artículo en norma distinta",
            id_estado_cumplimiento=id_estado,
        )
        creado = repo.registrar(art_b)

        assert creado.id_articulo is not None


# ══════════════════════════════════════════════════════════════════════════════
# listar_por_norma() con filtros — CP-032, CP-033
# ══════════════════════════════════════════════════════════════════════════════
class TestListarPorNorma:

    def test_listar_retorna_articulos_de_la_norma(self, repo, cur):
        """CP-032 — Norma con artículos: todos aparecen en el listado."""
        id_norma = _insertar_norma(cur, numero="ART020")
        _insertar_articulo(cur, id_norma, numero="1.1")
        _insertar_articulo(cur, id_norma, numero="1.2")
        pass  # 

        resultado = repo.listar_por_norma(id_norma)

        numeros = [a.numero_articulo for a in resultado]
        assert "1.1" in numeros
        assert "1.2" in numeros

    def test_listar_norma_sin_articulos_retorna_lista_vacia(self, repo, cur):
        """CP-033 — Norma sin artículos: lista vacía."""
        id_norma = _insertar_norma(cur, numero="ART021")
        pass  # 

        resultado = repo.listar_por_norma(id_norma)

        assert resultado == []

    def test_listar_no_mezcla_articulos_de_otras_normas(self, repo, cur):
        id_norma_a = _insertar_norma(cur, numero="ART022")
        id_norma_b = _insertar_norma(cur, numero="ART023")
        _insertar_articulo(cur, id_norma_a, numero="A.1")
        _insertar_articulo(cur, id_norma_b, numero="B.1")
        pass  # 

        resultado = repo.listar_por_norma(id_norma_a)
        numeros = [a.numero_articulo for a in resultado]

        assert "A.1" in numeros
        assert "B.1" not in numeros

    def test_filtrar_por_texto_numero(self, repo, cur):
        id_norma = _insertar_norma(cur, numero="ART024")
        cur.execute(
            """INSERT INTO articulo_aplicable
                   (id_norma, numero_articulo, descripcion, id_estado_cumplimiento)
               VALUES (%s, '2.2.4', 'Descripción rendición de cuentas', 3),
                      (%s, '3.1.1', 'Otra descripción', 3)""",
            (id_norma, id_norma)
        )
        pass  # 

        resultado = repo.listar_por_norma(id_norma, filtro_texto="rendición")
        numeros = [a.numero_articulo for a in resultado]

        assert "2.2.4" in numeros
        assert "3.1.1" not in numeros

    def test_filtrar_por_estado_cumplimiento(self, repo, cur):
        id_norma   = _insertar_norma(cur, numero="ART025")
        id_cumple  = _id_estado_cumplimiento(cur, "Cumple")
        id_no_c    = _id_estado_cumplimiento(cur, "No Cumple")
        _insertar_articulo(cur, id_norma, numero="X.1", id_estado=id_cumple)
        _insertar_articulo(cur, id_norma, numero="X.2", id_estado=id_no_c)
        pass  # 

        resultado = repo.listar_por_norma(id_norma,
                                           id_estado_cumplimiento=id_cumple)
        numeros = [a.numero_articulo for a in resultado]

        assert "X.1" in numeros
        assert "X.2" not in numeros

    def test_resultado_ordenado_por_numero_articulo(self, repo, cur):
        id_norma = _insertar_norma(cur, numero="ART026")
        for num in ["3.1", "1.1", "2.1"]:
            _insertar_articulo(cur, id_norma, numero=num)
        pass  # 

        resultado = repo.listar_por_norma(id_norma)
        numeros   = [a.numero_articulo for a in resultado]

        assert numeros == sorted(numeros)


# ══════════════════════════════════════════════════════════════════════════════
# listar_todos() — incluye norma_titulo
# ══════════════════════════════════════════════════════════════════════════════
class TestListarTodos:

    def test_listar_todos_incluye_norma_titulo(self, repo, cur):
        """El campo norma_titulo se construye como 'Tipo Número/Año'."""
        id_norma = _insertar_norma(cur, numero="ART030")
        _insertar_articulo(cur, id_norma, numero="LT.1")
        pass  # 

        resultado = repo.listar_todos()
        arts_norma = [a for a in resultado if a.numero_articulo == "LT.1"]

        assert len(arts_norma) >= 1
        assert arts_norma[0].norma_titulo is not None
        assert "ART030" in arts_norma[0].norma_titulo

    def test_listar_todos_sin_articulos_retorna_vacio(self, repo, cur):
        cur.execute(
            "SELECT COUNT(*) AS c FROM articulo_aplicable WHERE numero_articulo LIKE 'LTV%'"
        )
        assert cur.fetchone()["c"] == 0

        resultado = [a for a in repo.listar_todos()
                     if a.numero_articulo.startswith("LTV")]
        assert resultado == []


# ══════════════════════════════════════════════════════════════════════════════
# cantidad_evidencias — CP-034
# ══════════════════════════════════════════════════════════════════════════════
class TestCantidadEvidencias:

    def test_articulo_sin_evidencias_muestra_cero(self, repo, cur):
        """CP-034 — Artículo recién creado: cantidad_evidencias = 0."""
        id_norma = _insertar_norma(cur, numero="ART040")
        id_art   = _insertar_articulo(cur, id_norma)
        pass  # 

        art = repo.obtener_por_id(id_art)

        assert art.cantidad_evidencias == 0

    def test_articulo_con_evidencias_muestra_conteo_correcto(self, repo, cur):
        """CP-034 — Adjuntar 2 evidencias: cantidad_evidencias = 2."""
        id_norma = _insertar_norma(cur, numero="ART041")
        id_art   = _insertar_articulo(cur, id_norma)
        for i in range(2):
            cur.execute(
                """INSERT INTO evidencia (id_articulo, nombre_archivo, ruta_archivo,
                                          tipo_archivo, tamano_bytes, id_usuario_carga)
                   VALUES (%s, %s, '/tmp/f.pdf', 'pdf', 100, 1)""",
                (id_art, f"archivo_{i}.pdf")
            )
        pass  # 

        art = repo.obtener_por_id(id_art)

        assert art.cantidad_evidencias == 2

    def test_agregar_evidencia_incrementa_conteo(self, repo, cur):
        id_norma = _insertar_norma(cur, numero="ART042")
        id_art   = _insertar_articulo(cur, id_norma)
        pass  # 

        repo.agregar_evidencia(id_art, "politica.pdf", "/tmp/p.pdf", "pdf", 500, 1)

        art = repo.obtener_por_id(id_art)
        assert art.cantidad_evidencias == 1
