"""
tests/integration/test_catalogo_repository.py
━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
Módulo       : Catálogos (datos de referencia del sistema)
Capa         : Integración — CatalogoRepository contra BD PostgreSQL real

Por qué es importante:
  Todos los combos de la interfaz (Tipo de norma, Estado de cumplimiento,
  Frecuencia de seguimiento, etc.) se alimentan desde estos catálogos.
  Si un catálogo está vacío o falta un valor, los formularios quedan
  inutilizables. Estos tests garantizan que el schema.sql fue ejecutado
  correctamente con los datos de referencia.

Casos cubiertos:
  Estructura de datos
    tipos_norma()           → lista de tuplas (id, nombre)
    entidades_emisoras()    → lista de tuplas (id, nombre)
    estados_vigencia()      → lista de tuplas (id, nombre)
    frecuencias_seguimiento() → lista de tuplas (id, nombre)
    estados_cumplimiento()  → lista de tuplas (id, nombre)
    estados_accion_correctiva() → lista de tuplas (id, nombre)

  Valores mínimos requeridos por el sistema
    tipos_norma incluye: Ley, Decreto, Resolución, Circular, Guía
    estados_vigencia incluye: Vigente, Derogada, Modificada
    estados_cumplimiento incluye: Cumple, No Cumple, En Proceso, No Aplica
    frecuencias incluye: Mensual, Trimestral, Semestral, Anual, Permanente
    estados_accion incluye: Abierta, En Proceso, Cerrada, Vencida

  crear_entidad_emisora_si_no_existe()
    Crea si no existe → retorna id
    Retorna id existente si ya estaba → no duplica
    Es idempotente (segunda llamada = misma entidad)
━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
"""
import os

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


import sys
sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", ".."))
from repositories.catalogo_repository import CatalogoRepository


@pytest.fixture(scope="module")
def repo():
    return CatalogoRepository()


# ═══════════════════════════════════════════════════════════════════════════════
# Estructura de respuesta — cada método retorna lista de tuplas (int, str)
# ═══════════════════════════════════════════════════════════════════════════════
class TestEstructuraRespuesta:

    def test_tipos_norma_retorna_lista_de_tuplas(self, repo):
        resultado = repo.tipos_norma()
        assert isinstance(resultado, list)
        assert len(resultado) > 0
        for item in resultado:
            assert len(item) == 2
            assert isinstance(item[0], int)
            assert isinstance(item[1], str)

    def test_estados_cumplimiento_retorna_lista_de_tuplas(self, repo):
        resultado = repo.estados_cumplimiento()
        assert isinstance(resultado, list)
        for item in resultado:
            assert len(item) == 2
            assert isinstance(item[0], int)
            assert isinstance(item[1], str)

    def test_frecuencias_seguimiento_retorna_lista_de_tuplas(self, repo):
        resultado = repo.frecuencias_seguimiento()
        assert isinstance(resultado, list)
        for item in resultado:
            assert len(item) == 2

    def test_estados_accion_correctiva_retorna_lista_de_tuplas(self, repo):
        resultado = repo.estados_accion_correctiva()
        assert isinstance(resultado, list)
        for item in resultado:
            assert len(item) == 2

    def test_estados_vigencia_retorna_lista_de_tuplas(self, repo):
        resultado = repo.estados_vigencia()
        assert isinstance(resultado, list)
        for item in resultado:
            assert len(item) == 2

    def test_entidades_emisoras_retorna_lista_de_tuplas(self, repo):
        resultado = repo.entidades_emisoras()
        assert isinstance(resultado, list)
        for item in resultado:
            assert len(item) == 2


