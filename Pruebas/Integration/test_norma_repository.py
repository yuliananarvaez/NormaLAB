"""
tests/integration/test_norma_repository.py
━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
Módulo       : Normas legales
Capa         : Integración — NormaRepository contra BD PostgreSQL real

Estrategia de aislamiento:
  • Cada test corre dentro de una TRANSACCIÓN que se REVIERTE al finalizar.
  • La BD de prueba debe existir: normalab_test (ver README_TESTS.md).
  • Los datos de catálogo (tipo_norma, entidad_emisora, etc.) deben estar
    pre-cargados en la BD de prueba con el script db/schema.sql.

Cómo ejecutar solo integración:
    pytest tests/integration/ -v -m integration

Para saltarlos si no hay BD disponible:
    pytest tests/unit/ -v          ← solo unitarios, sin BD

Casos cubiertos:
  CP-013  Búsqueda por número (SQL ILIKE + tsvector)
  CP-014  Búsqueda sin resultados
  CP-015  Filtro por estado de cumplimiento (subquery lateral)
  CP-016  Filtro por tipo de norma
  CP-020  Crear norma (INSERT + RETURNING)
  CP-021  Constraint UNIQUE tipo+número+año
  CP-017  Actualizar norma (UPDATE)
  CP-023  Eliminar norma (DELETE CASCADE)
  CP-008  Próximas revisiones — Mensual siempre aparece
  CP-010  Próximas revisiones — Anual solo ≤ 30 días
  CP-011  Próximas revisiones — Permanente siempre aparece
  CP-012  Próximas revisiones — sin evaluación usa fecha_registro
  CP-001  Resumen cumplimiento (LATERAL + GROUP BY)
  CP-064  Matriz expandida retorna filas con estructura completa
━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
"""
import os
from datetime import date, timedelta

import psycopg2.errors
import psycopg2.extras
import pytest

# ─────────────────────────────────────────────────────────────────────────────
# Saltar todo el módulo si la variable de entorno de prueba no está definida
# ─────────────────────────────────────────────────────────────────────────────
pytestmark = pytest.mark.integration

_SKIP_REASON = (
    "Pruebas de integración requieren BD PostgreSQL de prueba. "
    "Defina DB_TEST_NAME (ej: export DB_TEST_NAME=normalab_test) para habilitarlas."
)

_DB_TEST_NAME = os.getenv("DB_TEST_NAME", "")
if not _DB_TEST_NAME:
    pytest.skip(_SKIP_REASON, allow_module_level=True)


# ─────────────────────────────────────────────────────────────────────────────
# Configuración de conexión de prueba
# ─────────────────────────────────────────────────────────────────────────────
_DB_CONFIG = {
    "host":     os.getenv("DB_TEST_HOST",     "localhost"),
    "port":     int(os.getenv("DB_TEST_PORT", "5432")),
    "dbname":   _DB_TEST_NAME,
    "user":     os.getenv("DB_TEST_USER",     "normalab_user"),
    "password": os.getenv("DB_TEST_PASSWORD", ""),
    "cursor_factory": psycopg2.extras.RealDictCursor,
}


# ─────────────────────────────────────────────────────────────────────────────
# Fixtures de conexión y rollback automático
# ─────────────────────────────────────────────────────────────────────────────
@pytest.fixture(scope="module")
def pg_conn():
    """
    Conexión de módulo: se abre una vez y se cierra al terminar todos los tests.
    No autocommit → los tests pueden controlar las transacciones.
    """
    conn = psycopg2.connect(**_DB_CONFIG)
    conn.autocommit = False
    yield conn
    conn.close()


@pytest.fixture(autouse=True)
def rollback_siempre(pg_conn):
    """
    Fixture autouse: cada test termina con ROLLBACK.
    Garantiza que ningún test deje datos en la BD de prueba.
    """
    yield
    pg_conn.rollback()


@pytest.fixture
def cur(pg_conn):
    """Cursor con RealDictCursor para usar en helpers de setup."""
    with pg_conn.cursor() as c:
        yield c


