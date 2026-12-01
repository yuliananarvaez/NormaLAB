"""
tests/e2e/test_flujo_articulos.py
━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
Flujo E2E — Artículos aplicables

Flujos cubiertos:
  Flujo 1  CP-029          Registrar → aparece en listado
  Flujo 2  CP-030          Duplicado → ValueError al usuario
  Flujo 3  CP-035 + CP-036 Registrar → actualizar estado
  Flujo 4  CP-038          Registrar → eliminar
  Flujo 5  CP-032 + CP-033 Listado con y sin registros
  Flujo 6  CP-034          Ver detalle: cantidad_evidencias refleja adjuntos
━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
"""
import os
import sys
import pytest

sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", ".."))
pytestmark = pytest.mark.e2e

from services.norma_service import ValidacionError
from tests.e2e.conftest_e2e import (
    _SKIP_REASON, _DB_TEST_NAME,
    hacer_norma, hacer_articulo, id_estado_cumplimiento,
)

if not _DB_TEST_NAME:
    pytest.skip(_SKIP_REASON, allow_module_level=True)


class TestFlujoArticulos:

    def test_registrar_articulo_aparece_en_listado(
        self, norma_svc, art_svc, cur
    ):
        """
        CP-029 — Flujo: registrar norma → registrar artículo → listar.
        El artículo aparece con número, descripción y estado correcto.
        """
        id_proceso = id_estado_cumplimiento(cur, "En Proceso")
        norma      = norma_svc.registrar(hacer_norma(numero="E2E-AR1"))
        pass  # 

        art    = hacer_articulo(norma.id_norma, numero="2.2.4.6.8",
                                 id_estado=id_proceso)
        creado = art_svc.registrar(art)

        listado = art_svc.listar_por_norma(norma.id_norma)
        numeros = [a.numero_articulo for a in listado]

        assert creado.id_articulo is not None
        assert "2.2.4.6.8" in numeros

    def test_registrar_articulo_duplicado_muestra_error_al_usuario(
        self, norma_svc, art_svc, cur
    ):
        """
        CP-030 — El ValueError llega al caller (UI) con mensaje claro.
        La BD no tiene el registro duplicado.
        """
        id_proceso = id_estado_cumplimiento(cur, "En Proceso")
        norma      = norma_svc.registrar(hacer_norma(numero="E2E-AR2"))
        pass  # 

        art_svc.registrar(hacer_articulo(norma.id_norma, numero="2.2.1",
                                          id_estado=id_proceso))

        with pytest.raises(ValueError) as exc_info:
            art_svc.registrar(hacer_articulo(norma.id_norma, numero="2.2.1",
                                              id_estado=id_proceso))

        assert "ya existe en esta norma" in str(exc_info.value)
        listado = art_svc.listar_por_norma(norma.id_norma)
        assert len(listado) == 1   # solo 1, no duplicado

    def test_actualizar_estado_cumple_persiste(
        self, norma_svc, art_svc, cur
    ):
        """CP-035 — Cambiar estado de 'En Proceso' a 'Cumple' persiste en BD."""
        id_proceso = id_estado_cumplimiento(cur, "En Proceso")
        id_cumple  = id_estado_cumplimiento(cur, "Cumple")
        norma      = norma_svc.registrar(hacer_norma(numero="E2E-AR3"))
        pass  # 

        creado = art_svc.registrar(hacer_articulo(norma.id_norma,
                                                   id_estado=id_proceso))
        creado.id_estado_cumplimiento = id_cumple
        art_svc.actualizar_estado(creado)

        from repositories.articulo_repository import ArticuloRepository
        art_bd = ArticuloRepository().obtener_por_id(creado.id_articulo)

        assert art_bd.nombre_estado_cumplimiento == "Cumple"

    def test_actualizar_estado_no_cumple_persiste(
        self, norma_svc, art_svc, cur
    ):
        """CP-036 — Cambiar estado a 'No Cumple' persiste en BD."""
        id_proceso = id_estado_cumplimiento(cur, "En Proceso")
        id_no_c    = id_estado_cumplimiento(cur, "No Cumple")
        norma      = norma_svc.registrar(hacer_norma(numero="E2E-AR4"))
        pass  # 

        creado = art_svc.registrar(hacer_articulo(norma.id_norma,
                                                   id_estado=id_proceso))
        creado.id_estado_cumplimiento = id_no_c
        art_svc.actualizar_estado(creado)

        from repositories.articulo_repository import ArticuloRepository
        art_bd = ArticuloRepository().obtener_por_id(creado.id_articulo)
        assert art_bd.nombre_estado_cumplimiento == "No Cumple"

    def test_eliminar_articulo_lo_quita_del_listado(
        self, norma_svc, art_svc, cur
    ):
        """CP-038 — Eliminar artículo: ya no aparece en listar_por_norma."""
        id_proceso = id_estado_cumplimiento(cur, "En Proceso")
        norma      = norma_svc.registrar(hacer_norma(numero="E2E-AR5"))
        pass  # 

        creado = art_svc.registrar(hacer_articulo(norma.id_norma,
                                                   id_estado=id_proceso))
        art_svc.eliminar(creado.id_articulo)

        listado = art_svc.listar_por_norma(norma.id_norma)
        ids = [a.id_articulo for a in listado]
        assert creado.id_articulo not in ids

    def test_listado_vacio_para_norma_sin_articulos(
        self, norma_svc, art_svc, cur
    ):
        """CP-033 — Norma recién registrada: listado vacío sin error."""
        norma = norma_svc.registrar(hacer_norma(numero="E2E-AR6"))
        pass  # 

        listado = art_svc.listar_por_norma(norma.id_norma)
        assert listado == []

    def test_validacion_sin_numero_lanza_error(
        self, norma_svc, art_svc, cur
    ):
        """CP-031 — Número vacío: ValidacionError antes de llegar a la BD."""
        id_proceso = id_estado_cumplimiento(cur, "En Proceso")
        norma      = norma_svc.registrar(hacer_norma(numero="E2E-AR7"))
        pass  # 

        art = hacer_articulo(norma.id_norma, numero="", id_estado=id_proceso)

        with pytest.raises(ValidacionError):
            art_svc.registrar(art)

        assert art_svc.listar_por_norma(norma.id_norma) == []
