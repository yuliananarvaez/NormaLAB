"""
tests/e2e/test_flujo_cumplimiento.py
━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
Flujo E2E — Seguimiento de cumplimiento

Flujos cubiertos:
  Flujo 1  CP-020 → CP-026  Registrar norma → agregar seguimiento
                             → verificar historial y Dashboard
  Flujo 2  CP-026 → CP-028  Agregar varios seguimientos → historial ordenado
  Flujo 3  CP-027           Fecha futura bloqueada en capa de servicio
  Flujo 4  CP-026 → CP-001  Seguimiento actualiza resumen de cumplimiento
  Flujo 5  CP-026 → CP-004  Seguimiento actualiza fecha_ultima_evaluacion
  Flujo 6  CP-010           Norma Anual evaluada hoy: desaparece de proximas
━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
"""
import os
import sys
import pytest

sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", ".."))
pytestmark = pytest.mark.e2e

from datetime import date, timedelta
from services.norma_service import ValidacionError
from tests.e2e.conftest_e2e import (
    _SKIP_REASON, _DB_TEST_NAME,
    hacer_norma, hacer_seguimiento, id_estado_cumplimiento,
)

if not _DB_TEST_NAME:
    pytest.skip(_SKIP_REASON, allow_module_level=True)


# ══════════════════════════════════════════════════════════════════════════════
# Flujo 1 — CP-020 + CP-026: Registrar norma → agregar seguimiento
# ══════════════════════════════════════════════════════════════════════════════
class TestFlujoRegistrarSeguimiento:

    def test_registrar_seguimiento_aparece_en_historial(
        self, norma_svc, cumpl_svc, cur
    ):
        """
        CP-026 — Flujo completo:
        1. Registrar norma
        2. Agregar seguimiento 'Cumple'
        3. historial() lo contiene
        4. obtener_ultimo() retorna el estado correcto
        """
        id_cumple = id_estado_cumplimiento(cur, "Cumple")
        norma     = norma_svc.registrar(hacer_norma(numero="E2E-CU1"))
        pass  # 

        seg = hacer_seguimiento(norma.id_norma, id_estado=id_cumple,
                                 acciones_realizadas="Auditoría interna completada")
        cumpl_svc.registrar_seguimiento(seg)

        historial = cumpl_svc.historial(norma.id_norma)
        ultimo    = cumpl_svc.obtener_ultimo(norma.id_norma)

        assert len(historial) == 1
        assert ultimo is not None
        assert ultimo.nombre_estado_cumplimiento == "Cumple"
        assert ultimo.acciones_realizadas        == "Auditoría interna completada"

    def test_registrar_seguimiento_sin_norma_seleccionada(
        self, cumpl_svc, cur
    ):
        """
        CP-027 — Sin norma: el servicio no lanza excepción por id_norma=0
        (ese control lo hace la UI). Lo que sí valida es la fecha futura.
        Verificar que la BD no acepta registros sin la FK válida.
        """
        seg = hacer_seguimiento(id_norma=99_999_999, id_estado=1)

        with pytest.raises(Exception):
            cumpl_svc.registrar_seguimiento(seg)

    def test_responsable_asignado_persiste(
        self, norma_svc, cumpl_svc, cur
    ):
        """El campo nombre_responsable se guarda y recupera correctamente."""
        id_cumple = id_estado_cumplimiento(cur, "Cumple")
        norma     = norma_svc.registrar(hacer_norma(numero="E2E-CU2"))
        pass  # 

        seg = hacer_seguimiento(norma.id_norma, id_estado=id_cumple,
                                 nombre_responsable="Coordinadora Luisa Morales")
        cumpl_svc.registrar_seguimiento(seg)

        ultimo = cumpl_svc.obtener_ultimo(norma.id_norma)

        assert ultimo.nombre_responsable == "Coordinadora Luisa Morales"