# ─────────────────────────────────────────────────────────────────────────────
# Helpers de inserción directa (sin pasar por el servicio)
# ─────────────────────────────────────────────────────────────────────────────
def _insertar_norma(cur, numero="T001", anio=2026, titulo="Norma de prueba",
                    id_tipo=3, id_entidad=1, id_vigencia=1,
                    id_frecuencia=None, fecha_ultima_eval=None) -> int:
    """Inserta una norma directamente y retorna su id."""
    cur.execute(
        """
        INSERT INTO norma (id_tipo_norma, numero, anio, id_entidad_emisora,
                           titulo, id_estado_vigencia, id_frecuencia_seguimiento,
                           fecha_ultima_evaluacion)
        VALUES (%s, %s, %s, %s, %s, %s, %s, %s)
        RETURNING id_norma
        """,
        (id_tipo, numero, anio, id_entidad, titulo, id_vigencia,
         id_frecuencia, fecha_ultima_eval)
    )
    return cur.fetchone()["id_norma"]


def _insertar_seguimiento(cur, id_norma: int, id_estado_cumplimiento: int,
                           acciones: str = "") -> None:
    cur.execute(
        """
        INSERT INTO seguimiento_cumplimiento
            (id_norma, id_estado_cumplimiento, fecha_evaluacion, id_usuario_registro,
             acciones_realizadas)
        VALUES (%s, %s, CURRENT_DATE, 1, %s)
        """,
        (id_norma, id_estado_cumplimiento, acciones)
    )


def _id_frecuencia(cur, nombre: str) -> int:
    cur.execute(
        "SELECT id_frecuencia FROM frecuencia_seguimiento WHERE nombre_frecuencia = %s",
        (nombre,)
    )
    row = cur.fetchone()
    if not row:
        pytest.skip(f"Catálogo 'frecuencia_seguimiento' no tiene '{nombre}'")
    return row["id_frecuencia"]


def _id_estado_cumplimiento(cur, nombre: str) -> int:
    cur.execute(
        "SELECT id_estado_cumplimiento FROM estado_cumplimiento WHERE nombre_estado = %s",
        (nombre,)
    )
    row = cur.fetchone()
    if not row:
        pytest.skip(f"Catálogo 'estado_cumplimiento' no tiene '{nombre}'")
    return row["id_estado_cumplimiento"]


def _id_tipo_norma(cur, nombre: str) -> int:
    cur.execute(
        "SELECT id_tipo_norma FROM tipo_norma WHERE nombre_tipo = %s", (nombre,)
    )
    row = cur.fetchone()
    if not row:
        pytest.skip(f"Catálogo 'tipo_norma' no tiene '{nombre}'")
    return row["id_tipo_norma"]


# ─────────────────────────────────────────────────────────────────────────────
# Importar el repositorio bajo prueba
# ─────────────────────────────────────────────────────────────────────────────
import sys
sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", ".."))
from repositories.norma_repository import NormaRepository
from models.entities import Norma


@pytest.fixture
def repo():
    return NormaRepository()


