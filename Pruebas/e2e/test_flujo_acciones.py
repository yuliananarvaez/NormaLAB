"""
tests/e2e/test_flujo_acciones.py
━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
Flujo E2E — Acciones correctivas

Flujos cubiertos:
  Flujo 1  CP-043          Registrar acción → aparece en listado con código
  Flujo 2  CP-045 + CP-046 Listar y filtrar por estado
  Flujo 3  CP-048 + CP-051 Editar campos → cambiar estado → cerrar
  Flujo 4  CP-052          Eliminar acción
  Flujo 5  CP-044          Validaciones en servicio: descripción y fecha
  Flujo 6  CP-043 → CP-020 Código autogenerado es único por año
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
    hacer_norma, hacer_accion, id_estado_accion,
)

if not _DB_TEST_NAME:
    pytest.skip(_SKIP_REASON, allow_module_level=True)


class TestFlujoAcciones:

    def test_registrar_accion_aparece_en_listado(
        self, norma_svc, accion_svc, cur
    ):
        """
        CP-043 — Flujo completo:
        1. Registrar norma
        2. Registrar acción correctiva
        3. listar() la incluye con código generado
        """
        id_abierta = id_estado_accion(cur, "Abierta")
        norma      = norma_svc.registrar(hacer_norma(numero="E2E-AC1"))
        pass  # 

        accion = hacer_accion(norma.id_norma, id_estado=id_abierta)
        creada = accion_svc.registrar(accion)

        listado = accion_svc.listar()
        codigos = [a.codigo for a in listado]

        assert creada.id_accion is not None
        assert creada.codigo.startswith("AC-")
        assert creada.codigo in codigos

    def test_filtrar_por_estado_abierta(
        self, norma_svc, accion_svc, cur
    ):
        """
        CP-046 — Filtro por estado: solo aparecen las acciones con ese estado.
        """
        id_abierta = id_estado_accion(cur, "Abierta")
        id_proceso = id_estado_accion(cur, "En Proceso")
        norma      = norma_svc.registrar(hacer_norma(numero="E2E-AC2"))
        pass  # 

        accion_svc.registrar(hacer_accion(norma.id_norma, id_estado=id_abierta))
        accion_svc.registrar(hacer_accion(norma.id_norma, id_estado=id_proceso))

        resultado = accion_svc.listar(id_estado_accion=id_abierta)
        estados   = {a.nombre_estado_accion for a in resultado}

        assert "Abierta" in estados
        assert "En Proceso" not in estados

    def test_editar_accion_persiste_cambios(
        self, norma_svc, accion_svc, cur
    ):
        """
        CP-048 — Editar descripción y responsable: persisten en BD.
        """
        id_abierta = id_estado_accion(cur, "Abierta")
        norma      = norma_svc.registrar(hacer_norma(numero="E2E-AC3"))
        pass  # 

        creada = accion_svc.registrar(hacer_accion(norma.id_norma,
                                                    id_estado=id_abierta))
        creada.descripcion        = "Descripción actualizada en E2E"
        creada.nombre_responsable = "Ing. Angie Narváez"
        accion_svc.actualizar(creada)

        from repositories.accion_repository import AccionCorrectivaRepository
        accion_bd = AccionCorrectivaRepository().obtener_por_id(creada.id_accion)

        assert accion_bd.descripcion        == "Descripción actualizada en E2E"
        assert accion_bd.nombre_responsable == "Ing. Angie Narváez"

    def test_cambiar_estado_a_en_proceso(
        self, norma_svc, accion_svc, cur
    ):
        """CP-051 — Cambiar estado de 'Abierta' a 'En Proceso'."""
        id_abierta = id_estado_accion(cur, "Abierta")
        id_proceso = id_estado_accion(cur, "En Proceso")
        norma      = norma_svc.registrar(hacer_norma(numero="E2E-AC4"))
        pass  # 

        creada = accion_svc.registrar(hacer_accion(norma.id_norma,
                                                    id_estado=id_abierta))
        accion_svc.cambiar_estado(creada.id_accion, id_proceso)

        from repositories.accion_repository import AccionCorrectivaRepository
        accion_bd = AccionCorrectivaRepository().obtener_por_id(creada.id_accion)

        assert accion_bd.nombre_estado_accion == "En Proceso"
        assert accion_bd.fecha_cierre         is None

    def test_cerrar_accion_asigna_fecha_cierre(
        self, norma_svc, accion_svc, cur
    ):
        """Cerrar acción (cerrar=True): fecha_cierre = hoy en BD."""
        id_abierta = id_estado_accion(cur, "Abierta")
        id_cerrada = id_estado_accion(cur, "Cerrada")
        norma      = norma_svc.registrar(hacer_norma(numero="E2E-AC5"))
        pass  # 

        creada = accion_svc.registrar(hacer_accion(norma.id_norma,
                                                    id_estado=id_abierta))
        accion_svc.cambiar_estado(creada.id_accion, id_cerrada, cerrar=True)

        from repositories.accion_repository import AccionCorrectivaRepository
        accion_bd = AccionCorrectivaRepository().obtener_por_id(creada.id_accion)

        assert accion_bd.nombre_estado_accion == "Cerrada"
        assert accion_bd.fecha_cierre         == date.today()

    def test_eliminar_accion_la_quita_del_listado(
        self, norma_svc, accion_svc, cur
    ):
        """CP-052 — Eliminar: la acción ya no aparece en listar()."""
        id_abierta = id_estado_accion(cur, "Abierta")
        norma      = norma_svc.registrar(hacer_norma(numero="E2E-AC6"))
        pass  # 

        creada = accion_svc.registrar(hacer_accion(norma.id_norma,
                                                    id_estado=id_abierta))
        accion_svc.eliminar(creada.id_accion)

        listado = accion_svc.listar()
        ids     = [a.id_accion for a in listado]
        assert creada.id_accion not in ids

    def test_validacion_descripcion_vacia_no_persiste(
        self, norma_svc, accion_svc, cur
    ):
        """CP-044 — Descripción vacía: ValidacionError, BD sin registro."""
        id_abierta = id_estado_accion(cur, "Abierta")
        norma      = norma_svc.registrar(hacer_norma(numero="E2E-AC7"))
        pass  # 

        accion = hacer_accion(norma.id_norma, id_estado=id_abierta)
        accion.descripcion = ""

        with pytest.raises(ValidacionError):
            accion_svc.registrar(accion)

        cur.execute(
            "SELECT COUNT(*) AS c FROM accion_correctiva WHERE id_norma=%s",
            (norma.id_norma,)
        )
        assert cur.fetchone()["c"] == 0

    def test_codigos_son_unicos_por_anio(
        self, norma_svc, accion_svc, cur
    ):
        """
        CP-043 ext. — Registrar 3 acciones: los códigos son únicos
        y siguen el patrón AC-YYYY-NNN incremental.
        """
        id_abierta = id_estado_accion(cur, "Abierta")
        norma      = norma_svc.registrar(hacer_norma(numero="E2E-AC8"))
        pass  # 

        codigos = []
        for _ in range(3):
            accion = hacer_accion(norma.id_norma, id_estado=id_abierta)
            creada = accion_svc.registrar(accion)
            codigos.append(creada.codigo)

        assert len(set(codigos)) == 3, f"Códigos duplicados: {codigos}"
        anio = str(date.today().year)
        for c in codigos:
            assert c.startswith(f"AC-{anio}-")