# ═══════════════════════════════════════════════════════════════════════════════
# Valores mínimos requeridos por el sistema
# (validar que el schema.sql fue ejecutado con los INSERT de referencia)
# ═══════════════════════════════════════════════════════════════════════════════
class TestValoresMinimosTiposNorma:
    """Los combos del formulario 'Nueva norma' necesitan estos tipos."""

    TIPOS_REQUERIDOS = {"Ley", "Decreto", "Resolución", "Circular", "Guía"}

    def test_contiene_todos_los_tipos_requeridos(self, repo):
        nombres = {item[1] for item in repo.tipos_norma()}
        faltantes = self.TIPOS_REQUERIDOS - nombres
        assert not faltantes, f"Tipos de norma faltantes en BD: {faltantes}"

    def test_ids_son_unicos(self, repo):
        ids = [item[0] for item in repo.tipos_norma()]
        assert len(ids) == len(set(ids)), "Hay ids duplicados en tipo_norma"

    def test_nombres_son_unicos(self, repo):
        nombres = [item[1] for item in repo.tipos_norma()]
        assert len(nombres) == len(set(nombres)), "Hay nombres duplicados en tipo_norma"


class TestValoresEstadosVigencia:

    ESTADOS_REQUERIDOS = {"Vigente", "Derogada", "Modificada"}

    def test_contiene_todos_los_estados_requeridos(self, repo):
        nombres   = {item[1] for item in repo.estados_vigencia()}
        faltantes = self.ESTADOS_REQUERIDOS - nombres
        assert not faltantes, f"Estados de vigencia faltantes: {faltantes}"


class TestValoresEstadosCumplimiento:
    """Fundamentales para el módulo de Seguimiento y los filtros del Dashboard."""

    ESTADOS_REQUERIDOS = {"Cumple", "No Cumple", "En Proceso", "No Aplica"}

    def test_contiene_todos_los_estados_requeridos(self, repo):
        nombres   = {item[1] for item in repo.estados_cumplimiento()}
        faltantes = self.ESTADOS_REQUERIDOS - nombres
        assert not faltantes, f"Estados de cumplimiento faltantes: {faltantes}"

    def test_retorna_exactamente_cuatro_estados(self, repo):
        """El CHECK de la tabla solo permite 4 estados — no debe haber más."""
        resultado = repo.estados_cumplimiento()
        assert len(resultado) == 4, (
            f"Se esperaban 4 estados de cumplimiento, se obtuvieron {len(resultado)}"
        )


class TestValoresFrecuencias:
    """
    Las frecuencias son críticas para la lógica de Próximas revisiones.
    Deben existir exactamente estas para que el CASE WHEN del SQL funcione.
    """

    FRECUENCIAS_REQUERIDAS = {
        "Mensual", "Trimestral", "Semestral", "Anual", "Permanente"
    }

    def test_contiene_todas_las_frecuencias_requeridas(self, repo):
        nombres   = {item[1] for item in repo.frecuencias_seguimiento()}
        faltantes = self.FRECUENCIAS_REQUERIDAS - nombres
        assert not faltantes, f"Frecuencias faltantes: {faltantes}"

    def test_mensual_tiene_id_valido(self, repo):
        """El módulo de Dashboard necesita el id de 'Mensual' para los filtros."""
        ids_nombres = dict([(n, i) for i, n in repo.frecuencias_seguimiento()])
        assert "Mensual" in ids_nombres
        assert isinstance(ids_nombres["Mensual"], int)

    def test_anual_tiene_id_valido(self, repo):
        ids_nombres = dict([(n, i) for i, n in repo.frecuencias_seguimiento()])
        assert "Anual" in ids_nombres


class TestValoresEstadosAccion:
    """
    Los estados de acción correctiva deben coincidir con el CHECK de la tabla.
    Importante: 'En Proceso' (no 'En Ejecución') desde la migración v2→v3.
    """

    ESTADOS_REQUERIDOS = {"Abierta", "En Proceso", "Cerrada", "Vencida"}

    def test_contiene_todos_los_estados_requeridos(self, repo):
        nombres   = {item[1] for item in repo.estados_accion_correctiva()}
        faltantes = self.ESTADOS_REQUERIDOS - nombres
        assert not faltantes, f"Estados de acción faltantes: {faltantes}"

    def test_no_contiene_en_ejecucion(self, repo):
        """
        Verifica que la migración v2→v3 fue aplicada:
        'En Ejecución' debió ser renombrado a 'En Proceso'.
        """
        nombres = {item[1] for item in repo.estados_accion_correctiva()}
        assert "En Ejecución" not in nombres, (
            "El estado 'En Ejecución' aún existe. "
            "Ejecutar: UPDATE estado_accion_correctiva SET nombre_estado='En Proceso' "
            "WHERE nombre_estado='En Ejecución'"
        )

    def test_retorna_exactamente_cuatro_estados(self, repo):
        resultado = repo.estados_accion_correctiva()
        assert len(resultado) == 4