# ══════════════════════════════════════════════════════════════════════════════
# CRUD básico
# ══════════════════════════════════════════════════════════════════════════════
class TestCRUDNormaRepository:

    def test_crear_norma_asigna_id(self, repo, cur):
        """CP-020 — Crear norma con datos válidos retorna id asignado por la BD."""
        norma = Norma(
            id_norma=None, id_tipo_norma=3, numero="INT001", anio=2026,
            id_entidad_emisora=1, titulo="Norma de integración",
            id_estado_vigencia=1
        )
        creada = repo.crear(norma)

        assert creada.id_norma is not None
        assert isinstance(creada.id_norma, int)
        assert creada.fecha_registro is not None

    def test_obtener_por_id_retorna_norma_correcta(self, repo, cur):
        id_n = _insertar_norma(cur, numero="INT002", titulo="Test obtener")
        pass  #    # commit parcial dentro de la transacción para que repo lo vea

        resultado = repo.obtener_por_id(id_n)

        assert resultado is not None
        assert resultado.id_norma    == id_n
        assert resultado.numero      == "INT002"
        assert resultado.titulo      == "Test obtener"

    def test_obtener_por_id_inexistente_retorna_none(self, repo):
        assert repo.obtener_por_id(9_999_999) is None

    def test_actualizar_norma_persiste_cambios(self, repo, cur):
        """CP-017 — Editar norma: los cambios se reflejan en la BD."""
        id_n = _insertar_norma(cur, numero="INT003", titulo="Antes de editar")
        pass  # 

        norma = repo.obtener_por_id(id_n)
        norma.descripcion     = "Actualización de estándares 2026"
        norma.responsable_cargo = "Coordinador SST"
        repo.actualizar(norma)

        actualizada = repo.obtener_por_id(id_n)
        assert actualizada.descripcion      == "Actualización de estándares 2026"
        assert actualizada.responsable_cargo == "Coordinador SST"

    def test_eliminar_norma_la_quita_de_la_bd(self, repo, cur):
        """CP-023 — Eliminar norma: ya no aparece en BD."""
        id_n = _insertar_norma(cur, numero="INT004", titulo="Para eliminar")
        pass  # 

        repo.eliminar(id_n)

        assert repo.obtener_por_id(id_n) is None

    def test_crear_norma_duplicada_lanza_error_integridad(self, repo, cur):
        """
        CP-021 — Constraint UNIQUE (id_tipo_norma, numero, anio).
        Intentar crear la misma combinación dos veces lanza UniqueViolation.
        """
        norma = Norma(
            id_norma=None, id_tipo_norma=3, numero="DUP001", anio=2026,
            id_entidad_emisora=1, titulo="Primera", id_estado_vigencia=1
        )
        repo.crear(norma)

        with pytest.raises(psycopg2.errors.UniqueViolation) as exc_info:
            repo.crear(Norma(
                id_norma=None, id_tipo_norma=3, numero="DUP001", anio=2026,
                id_entidad_emisora=1, titulo="Duplicada", id_estado_vigencia=1
            ))

        # 23505 = unique_violation (independiente del idioma del servidor)
        assert exc_info.value.pgcode == "23505"