# ══════════════════════════════════════════════════════════════════════════════
# Flujo 2 — CP-028: Múltiples seguimientos → historial correcto
# ══════════════════════════════════════════════════════════════════════════════
class TestFlujoHistorial:

    def test_historial_muestra_todos_los_seguimientos_en_orden(
        self, norma_svc, cumpl_svc, cur
    ):
        """
        CP-028 — Tres seguimientos registrados en distintas fechas.
        El historial los muestra todos, ordenados de más reciente a más antiguo.
        """
        id_cumple  = id_estado_cumplimiento(cur, "Cumple")
        id_no_c    = id_estado_cumplimiento(cur, "No Cumple")
        id_proceso = id_estado_cumplimiento(cur, "En Proceso")
        norma      = norma_svc.registrar(hacer_norma(numero="E2E-HIS1"))
        pass  # 

        hoy = date.today()
        for estado, dias in [(id_no_c, -60), (id_proceso, -30), (id_cumple, 0)]:
            seg = hacer_seguimiento(norma.id_norma, id_estado=estado,
                                     fecha_evaluacion=hoy + timedelta(days=dias))
            cumpl_svc.registrar_seguimiento(seg)

        historial = cumpl_svc.historial(norma.id_norma)
        fechas    = [s.fecha_evaluacion for s in historial]

        assert len(historial) == 3
        assert fechas == sorted(fechas, reverse=True)

    def test_ultimo_seguimiento_es_el_mas_reciente(
        self, norma_svc, cumpl_svc, cur
    ):
        """obtener_ultimo() retorna el de mayor fecha, no el primero insertado."""
        id_no_c   = id_estado_cumplimiento(cur, "No Cumple")
        id_cumple = id_estado_cumplimiento(cur, "Cumple")
        norma     = norma_svc.registrar(hacer_norma(numero="E2E-HIS2"))
        pass  # 

        hoy = date.today()
        cumpl_svc.registrar_seguimiento(
            hacer_seguimiento(norma.id_norma, id_estado=id_no_c,
                               fecha_evaluacion=hoy - timedelta(days=30))
        )
        cumpl_svc.registrar_seguimiento(
            hacer_seguimiento(norma.id_norma, id_estado=id_cumple,
                               fecha_evaluacion=hoy)
        )

        ultimo = cumpl_svc.obtener_ultimo(norma.id_norma)

        assert ultimo.nombre_estado_cumplimiento == "Cumple"

    def test_eliminar_seguimiento_lo_quita_del_historial(
        self, norma_svc, cumpl_svc, cur
    ):
        """Eliminar un seguimiento lo borra del historial."""
        id_cumple = id_estado_cumplimiento(cur, "Cumple")
        norma     = norma_svc.registrar(hacer_norma(numero="E2E-HIS3"))
        pass  # 

        seg    = hacer_seguimiento(norma.id_norma, id_estado=id_cumple)
        creado = cumpl_svc.registrar_seguimiento(seg)

        cumpl_svc.eliminar_seguimiento(creado.id_seguimiento)
        historial = cumpl_svc.historial(norma.id_norma)

        assert all(s.id_seguimiento != creado.id_seguimiento for s in historial)


# ══════════════════════════════════════════════════════════════════════════════
# Flujo 3 — CP-027: Fecha futura bloqueada
# ══════════════════════════════════════════════════════════════════════════════
class TestFlujoFechaFutura:

    def test_fecha_futura_lanza_validacion_error(
        self, norma_svc, cumpl_svc, cur
    ):
        """
        CP-027 — La fecha de evaluación no puede ser futura.
        El servicio lo detecta antes de llegar a la BD.
        """
        id_cumple = id_estado_cumplimiento(cur, "Cumple")
        norma     = norma_svc.registrar(hacer_norma(numero="E2E-FF1"))
        pass  # 

        seg = hacer_seguimiento(norma.id_norma, id_estado=id_cumple,
                                 fecha_evaluacion=date.today() + timedelta(days=1))

        with pytest.raises(ValidacionError) as exc_info:
            cumpl_svc.registrar_seguimiento(seg)

        assert "futura" in str(exc_info.value).lower()

    def test_fecha_futura_no_persiste_en_bd(
        self, norma_svc, cumpl_svc, cur
    ):
        """Con fecha futura la BD queda sin el registro."""
        id_cumple = id_estado_cumplimiento(cur, "Cumple")
        norma     = norma_svc.registrar(hacer_norma(numero="E2E-FF2"))
        pass  # 

        seg = hacer_seguimiento(norma.id_norma, id_estado=id_cumple,
                                 fecha_evaluacion=date.today() + timedelta(days=5))

        with pytest.raises(ValidacionError):
            cumpl_svc.registrar_seguimiento(seg)

        historial = cumpl_svc.historial(norma.id_norma)
        assert len(historial) == 0