# ═══════════════════════════════════════════════════════════════════════════════
# crear_entidad_emisora_si_no_existe()
# ═══════════════════════════════════════════════════════════════════════════════
class TestCrearEntidadEmisora:

    def test_crea_entidad_nueva_y_retorna_id(self, repo):
        """Si la entidad no existe la crea y devuelve su id."""
        nombre_unico = "Entidad Test " + str(id(self))

        id_creado = repo.crear_entidad_emisora_si_no_existe(nombre_unico)

        assert isinstance(id_creado, int)
        assert id_creado > 0

    def test_retorna_id_existente_sin_duplicar(self, repo):
        """
        Si la entidad ya existe, retorna su id sin insertar un duplicado.
        Segunda llamada con el mismo nombre = mismo id.
        """
        nombre_unico = "Entidad Idem " + str(id(self))

        id_primera  = repo.crear_entidad_emisora_si_no_existe(nombre_unico)
        id_segunda  = repo.crear_entidad_emisora_si_no_existe(nombre_unico)

        assert id_primera == id_segunda

    def test_es_idempotente_tres_veces(self, repo):
        """Llamar n veces con el mismo nombre siempre retorna el mismo id."""
        nombre_unico = "Entidad Idempotente " + str(id(self))

        ids = [repo.crear_entidad_emisora_si_no_existe(nombre_unico)
               for _ in range(3)]

        assert len(set(ids)) == 1, f"Ids distintos obtenidos: {ids}"

    def test_entidades_diferentes_tienen_ids_diferentes(self, repo):
        """Dos entidades con nombres distintos reciben ids distintos."""
        base = str(id(self))
        id_a = repo.crear_entidad_emisora_si_no_existe(f"Entidad A-{base}")
        id_b = repo.crear_entidad_emisora_si_no_existe(f"Entidad B-{base}")

        assert id_a != id_b

    def test_nueva_entidad_aparece_en_entidades_emisoras(self, repo):
        """La entidad creada es recuperable vía entidades_emisoras()."""
        nombre_unico = "Entidad Lista " + str(id(self))
        id_creado    = repo.crear_entidad_emisora_si_no_existe(nombre_unico)

        entidades    = repo.entidades_emisoras()
        ids_actuales = [item[0] for item in entidades]

        assert id_creado in ids_actuales


# ═══════════════════════════════════════════════════════════════════════════════
# Orden de los catálogos (los combos se muestran ordenados alfabéticamente)
# ═══════════════════════════════════════════════════════════════════════════════
class TestOrdenCatalogos:

    def test_tipos_norma_ordenados_alfabeticamente(self, repo):
        nombres = [item[1] for item in repo.tipos_norma()]
        assert nombres == sorted(nombres), "tipos_norma no está ordenado"

    def test_estados_cumplimiento_ordenados_alfabeticamente(self, repo):
        nombres = [item[1] for item in repo.estados_cumplimiento()]
        assert nombres == sorted(nombres)

    def test_frecuencias_ordenadas_alfabeticamente(self, repo):
        nombres = [item[1] for item in repo.frecuencias_seguimiento()]
        assert nombres == sorted(nombres)

    def test_estados_accion_ordenados_alfabeticamente(self, repo):
        nombres = [item[1] for item in repo.estados_accion_correctiva()]
        assert nombres == sorted(nombres)