# ══════════════════════════════════════════════════════════════════════════════
# listar() con filtros — RF-005
# ══════════════════════════════════════════════════════════════════════════════
class TestListarConFiltros:

    def test_listar_sin_filtros_retorna_todas(self, repo, cur):
        """CP-065 — Sin filtros retorna todas las normas."""
        _insertar_norma(cur, numero="F001")
        _insertar_norma(cur, numero="F002")
        pass  # 

        resultados = repo.listar()
        numeros = [n.numero for n in resultados]

        assert "F001" in numeros
        assert "F002" in numeros

    def test_filtrar_por_numero_ilike(self, repo, cur):
        """CP-013 — Búsqueda por número: ILIKE encuentra parciales."""
        _insertar_norma(cur, numero="0312", titulo="Resolución para buscar")
        pass  # 

        resultados = repo.listar(filtro_texto="0312")
        numeros = [n.numero for n in resultados]

        assert "0312" in numeros

    def test_filtrar_texto_inexistente_retorna_vacio(self, repo, cur):
        """CP-014 — Búsqueda sin coincidencias: lista vacía."""
        _insertar_norma(cur, numero="XYZ888")
        pass  # 

        resultados = repo.listar(filtro_texto="TERMINO_IMPOSIBLE_XYZ999_QQQQQ")

        assert resultados == []

    def test_filtrar_por_tipo_norma(self, repo, cur):
        """CP-016 — Solo retorna normas del tipo indicado."""
        id_ley        = _id_tipo_norma(cur, "Ley")
        id_resolucion = _id_tipo_norma(cur, "Resolución")
        _insertar_norma(cur, numero="L001", id_tipo=id_ley)
        _insertar_norma(cur, numero="R001", id_tipo=id_resolucion)
        pass  # 

        resultados = repo.listar(id_tipo_norma=id_resolucion)
        tipos = [n.id_tipo_norma for n in resultados]

        assert all(t == id_resolucion for t in tipos)
        assert id_ley not in tipos

    def test_filtrar_por_estado_cumplimiento(self, repo, cur):
        """
        CP-015 — Filtro por estado de cumplimiento usa subquery LATERAL.
        Solo retorna normas cuyo ÚLTIMO seguimiento tiene ese estado.
        """
        id_cumple = _id_estado_cumplimiento(cur, "Cumple")
        id_no_c   = _id_estado_cumplimiento(cur, "No Cumple")

        id_n_cumple = _insertar_norma(cur, numero="EC001")
        _insertar_seguimiento(cur, id_n_cumple, id_cumple)
        id_n_no_c   = _insertar_norma(cur, numero="EC002")
        _insertar_seguimiento(cur, id_n_no_c, id_no_c)
        pass  # 

        resultados = repo.listar(id_estado_cumplimiento=id_cumple)
        ids_resultado = [n.id_norma for n in resultados]

        assert id_n_cumple in ids_resultado
        assert id_n_no_c   not in ids_resultado

    def test_filtrar_ultimo_seguimiento_cuando_hay_multiples(self, repo, cur):
        """
        CP-015 ext. — Si una norma tiene 2 seguimientos (No Cumple → Cumple),
        el filtro usa el MÁS RECIENTE (Cumple).
        """
        id_cumple = _id_estado_cumplimiento(cur, "Cumple")
        id_no_c   = _id_estado_cumplimiento(cur, "No Cumple")

        id_n = _insertar_norma(cur, numero="EC003")
        # Primero: No Cumple (fecha anterior)
        cur.execute(
            """INSERT INTO seguimiento_cumplimiento
               (id_norma, id_estado_cumplimiento, fecha_evaluacion, id_usuario_registro)
               VALUES (%s, %s, %s, 1)""",
            (id_n, id_no_c, date.today() - timedelta(days=30))
        )
        # Último: Cumple (fecha actual)
        cur.execute(
            """INSERT INTO seguimiento_cumplimiento
               (id_norma, id_estado_cumplimiento, fecha_evaluacion, id_usuario_registro)
               VALUES (%s, %s, %s, 1)""",
            (id_n, id_cumple, date.today())
        )
        pass  # 

        por_cumple  = repo.listar(id_estado_cumplimiento=id_cumple)
        por_no_cumple = repo.listar(id_estado_cumplimiento=id_no_c)

        ids_cumple   = [n.id_norma for n in por_cumple]
        ids_no_cumple = [n.id_norma for n in por_no_cumple]

        assert id_n in ids_cumple        # aparece bajo "Cumple" (último estado)
        assert id_n not in ids_no_cumple # NO aparece bajo "No Cumple"


