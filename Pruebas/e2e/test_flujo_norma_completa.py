"""
tests/e2e/test_flujo_norma_completa.py
━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
Flujo E2E — Normas legales

Qué prueba:
  Cada test ejecuta un caso de uso completo de principio a fin:
  servicio real → repositorio real → BD real → verificación en BD.

  Sin mocks de lógica de negocio. El AuthService usa el usuario de
  sistema (id=1). Cada test hace ROLLBACK al terminar.

Flujos cubiertos:
  Flujo 1  CP-020 → CP-013  Registrar norma y verificar que aparece en búsqueda
  Flujo 2  CP-020 → CP-017  Registrar y luego editar: los cambios persisten
  Flujo 3  CP-020 → CP-023  Registrar y eliminar: ya no aparece en el listado
  Flujo 4  CP-021           Registrar norma duplicada: falla sin corromper la BD
  Flujo 5  CP-022           Registrar con campos vacíos: falla en la capa de servicio
  Flujo 6  CP-020 → CP-003  Registrar incrementa el contador del Dashboard
  Flujo 7  CP-020 → CP-064  Norma registrada aparece en la Matriz expandida
  Flujo 8  CP-025           Bloquear eliminación cuando tiene acción correctiva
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
    hacer_norma, hacer_accion, id_estado_accion,
)

if not _DB_TEST_NAME:
    pytest.skip(_SKIP_REASON, allow_module_level=True)


# ══════════════════════════════════════════════════════════════════════════════
# Flujo 1 — CP-020 + CP-013: Registrar → buscar por número
# ══════════════════════════════════════════════════════════════════════════════
class TestFlujoRegistrarYBuscar:

    def test_norma_registrada_aparece_en_busqueda_por_numero(
        self, norma_svc, cur
    ):
        """
        CP-020 + CP-013
        Dado: no existe la Resolución E2E-F1
        Cuando: se registra vía NormaService.registrar()
        Entonces: NormaService.buscar(texto='E2E-F1') la retorna
        """
        norma  = hacer_norma(numero="E2E-F1")
        creada = norma_svc.registrar(norma)
        pass  # 

        resultado = norma_svc.buscar(texto="E2E-F1")
        numeros   = [n.numero for n in resultado]

        assert creada.id_norma is not None
        assert "E2E-F1" in numeros

    def test_norma_registrada_aparece_en_busqueda_por_titulo(
        self, norma_svc, cur
    ):
        """La búsqueda full-text también encuentra por título."""
        norma  = hacer_norma(numero="E2E-F1B",
                              titulo="Resolución especial de gestión del SG-SST")
        norma_svc.registrar(norma)
        pass  # 

        resultado = norma_svc.buscar(texto="gestión")
        titulos   = [n.titulo for n in resultado]

        assert any("especial" in t for t in titulos)

    def test_norma_no_existente_no_aparece_en_busqueda(self, norma_svc):
        """CP-014 — Búsqueda sin coincidencias: lista vacía."""
        resultado = norma_svc.buscar(texto="TERMINO_IMPOSIBLE_XYZ_9999")
        assert resultado == []

    def test_busqueda_por_tipo_filtra_correctamente(self, norma_svc, cur):
        """CP-016 — Filtro por tipo: solo aparecen normas de ese tipo."""
        norma_res  = hacer_norma(numero="E2E-F1C", id_tipo_norma=3)  # Resolución
        norma_ley  = hacer_norma(numero="E2E-F1D", id_tipo_norma=1)  # Ley
        norma_svc.registrar(norma_res)
        norma_svc.registrar(norma_ley)
        pass  # 

        resultado = norma_svc.buscar(id_tipo_norma=3)  # solo Resoluciones
        tipos     = {n.id_tipo_norma for n in resultado}

        assert 3 in tipos
        assert all(t == 3 for t in tipos)


# ══════════════════════════════════════════════════════════════════════════════
# Flujo 2 — CP-020 + CP-017: Registrar → editar → verificar cambios
# ══════════════════════════════════════════════════════════════════════════════
class TestFlujoRegistrarYEditar:

    def test_editar_norma_persiste_cambios_en_bd(self, norma_svc, cur):
        """
        CP-020 + CP-017
        Dado: la Resolución E2E-F2 está registrada
        Cuando: se edita Descripción y Responsable via NormaService.editar()
        Entonces: obtener_por_id() retorna los nuevos valores
        """
        norma  = hacer_norma(numero="E2E-F2")
        creada = norma_svc.registrar(norma)
        pass  # 

        creada.descripcion      = "Actualización de estándares 2026"
        creada.responsable_cargo = "Coordinador SST"
        norma_svc.editar(creada)

        actualizada = norma_svc.obtener_por_id(creada.id_norma)

        assert actualizada.descripcion       == "Actualización de estándares 2026"
        assert actualizada.responsable_cargo == "Coordinador SST"

    def test_editar_norma_crea_version_previa(self, norma_svc, cur):
        """
        CP-017 — Al editar, se guarda un snapshot en version_norma
        para trazabilidad del historial de cambios.
        """
        norma   = hacer_norma(numero="E2E-F2B")
        creada  = norma_svc.registrar(norma)
        pass  # 

        creada.descripcion = "Versión 2"
        norma_svc.editar(creada)

        historial = norma_svc.historial_versiones(creada.id_norma)

        assert len(historial) >= 1
        assert historial[0]["contenido_anterior"] is not None

    def test_editar_con_numero_vacio_no_persiste(self, norma_svc, cur):
        """CP-018 — Editar con número vacío falla antes de tocar la BD."""
        norma  = hacer_norma(numero="E2E-F2C")
        creada = norma_svc.registrar(norma)
        pass  # 

        creada.numero = ""
        with pytest.raises(ValidacionError):
            norma_svc.editar(creada)

        # El número original debe seguir intacto
        sin_cambios = norma_svc.obtener_por_id(creada.id_norma)
        assert sin_cambios.numero == "E2E-F2C"


# ══════════════════════════════════════════════════════════════════════════════
# Flujo 3 — CP-020 + CP-023: Registrar → eliminar → verificar
# ══════════════════════════════════════════════════════════════════════════════
class TestFlujoRegistrarYEliminar:

    def test_eliminar_norma_la_quita_del_listado(self, norma_svc, cur):
        """
        CP-020 + CP-023
        Dado: la Resolución E2E-F3 está registrada
        Cuando: se elimina vía NormaService.eliminar()
        Entonces: obtener_por_id() retorna None
                  buscar() no la incluye en resultados
        """
        norma  = hacer_norma(numero="E2E-F3")
        creada = norma_svc.registrar(norma)
        pass  # 

        norma_svc.eliminar(creada.id_norma)

        assert norma_svc.obtener_por_id(creada.id_norma) is None
        resultado = norma_svc.buscar(texto="E2E-F3")
        assert all(n.numero != "E2E-F3" for n in resultado)

    def test_cancelar_eliminacion_conserva_la_norma(self, norma_svc, cur):
        """
        CP-024 — La UI pregunta confirmación. Si el usuario cancela,
        el servicio nunca es llamado. Verificar que la norma sigue.
        """
        norma  = hacer_norma(numero="E2E-F3B")
        creada = norma_svc.registrar(norma)
        pass  # 

        # Simular cancelación: no llamar a eliminar
        norma_existente = norma_svc.obtener_por_id(creada.id_norma)
        assert norma_existente is not None
        assert norma_existente.numero == "E2E-F3B"


# ══════════════════════════════════════════════════════════════════════════════
# Flujo 4 — CP-021: Norma duplicada
# ══════════════════════════════════════════════════════════════════════════════
class TestFlujoDuplicado:

    def test_registrar_norma_duplicada_falla_sin_corromper_bd(
        self, norma_svc, cur
    ):
        """
        CP-021 — La restricción UNIQUE (tipo, numero, anio) previene duplicados.
        La BD queda íntegra: solo existe 1 registro.
        """
        norma = hacer_norma(numero="E2E-DUP")
        norma_svc.registrar(norma)
        pass  # 

        antes = len(norma_svc.buscar(texto="E2E-DUP"))

        with pytest.raises(Exception):
            norma_svc.registrar(hacer_norma(numero="E2E-DUP"))

        despues = len(norma_svc.buscar(texto="E2E-DUP"))
        assert despues == antes  # no se agregó el duplicado


# ══════════════════════════════════════════════════════════════════════════════
# Flujo 5 — CP-022: Validación en capa de servicio
# ══════════════════════════════════════════════════════════════════════════════
class TestFlujoValidacion:

    def test_registrar_sin_titulo_lanza_validacion_error(self, norma_svc):
        """CP-022 — El servicio valida antes de llegar a la BD."""
        norma = hacer_norma(numero="E2E-VAL1", titulo="")
        with pytest.raises(ValidacionError) as exc_info:
            norma_svc.registrar(norma)
        assert "título" in str(exc_info.value).lower()

    def test_registrar_sin_numero_lanza_validacion_error(self, norma_svc):
        norma = hacer_norma(numero="")
        with pytest.raises(ValidacionError) as exc_info:
            norma_svc.registrar(norma)
        assert "número" in str(exc_info.value).lower()

    def test_registrar_anio_futuro_lanza_validacion_error(self, norma_svc):
        from datetime import date
        norma = hacer_norma(numero="E2E-VAL3", anio=date.today().year + 1)
        with pytest.raises(ValidacionError) as exc_info:
            norma_svc.registrar(norma)
        assert "año" in str(exc_info.value).lower()

    def test_validacion_falla_sin_llamar_a_la_bd(self, norma_svc, cur):
        """Si la validación falla, la BD queda intacta."""
        antes = norma_svc.contar_total()
        norma = hacer_norma(numero="", titulo="", anio=1800)

        with pytest.raises(ValidacionError):
            norma_svc.registrar(norma)

        despues = norma_svc.contar_total()
        assert despues == antes


# ══════════════════════════════════════════════════════════════════════════════
# Flujo 6 — CP-020 + CP-003: Registrar → Dashboard actualizado
# ══════════════════════════════════════════════════════════════════════════════
class TestFlujoDashboard:

    def test_registrar_norma_incrementa_contador(self, norma_svc, cur):
        """
        CP-003 — contar_total() refleja el nuevo registro inmediatamente.
        """
        antes = norma_svc.contar_total()

        norma_svc.registrar(hacer_norma(numero="E2E-DASH1"))
        pass  # 

        despues = norma_svc.contar_total()
        assert despues == antes + 1

    def test_eliminar_norma_decrementa_contador(self, norma_svc, cur):
        """El contador baja tras eliminar."""
        creada = norma_svc.registrar(hacer_norma(numero="E2E-DASH2"))
        pass  # 
        antes = norma_svc.contar_total()

        norma_svc.eliminar(creada.id_norma)
        despues = norma_svc.contar_total()

        assert despues == antes - 1


# ══════════════════════════════════════════════════════════════════════════════
# Flujo 7 — CP-020 + CP-064: Norma aparece en Matriz expandida
# ══════════════════════════════════════════════════════════════════════════════
class TestFlujoMatriz:

    def test_norma_registrada_aparece_en_matriz(self, norma_svc, cur):
        """
        CP-064 — La Matriz expandida incluye la norma recién registrada
        con todos los campos del formulario.
        """
        norma  = hacer_norma(
            numero="E2E-MAT1",
            descripcion="Descripción para la matriz",
            responsable_cargo="Jefe SST",
        )
        creada = norma_svc.registrar(norma)
        pass  # 

        filas   = norma_svc.matriz_expandida()
        ids     = [f["id_norma"] for f in filas]
        fila    = next((f for f in filas if f["id_norma"] == creada.id_norma), None)

        assert creada.id_norma in ids
        assert fila is not None
        assert fila["numero"]     == "E2E-MAT1"
        assert fila["responsable"] == "Jefe SST"

    def test_campos_requeridos_presentes_en_cada_fila(self, norma_svc, cur):
        """Cada fila tiene los campos del formulario + los sub-módulos."""
        norma_svc.registrar(hacer_norma(numero="E2E-MAT2"))
        pass  # 

        filas  = norma_svc.matriz_expandida()
        campos = [
            "id_norma", "tipo", "numero", "anio", "norma",
            "entidad_emisora", "descripcion", "exigencia_legal",
            "frecuencia", "responsable", "cumplimiento",
            "articulos", "acciones_abiertas",
        ]
        for fila in filas:
            for campo in campos:
                assert campo in fila, f"Campo '{campo}' faltante en fila de matriz"


# ══════════════════════════════════════════════════════════════════════════════
# Flujo 8 — CP-025: Bloquear eliminación con acciones correctivas
# ══════════════════════════════════════════════════════════════════════════════
class TestFlujoBloqueoEliminacion:

    def test_eliminar_norma_con_accion_correctiva_lanza_error(
        self, norma_svc, accion_svc, cur
    ):
        """
        CP-025 — La UI verifica conteo de acciones antes de llamar al
        servicio. Si hay acciones, el repo lanza error de FK.
        Verificamos que el sistema lo maneja correctamente.
        """
        from datetime import timedelta
        from datetime import date

        norma  = norma_svc.registrar(hacer_norma(numero="E2E-BLQ1"))
        pass  # 

        # Crear acción correctiva asociada a la norma
        id_est = id_estado_accion(cur, "Abierta")
        accion = hacer_accion(norma.id_norma, id_estado=id_est)
        accion_svc.registrar(accion)
        pass  # 

        # Verificar que hay acciones asociadas
        cur.execute(
            "SELECT COUNT(*) AS c FROM accion_correctiva WHERE id_norma=%s",
            (norma.id_norma,)
        )
        n_acciones = cur.fetchone()["c"]
        assert n_acciones > 0, "La acción no se registró correctamente"

        # Intentar eliminar la norma → debe fallar
        with pytest.raises(Exception):
            norma_svc.eliminar(norma.id_norma)

        # La norma sigue existiendo
        assert norma_svc.obtener_por_id(norma.id_norma) is not None