# ══════════════════════════════════════════════════════════════════════════════
# Flujo 4 — CP-001: Seguimiento actualiza resumen del Dashboard
# ══════════════════════════════════════════════════════════════════════════════
class TestFlujoDashboardCumplimiento:

    def test_seguimiento_actualiza_resumen_cumplimiento(
        self, norma_svc, cumpl_svc, cur
    ):
        """
        CP-001 + CP-026
        Dado: una norma sin seguimiento
        Cuando: se registra seguimiento 'Cumple'
        Entonces: resumen_cumplimiento() incluye 'Cumple' con conteo ≥ 1
        """
        id_cumple = id_estado_cumplimiento(cur, "Cumple")
        norma     = norma_svc.registrar(hacer_norma(numero="E2E-DB1"))
        pass  # 

        seg = hacer_seguimiento(norma.id_norma, id_estado=id_cumple)
        cumpl_svc.registrar_seguimiento(seg)

        resumen = norma_svc.resumen_cumplimiento()

        assert resumen.get("Cumple", 0) >= 1


# ══════════════════════════════════════════════════════════════════════════════
# Flujo 5 — CP-020 + CP-004: Seguimiento actualiza fecha_ultima_evaluacion
# ══════════════════════════════════════════════════════════════════════════════
class TestFlujoFechaUltimaEvaluacion:

    def test_registrar_seguimiento_actualiza_fecha_en_norma(
        self, norma_svc, cumpl_svc, cur
    ):
        """
        CP-004 — Tras registrar un seguimiento, la norma queda con
        fecha_ultima_evaluacion = fecha del seguimiento.
        """
        id_cumple     = id_estado_cumplimiento(cur, "Cumple")
        norma         = norma_svc.registrar(hacer_norma(numero="E2E-FU1"))
        pass  # 

        fecha_eval = date.today() - timedelta(days=5)
        seg = hacer_seguimiento(norma.id_norma, id_estado=id_cumple,
                                 fecha_evaluacion=fecha_eval)
        cumpl_svc.registrar_seguimiento(seg)

        norma_actualizada = norma_svc.obtener_por_id(norma.id_norma)

        assert norma_actualizada.fecha_ultima_evaluacion == fecha_eval


# ══════════════════════════════════════════════════════════════════════════════
# Flujo 6 — CP-010: Norma Anual evaluada hoy no aparece en proximas revisiones
# ══════════════════════════════════════════════════════════════════════════════
class TestFlujoProximasRevisiones:

    def test_norma_anual_evaluada_hoy_desaparece_de_proximas(
        self, norma_svc, cumpl_svc, cur
    ):
        """
        CP-010 — La norma Anual tenía 'Sin evaluar' y aparecía en próximas.
        Tras el seguimiento de hoy: próxima revisión = hoy + 1 año → desaparece.
        """
        id_cumple = id_estado_cumplimiento(cur, "Cumple")
        norma     = norma_svc.registrar(hacer_norma(
            numero="E2E-PR1",
            id_frecuencia_seguimiento=4,   # Anual
        ))
        pass  # 

        # La norma sin evaluación debería aparecer
        antes = [r["id_norma"] for r in norma_svc.proximas_revisiones(30)]
        assert norma.id_norma in antes

        # Registrar seguimiento hoy
        seg = hacer_seguimiento(norma.id_norma, id_estado=id_cumple)
        cumpl_svc.registrar_seguimiento(seg)

        # Ahora NO debe aparecer (próxima revisión en 1 año)
        despues = [r["id_norma"] for r in norma_svc.proximas_revisiones(30)]
        assert norma.id_norma not in despues

    def test_norma_mensual_siempre_aparece_tras_seguimiento(
        self, norma_svc, cumpl_svc, cur
    ):
        """
        CP-011 — La norma Mensual debe SIEMPRE aparecer en próximas revisiones,
        incluso tras ser evaluada hoy.
        """
        id_cumple = id_estado_cumplimiento(cur, "Cumple")
        id_frec_mensual = None
        cur.execute(
            "SELECT id_frecuencia FROM frecuencia_seguimiento WHERE nombre_frecuencia='Mensual'"
        )
        row = cur.fetchone()
        if not row:
            pytest.skip("Frecuencia Mensual no encontrada")
        id_frec_mensual = row["id_frecuencia"]

        norma = norma_svc.registrar(hacer_norma(
            numero="E2E-PR2",
            id_frecuencia_seguimiento=id_frec_mensual,
        ))
        pass  # 

        seg = hacer_seguimiento(norma.id_norma, id_estado=id_cumple)
        cumpl_svc.registrar_seguimiento(seg)

        proximas = [r["id_norma"] for r in norma_svc.proximas_revisiones(30)]
        assert norma.id_norma in proximas