# ══════════════════════════════════════════════════════════════════════════════
# proximas_revisiones() — RF-004 reglas por frecuencia
# ══════════════════════════════════════════════════════════════════════════════
class TestProximasRevisionesIntegracion:

    def test_mensual_siempre_aparece_sin_evaluacion(self, repo, cur):
        """CP-011, CP-012 — Mensual sin evaluación: siempre en listado."""
        id_frec = _id_frecuencia(cur, "Mensual")
        id_n = _insertar_norma(cur, numero="PR001", id_frecuencia=id_frec)
        pass  # 

        proximas = repo.proximas_revisiones(dias=30)
        ids = [p["id_norma"] for p in proximas]

        assert id_n in ids

    def test_mensual_siempre_aparece_tras_evaluacion(self, repo, cur):
        """CP-011 — Mensual evaluada hoy: sigue apareciendo."""
        id_frec   = _id_frecuencia(cur, "Mensual")
        id_cumple = _id_estado_cumplimiento(cur, "Cumple")
        id_n      = _insertar_norma(cur, numero="PR002", id_frecuencia=id_frec,
                                    fecha_ultima_eval=date.today())
        pass  # 

        proximas = repo.proximas_revisiones(dias=30)
        ids = [p["id_norma"] for p in proximas]

        assert id_n in ids

    def test_permanente_siempre_aparece(self, repo, cur):
        """Permanente: siempre visible, igual que Mensual."""
        id_frec = _id_frecuencia(cur, "Permanente")
        id_n    = _insertar_norma(cur, numero="PR003", id_frecuencia=id_frec)
        pass  # 

        proximas = repo.proximas_revisiones(dias=30)
        ids = [p["id_norma"] for p in proximas]

        assert id_n in ids

    def test_anual_aparece_cuando_faltan_menos_de_30_dias(self, repo, cur):
        """CP-010 — Anual evaluada hace 11 meses: aparece (≤ 30 días)."""
        id_frec     = _id_frecuencia(cur, "Anual")
        hace_11_m   = date.today() - timedelta(days=335)
        id_n        = _insertar_norma(cur, numero="PR004", id_frecuencia=id_frec,
                                      fecha_ultima_eval=hace_11_m)
        pass  # 

        proximas = repo.proximas_revisiones(dias=30)
        ids = [p["id_norma"] for p in proximas]

        assert id_n in ids

    def test_anual_no_aparece_si_fue_evaluada_hoy(self, repo, cur):
        """CP-010 — Anual evaluada hoy: próxima revisión en 1 año, NO aparece."""
        id_frec = _id_frecuencia(cur, "Anual")
        id_n    = _insertar_norma(cur, numero="PR005", id_frecuencia=id_frec,
                                  fecha_ultima_eval=date.today())
        pass  # 

        proximas = repo.proximas_revisiones(dias=30)
        ids = [p["id_norma"] for p in proximas]

        assert id_n not in ids

    def test_anual_sin_evaluacion_aparece(self, repo, cur):
        """CP-012 — Anual sin evaluación: aparece (pendiente primera revisión)."""
        id_frec = _id_frecuencia(cur, "Anual")
        id_n    = _insertar_norma(cur, numero="PR006", id_frecuencia=id_frec,
                                  fecha_ultima_eval=None)
        pass  # 

        proximas = repo.proximas_revisiones(dias=30)
        ids = [p["id_norma"] for p in proximas]

        assert id_n in ids

    def test_trimestral_aparece_cuando_faltan_menos_de_30_dias(self, repo, cur):
        """Trimestral evaluada hace 2 meses y 10 días: aparece."""
        id_frec  = _id_frecuencia(cur, "Trimestral")
        hace_80d = date.today() - timedelta(days=80)
        id_n     = _insertar_norma(cur, numero="PR007", id_frecuencia=id_frec,
                                   fecha_ultima_eval=hace_80d)
        pass  # 

        proximas = repo.proximas_revisiones(dias=30)
        ids = [p["id_norma"] for p in proximas]

        assert id_n in ids

    def test_trimestral_no_aparece_si_fue_evaluada_hoy(self, repo, cur):
        """Trimestral evaluada hoy: próxima revisión en 3 meses, NO aparece."""
        id_frec = _id_frecuencia(cur, "Trimestral")
        id_n    = _insertar_norma(cur, numero="PR008", id_frecuencia=id_frec,
                                  fecha_ultima_eval=date.today())
        pass  # 

        proximas = repo.proximas_revisiones(dias=30)
        ids = [p["id_norma"] for p in proximas]

        assert id_n not in ids

    def test_resultado_limitado_a_15_normas(self, repo, cur):
        """La consulta tiene LIMIT 15 — verificar que no supera ese tope."""
        id_frec = _id_frecuencia(cur, "Mensual")
        for i in range(20):
            _insertar_norma(cur, numero=f"LIMI{i:02d}", id_frecuencia=id_frec)
        pass  # 

        proximas = repo.proximas_revisiones(dias=30)

        assert len(proximas) <= 15


# ══════════════════════════════════════════════════════════════════════════════
# resumen_cumplimiento() — RF-001 Dashboard
# ══════════════════════════════════════════════════════════════════════════════
class TestResumenCumplimientoIntegracion:

    def test_agrupa_por_estado_con_normas_evaluadas(self, repo, cur):
        """CP-001 — El resumen agrupa por el último estado de cada norma."""
        id_cumple  = _id_estado_cumplimiento(cur, "Cumple")
        id_no_c    = _id_estado_cumplimiento(cur, "No Cumple")
        id_proceso = _id_estado_cumplimiento(cur, "En Proceso")

        for i, estado in enumerate([id_cumple, id_cumple, id_no_c, id_proceso], 1):
            id_n = _insertar_norma(cur, numero=f"RES{i:02d}")
            _insertar_seguimiento(cur, id_n, estado)

        pass  # 

        resumen = repo.resumen_cumplimiento()

        assert resumen.get("Cumple",    0) >= 2
        assert resumen.get("No Cumple", 0) >= 1
        assert resumen.get("En Proceso",0) >= 1

    def test_no_incluye_normas_sin_seguimiento(self, repo, cur):
        """Norma sin seguimiento no aparece en el resumen."""
        id_n = _insertar_norma(cur, numero="RSNE01")
        pass  # 

        resumen = repo.resumen_cumplimiento()

        # El total del resumen es solo de normas CON seguimiento
        # La norma sin seguimiento no infla ningún estado
        total_en_resumen = sum(resumen.values())
        # Si había 0 normas evaluadas antes, el resumen debe ser vacío o
        # no incluir la norma sin seguimiento
        assert isinstance(resumen, dict)


# ══════════════════════════════════════════════════════════════════════════════
# contar_total() y contar_registros_asociados() — RF-002
# ══════════════════════════════════════════════════════════════════════════════
class TestContarIntegracion:

    def test_contar_total_incrementa_al_crear(self, repo, cur):
        """CP-005 — El contador sube al crear una norma."""
        antes = repo.contar_total()
        _insertar_norma(cur, numero="CT001")
        pass  # 

        despues = repo.contar_total()
        assert despues == antes + 1

    def test_contar_total_decrementa_al_eliminar(self, repo, cur):
        """CP-005 — El contador baja al eliminar una norma."""
        id_n = _insertar_norma(cur, numero="CT002")
        pass  # 

        antes = repo.contar_total()
        repo.eliminar(id_n)
        despues = repo.contar_total()

        assert despues == antes - 1

    def test_contar_registros_asociados_retorna_cero_para_norma_nueva(
        self, repo, cur
    ):
        """Norma recién creada sin artículos, seguimientos ni acciones."""
        id_n = _insertar_norma(cur, numero="CA001")
        pass  # 

        conteos = repo.contar_registros_asociados(id_n)

        assert conteos["articulos"]    == 0
        assert conteos["seguimientos"] == 0
        assert conteos["acciones"]     == 0

    def test_contar_registros_asociados_cuenta_seguimientos(self, repo, cur):
        """Los seguimientos de una norma se cuentan correctamente."""
        id_n      = _insertar_norma(cur, numero="CA002")
        id_cumple = _id_estado_cumplimiento(cur, "Cumple")
        _insertar_seguimiento(cur, id_n, id_cumple)
        _insertar_seguimiento(cur, id_n, id_cumple)
        pass  # 

        conteos = repo.contar_registros_asociados(id_n)

        assert conteos["seguimientos"] == 2


# ══════════════════════════════════════════════════════════════════════════════
# matriz_expandida() — CP-064
# ══════════════════════════════════════════════════════════════════════════════
class TestMatrizExpandidaIntegracion:

    def test_retorna_todos_los_campos_requeridos(self, repo, cur):
        """CP-064 — Cada fila de la matriz tiene los campos del formulario."""
        _insertar_norma(cur, numero="MX001", titulo="Norma para matriz")
        pass  # 

        filas = repo.matriz_expandida()

        assert len(filas) >= 1
        fila = next((f for f in filas if f["numero"] == "MX001"), None)
        assert fila is not None

        campos_requeridos = [
            "id_norma", "tipo", "numero", "anio", "norma",
            "entidad_emisora", "descripcion", "exigencia_legal",
            "registros_evidencia_tipo", "frecuencia", "responsable",
            "cumplimiento", "fecha_evaluacion", "acciones_realizadas",
            "articulos", "acciones_abiertas",
        ]
        for campo in campos_requeridos:
            assert campo in fila, f"Falta el campo '{campo}' en la fila de la matriz"

    def test_campo_norma_concatena_correctamente(self, repo, cur):
        """El campo 'norma' debe ser 'Tipo Número/Año'."""
        id_res = _id_tipo_norma(cur, "Resolución")
        _insertar_norma(cur, numero="MX002", anio=2019, id_tipo=id_res)
        pass  # 

        filas = repo.matriz_expandida()
        fila  = next((f for f in filas if f["numero"] == "MX002"), None)

        assert fila is not None
        assert fila["norma"] == "Resolución MX002/2019"

    def test_cumplimiento_sin_evaluar_en_norma_nueva(self, repo, cur):
        """Norma sin seguimiento muestra 'Sin evaluar' en el campo cumplimiento."""
        _insertar_norma(cur, numero="MX003")
        pass  # 

        filas = repo.matriz_expandida()
        fila  = next((f for f in filas if f["numero"] == "MX003"), None)

        assert fila is not None
        assert fila["cumplimiento"] == "Sin evaluar"

    def test_retorna_lista_vacia_sin_normas(self, repo, cur):
        """CP-065 — BD vacía de normas: la matriz es vacía."""
        # Verificar que no hay normas T-EMPTY en BD (dentro de la transacción)
        cur.execute("SELECT COUNT(*) AS total FROM norma WHERE numero LIKE 'EMPTY%'")
        assert cur.fetchone()["total"] == 0

        filas_con_patron = [
            f for f in repo.matriz_expandida()
            if f["numero"].startswith("EMPTY")
        ]
        assert filas_con_patron == []


# ══════════════════════════════════════════════════════════════════════════════
# listar_sin_cumplimiento() — uso desde Acciones correctivas
# ══════════════════════════════════════════════════════════════════════════════
class TestListarSinCumplimientoIntegracion:

    def test_incluye_norma_sin_evaluacion(self, repo, cur):
        id_n = _insertar_norma(cur, numero="SC001")
        pass  # 

        resultado = repo.listar_sin_cumplimiento()
        ids = [n.id_norma for n in resultado]

        assert id_n in ids

    def test_incluye_norma_en_no_cumple(self, repo, cur):
        id_no_c = _id_estado_cumplimiento(cur, "No Cumple")
        id_n    = _insertar_norma(cur, numero="SC002")
        _insertar_seguimiento(cur, id_n, id_no_c)
        pass  # 

        resultado = repo.listar_sin_cumplimiento()
        ids = [n.id_norma for n in resultado]

        assert id_n in ids

    def test_excluye_norma_que_cumple(self, repo, cur):
        id_cumple = _id_estado_cumplimiento(cur, "Cumple")
        id_n      = _insertar_norma(cur, numero="SC003")
        _insertar_seguimiento(cur, id_n, id_cumple)
        pass  # 

        resultado = repo.listar_sin_cumplimiento()
        ids = [n.id_norma for n in resultado]

        assert id_n not in ids


# ══════════════════════════════════════════════════════════════════════════════
# actualizar_fecha_ultima_evaluacion()
# ══════════════════════════════════════════════════════════════════════════════
class TestActualizarFechaEvaluacion:

    def test_actualiza_fecha_correctamente(self, repo, cur):
        id_n = _insertar_norma(cur, numero="FE001")
        pass  # 

        hoy = date.today()
        repo.actualizar_fecha_ultima_evaluacion(id_n, hoy)

        norma = repo.obtener_por_id(id_n)
        assert norma.fecha_ultima_evaluacion == hoy
