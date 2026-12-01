"""
tests/unit/test_norma_service.py
━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
Módulo       : Normas legales
Capa         : Unitaria (sin BD — todo mockeado)
Cobertura    : NormaService (lógica de negocio y validaciones)

Casos de prueba cubiertos según el documento casos_prueba_normalab.docx:
  RF-005  Buscar norma
    CP-013  Búsqueda exitosa por número de norma
    CP-014  Búsqueda sin coincidencias muestra lista vacía
    CP-015  Búsqueda por estado de cumplimiento
    CP-016  Búsqueda por tipo de norma

  RF-006  Editar norma
    CP-017  Editar norma con datos válidos (incluye versionado)
    CP-018  Editar dejando campos obligatorios vacíos
    CP-019  Editar número a uno ya existente

  RF-007  Registrar norma
    CP-020  Registrar norma con todos los campos completos
    CP-021  Registrar norma con número y año duplicados
    CP-022  Registrar norma con campos obligatorios vacíos

  RF-021  Eliminar norma
    CP-023  Eliminar norma existente (registra auditoría)
    CP-024  Cancelar eliminación — norma no existe → error controlado
    CP-025  Eliminar norma que no existe → ValidacionError

  Validaciones adicionales (sección 11.1 SRS)
    Título mínimo 5 caracteres
    Año límite inferior (< 1900) y superior (> año actual)
    Múltiples errores reportados juntos
    Auditoría registrada en cada operación de escritura
━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
"""
from datetime import date
from unittest.mock import MagicMock, call, patch

import pytest

from models.entities import Norma
from services.norma_service import NormaService, ValidacionError
from tests.conftest import ANIO_ACTUAL, norma_creada, norma_valida


# ══════════════════════════════════════════════════════════════════════════════
# RF-005 — Buscar norma
# ══════════════════════════════════════════════════════════════════════════════
class TestBuscarNorma:
    """CP-013, CP-014, CP-015, CP-016"""

    # ── CP-013 ────────────────────────────────────────────────────────────────
    def test_busqueda_por_numero_retorna_resultados(self, norma_service, mock_repo):
        """
        CP-013 — Búsqueda exitosa por número de norma.
        Dado: texto '0312'
        Cuando: se llama a buscar(texto='0312')
        Entonces: el repositorio recibe el filtro correcto y devuelve al menos 1 norma.
        """
        mock_repo.listar.return_value = [norma_creada()]

        resultado = norma_service.buscar(texto="0312")

        mock_repo.listar.assert_called_once_with(
            filtro_texto="0312",
            id_estado_vigencia=None,
            id_tipo_norma=None,
            id_estado_cumplimiento=None,
        )
        assert len(resultado) == 1
        assert resultado[0].numero == "0312"

    # ── CP-014 ────────────────────────────────────────────────────────────────
    def test_busqueda_sin_coincidencias_retorna_lista_vacia(
        self, norma_service, mock_repo
    ):
        """
        CP-014 — Búsqueda sin coincidencias muestra lista vacía.
        Dado: texto 'XYZ999' que no existe en ninguna norma
        Cuando: se busca ese término
        Entonces: el resultado es una lista vacía y no se lanza excepción.
        """
        mock_repo.listar.return_value = []

        resultado = norma_service.buscar(texto="XYZ999")

        assert resultado == []
        mock_repo.listar.assert_called_once()

    # ── CP-015 ────────────────────────────────────────────────────────────────
    def test_busqueda_por_estado_cumplimiento(self, norma_service, mock_repo):
        """
        CP-015 — Búsqueda por estado de cumplimiento.
        Dado: id_estado_cumplimiento=1 (Cumple)
        Cuando: se filtra por ese estado
        Entonces: el repositorio recibe el parámetro id_estado_cumplimiento correcto.
        """
        norma_cumple = norma_creada()
        norma_cumple.ultimo_estado_cumplimiento = "Cumple"
        mock_repo.listar.return_value = [norma_cumple]

        resultado = norma_service.buscar(id_estado_cumplimiento=1)

        mock_repo.listar.assert_called_once_with(
            filtro_texto=None,
            id_estado_vigencia=None,
            id_tipo_norma=None,
            id_estado_cumplimiento=1,
        )
        assert len(resultado) == 1

    # ── CP-016 ────────────────────────────────────────────────────────────────
    def test_busqueda_por_tipo_de_norma(self, norma_service, mock_repo):
        """
        CP-016 — Búsqueda por tipo de norma.
        Dado: id_tipo_norma=3 (Resolución)
        Cuando: se filtra por ese tipo
        Entonces: el repositorio recibe el parámetro id_tipo_norma correcto.
        """
        mock_repo.listar.return_value = [norma_creada()]

        resultado = norma_service.buscar(id_tipo_norma=3)

        mock_repo.listar.assert_called_once_with(
            filtro_texto=None,
            id_estado_vigencia=None,
            id_tipo_norma=3,
            id_estado_cumplimiento=None,
        )
        assert len(resultado) == 1

    def test_busqueda_combina_texto_y_tipo(self, norma_service, mock_repo):
        """
        Extensión CP-016: los filtros son combinables.
        Texto + tipo deben llegar juntos al repositorio.
        """
        mock_repo.listar.return_value = []

        norma_service.buscar(texto="1072", id_tipo_norma=2)

        mock_repo.listar.assert_called_once_with(
            filtro_texto="1072",
            id_estado_vigencia=None,
            id_tipo_norma=2,
            id_estado_cumplimiento=None,
        )

    def test_busqueda_sin_filtros_retorna_todas(self, norma_service, mock_repo):
        """
        CP-065 (matriz): buscar sin criterio retorna todas las normas.
        """
        mock_repo.listar.return_value = [norma_creada(), norma_creada()]

        resultado = norma_service.buscar()

        assert len(resultado) == 2
        mock_repo.listar.assert_called_once_with(
            filtro_texto=None,
            id_estado_vigencia=None,
            id_tipo_norma=None,
            id_estado_cumplimiento=None,
        )


# ══════════════════════════════════════════════════════════════════════════════
# RF-007 — Registrar norma
# ══════════════════════════════════════════════════════════════════════════════
class TestRegistrarNorma:
    """CP-020, CP-021, CP-022"""

    # ── CP-020 ────────────────────────────────────────────────────────────────
    def test_registra_norma_con_datos_completos(self, norma_service, mock_repo, mock_auditoria):
        """
        CP-020 — Registrar norma nueva con todos los campos completos.
        Dado: una Norma válida (Resolución 0312/2019)
        Cuando: se llama a registrar()
        Entonces:
          • el repositorio crea el registro,
          • la norma retornada tiene id asignado,
          • se registra una entrada CREACION en auditoría.
        """
        norma = norma_valida()
        mock_repo.crear.return_value = norma_creada()

        resultado = norma_service.registrar(norma)

        assert resultado.id_norma == 1
        mock_repo.crear.assert_called_once_with(norma)
        mock_auditoria.registrar.assert_called_once()
        log = mock_auditoria.registrar.call_args[0][0]
        assert log.tipo_operacion == "CREACION"
        assert log.entidad_afectada == "norma"
        assert log.id_entidad_afectada == 1

    # ── CP-021 ────────────────────────────────────────────────────────────────
    def test_registrar_norma_duplicada_propaga_excepcion(
        self, norma_service, mock_repo
    ):
        """
        CP-021 — Registrar norma con número y año duplicados.
        Dado: el repositorio lanza Exception por clave duplicada (UNIQUE)
        Cuando: se intenta registrar la misma norma dos veces
        Entonces: la excepción se propaga sin ser silenciada.
        """
        mock_repo.crear.side_effect = Exception(
            "duplicate key value violates unique constraint"
        )
        norma = norma_valida()

        with pytest.raises(Exception, match="duplicate"):
            norma_service.registrar(norma)

        # La auditoría NO debe registrarse cuando falla el create
        mock_auditoria = norma_service._auditoria_repo
        mock_auditoria.registrar.assert_not_called()

    # ── CP-022 ────────────────────────────────────────────────────────────────
    def test_registrar_norma_numero_vacio_lanza_validacion_error(
        self, norma_service
    ):
        """
        CP-022a — Registrar norma con número vacío.
        Resultado esperado: ValidacionError con el mensaje correspondiente.
        """
        norma = norma_valida(numero="")

        with pytest.raises(ValidacionError) as exc_info:
            norma_service.registrar(norma)

        assert "número de la norma es obligatorio" in str(exc_info.value).lower()

    def test_registrar_norma_titulo_vacio_lanza_validacion_error(
        self, norma_service
    ):
        """
        CP-022b — Registrar norma con título vacío.
        """
        norma = norma_valida(titulo="")

        with pytest.raises(ValidacionError) as exc_info:
            norma_service.registrar(norma)

        assert "título" in str(exc_info.value).lower()

    def test_registrar_norma_titulo_muy_corto_lanza_validacion_error(
        self, norma_service
    ):
        """
        Validación SRS §11.1: título mínimo 5 caracteres.
        """
        norma = norma_valida(titulo="Ley")   # 3 caracteres

        with pytest.raises(ValidacionError) as exc_info:
            norma_service.registrar(norma)

        assert "5 caracteres" in str(exc_info.value)

    def test_registrar_norma_sin_repo_no_llama_auditoria(
        self, norma_service, mock_repo, mock_auditoria
    ):
        """Cuando el repositorio lanza error, la auditoría no se registra."""
        mock_repo.crear.side_effect = RuntimeError("BD no disponible")
        norma = norma_valida()

        with pytest.raises(RuntimeError):
            norma_service.registrar(norma)

        mock_auditoria.registrar.assert_not_called()


# ══════════════════════════════════════════════════════════════════════════════
# RF-006 — Editar norma
# ══════════════════════════════════════════════════════════════════════════════
class TestEditarNorma:
    """CP-017, CP-018, CP-019"""

    # ── CP-017 ────────────────────────────────────────────────────────────────
    @patch("services.norma_service.get_cursor")
    def test_editar_norma_con_datos_validos(
        self, mock_get_cursor, norma_service, mock_repo, mock_auditoria
    ):
        """
        CP-017 — Editar norma con datos válidos.
        Dado: la norma id=1 existe y se modifica Descripción + Responsable
        Cuando: se llama a editar()
        Entonces:
          • se crea una versión previa en version_norma,
          • el repositorio actualiza el registro,
          • se registra una entrada EDICION en auditoría.
        """
        # Simular contexto de cursor para la inserción en version_norma
        mock_cursor = MagicMock()
        mock_cursor.fetchone.return_value = {"siguiente": 2}
        mock_cm = MagicMock()
        mock_cm.__enter__ = MagicMock(return_value=mock_cursor)
        mock_cm.__exit__ = MagicMock(return_value=False)
        mock_get_cursor.return_value = mock_cm

        norma_editada = norma_creada(
            descripcion="Actualización de estándares 2026",
            responsable_cargo="Coordinador SST",
        )
        mock_repo.obtener_por_id.return_value = norma_creada()

        norma_service.editar(norma_editada)

        mock_repo.actualizar.assert_called_once_with(norma_editada)
        mock_auditoria.registrar.assert_called_once()
        log = mock_auditoria.registrar.call_args[0][0]
        assert log.tipo_operacion == "EDICION"
        assert log.entidad_afectada == "norma"

    # ── CP-018 ────────────────────────────────────────────────────────────────
    def test_editar_norma_numero_vacio_lanza_validacion_error(
        self, norma_service
    ):
        """
        CP-018a — Editar norma dejando el número vacío.
        Mensaje esperado: 'El número de la norma es obligatorio.'
        """
        norma = norma_creada(numero="")

        with pytest.raises(ValidacionError) as exc_info:
            norma_service.editar(norma)

        assert "número de la norma es obligatorio" in str(exc_info.value).lower()

    def test_editar_norma_anio_vacio_simulado_lanza_error(
        self, norma_service
    ):
        """
        CP-018b — Editar norma con año fuera de rango (campo numérico inválido).
        En la UI el campo vacío llegaría como año=0 al servicio.
        """
        norma = norma_creada(anio=0)   # simula campo vacío desde UI

        with pytest.raises(ValidacionError) as exc_info:
            norma_service.editar(norma)

        assert "año" in str(exc_info.value).lower()

    # ── CP-019 ────────────────────────────────────────────────────────────────
    @patch("services.norma_service.get_cursor")
    def test_editar_numero_duplicado_propaga_excepcion(
        self, mock_get_cursor, norma_service, mock_repo
    ):
        """
        CP-019 — Editar número de norma a uno ya existente en otro registro.
        Dado: el repositorio lanza IntegrityError por duplicado
        Cuando: se intenta actualizar con ese número
        Entonces: la excepción se propaga sin ser silenciada.
        """
        mock_cursor = MagicMock()
        mock_cursor.fetchone.return_value = {"siguiente": 1}
        mock_cm = MagicMock()
        mock_cm.__enter__ = MagicMock(return_value=mock_cursor)
        mock_cm.__exit__ = MagicMock(return_value=False)
        mock_get_cursor.return_value = mock_cm

        mock_repo.obtener_por_id.return_value = norma_creada()
        mock_repo.actualizar.side_effect = Exception(
            "duplicate key value violates unique constraint"
        )

        with pytest.raises(Exception, match="duplicate"):
            norma_service.editar(norma_creada(numero="9999"))

    def test_editar_norma_inexistente_lanza_validacion_error(
        self, norma_service, mock_repo
    ):
        """
        Editar una norma cuyo id no existe debe lanzar ValidacionError.
        Cubre el guard 'No existe una norma con id X'.
        """
        mock_repo.obtener_por_id.return_value = None

        with pytest.raises(ValidacionError) as exc_info:
            norma_service.editar(norma_creada())

        assert "no existe" in str(exc_info.value).lower()


# ══════════════════════════════════════════════════════════════════════════════
# RF-021 — Eliminar norma
# ══════════════════════════════════════════════════════════════════════════════
class TestEliminarNorma:
    """CP-023, CP-024, CP-025"""

    # ── CP-023 ────────────────────────────────────────────────────────────────
    def test_eliminar_norma_existente_llama_repo_y_auditoria(
        self, norma_service, mock_repo, mock_auditoria
    ):
        """
        CP-023 — Eliminar norma existente.
        Dado: la norma id=1 existe
        Cuando: se llama a eliminar(1)
        Entonces:
          • repo.eliminar() se invoca con id=1,
          • se registra ELIMINACION en auditoría con el id correcto.
        """
        mock_repo.obtener_por_id.return_value = norma_creada()

        norma_service.eliminar(1)

        mock_repo.eliminar.assert_called_once_with(1)
        mock_auditoria.registrar.assert_called_once()
        log = mock_auditoria.registrar.call_args[0][0]
        assert log.tipo_operacion == "ELIMINACION"
        assert log.entidad_afectada == "norma"
        assert log.id_entidad_afectada == 1

    # ── CP-024 ────────────────────────────────────────────────────────────────
    def test_cancelar_eliminacion_no_llama_repo(self, norma_service, mock_repo):
        """
        CP-024 — Cancelar eliminación (simulado no llamando a eliminar).
        La UI pregunta confirmación antes de llamar al servicio.
        Si el usuario cancela, el servicio nunca se invoca → repo.eliminar = 0 calls.
        Este test documenta que la lógica de cancelación es responsabilidad de la UI.
        """
        # Simular que la UI no llamó al servicio (usuario canceló)
        mock_repo.eliminar.assert_not_called()
        # La norma sigue en repo sin cambios
        mock_repo.obtener_por_id.return_value = norma_creada()
        norma_tras_cancelar = norma_service.obtener_por_id(1)
        assert norma_tras_cancelar is not None
        assert norma_tras_cancelar.id_norma == 1

    # ── CP-025 ────────────────────────────────────────────────────────────────
    def test_eliminar_norma_inexistente_lanza_validacion_error(
        self, norma_service, mock_repo
    ):
        """
        CP-025 — Eliminar norma que no existe → ValidacionError.
        """
        mock_repo.obtener_por_id.return_value = None

        with pytest.raises(ValidacionError) as exc_info:
            norma_service.eliminar(999)

        assert "no existe" in str(exc_info.value).lower()
        mock_repo.eliminar.assert_not_called()

    def test_eliminar_norma_no_registra_auditoria_si_falla(
        self, norma_service, mock_repo, mock_auditoria
    ):
        """
        Extensión CP-025: si repo.eliminar() lanza error, la auditoría no se graba.
        """
        mock_repo.obtener_por_id.return_value = norma_creada()
        mock_repo.eliminar.side_effect = RuntimeError("FK violation")

        with pytest.raises(RuntimeError):
            norma_service.eliminar(1)

        mock_auditoria.registrar.assert_not_called()


# ══════════════════════════════════════════════════════════════════════════════
# Validaciones de campo — Sección 11.1 SRS
# ══════════════════════════════════════════════════════════════════════════════
class TestValidaciones:
    """
    Pruebas parametrizadas sobre _validar() para todos los límites
    definidos en la especificación.
    """

    @pytest.mark.parametrize("titulo,debe_fallar,descripcion", [
        ("",           True,  "título vacío"),
        ("Ley",        True,  "título con 3 caracteres (< 5 mínimo)"),
        ("Leyes",      False, "título con exactamente 5 caracteres (límite)"),
        ("A" * 400,   False, "título con 400 caracteres (límite máximo)"),
        ("Resolución 0312 de 2019", False, "título válido normal"),
    ])
    def test_validacion_titulo(
        self, norma_service, titulo, debe_fallar, descripcion
    ):
        norma = norma_valida(titulo=titulo)
        if debe_fallar:
            with pytest.raises(ValidacionError, match="título"):
                norma_service._validar(norma)
        else:
            norma_service._validar(norma)   # no debe lanzar

    @pytest.mark.parametrize("anio,debe_fallar,descripcion", [
        (1899,            True,  "año por debajo del límite inferior (1900)"),
        (1900,            False, "año exactamente en el límite inferior"),
        (2000,            False, "año válido interior"),
        (ANIO_ACTUAL,     False, "año igual al año actual (límite superior)"),
        (ANIO_ACTUAL + 1, True,  "año futuro (> año actual)"),
        (0,               True,  "año cero (campo vacío desde la UI)"),
    ])
    def test_validacion_anio(
        self, norma_service, anio, debe_fallar, descripcion
    ):
        norma = norma_valida(anio=anio)
        if debe_fallar:
            with pytest.raises(ValidacionError, match="año"):
                norma_service._validar(norma)
        else:
            norma_service._validar(norma)

    @pytest.mark.parametrize("numero,debe_fallar", [
        ("",      True),
        ("   ",   True),
        ("0312",  False),
        ("1",     False),
    ])
    def test_validacion_numero(self, norma_service, numero, debe_fallar):
        norma = norma_valida(numero=numero)
        if debe_fallar:
            with pytest.raises(ValidacionError):
                norma_service._validar(norma)
        else:
            norma_service._validar(norma)

    def test_multiples_errores_se_reportan_juntos(self, norma_service):
        """
        SRS §11.1: todos los errores de validación deben reportarse en un
        solo mensaje concatenado, no lanzarse uno a uno.
        """
        norma = norma_valida(titulo="", numero="", anio=1800)

        with pytest.raises(ValidacionError) as exc_info:
            norma_service._validar(norma)

        mensaje = str(exc_info.value)
        assert "título" in mensaje.lower()
        assert "número" in mensaje.lower()
        assert "año"    in mensaje.lower()


# ══════════════════════════════════════════════════════════════════════════════
# Auditoría — trazabilidad de operaciones
# ══════════════════════════════════════════════════════════════════════════════
class TestAuditoria:
    """
    Verifica que cada operación de escritura registre el log correcto.
    El usuario de sistema siempre es id=1 (AuthService sin login).
    """

    def test_registrar_norma_graba_log_creacion(
        self, norma_service, mock_repo, mock_auditoria, mock_usuario
    ):
        mock_repo.crear.return_value = norma_creada()
        norma_service.registrar(norma_valida())

        log = mock_auditoria.registrar.call_args[0][0]
        assert log.tipo_operacion == "CREACION"
        assert log.id_usuario     == mock_usuario.id_usuario
        assert log.entidad_afectada == "norma"

    @patch("services.norma_service.get_cursor")
    def test_editar_norma_graba_log_edicion(
        self, mock_get_cursor, norma_service, mock_repo, mock_auditoria, mock_usuario
    ):
        mock_cursor = MagicMock()
        mock_cursor.fetchone.return_value = {"siguiente": 1}
        mock_cm = MagicMock()
        mock_cm.__enter__ = MagicMock(return_value=mock_cursor)
        mock_cm.__exit__  = MagicMock(return_value=False)
        mock_get_cursor.return_value = mock_cm
        mock_repo.obtener_por_id.return_value = norma_creada()

        norma_service.editar(norma_creada())

        log = mock_auditoria.registrar.call_args[0][0]
        assert log.tipo_operacion == "EDICION"
        assert log.id_usuario     == mock_usuario.id_usuario

    def test_eliminar_norma_graba_log_eliminacion(
        self, norma_service, mock_repo, mock_auditoria, mock_usuario
    ):
        mock_repo.obtener_por_id.return_value = norma_creada()

        norma_service.eliminar(1)

        log = mock_auditoria.registrar.call_args[0][0]
        assert log.tipo_operacion == "ELIMINACION"
        assert log.id_usuario     == mock_usuario.id_usuario

    def test_validacion_fallida_no_graba_log(
        self, norma_service, mock_auditoria
    ):
        """Si la validación falla, no debe haber ningún log de auditoría."""
        norma = norma_valida(titulo="", numero="")

        with pytest.raises(ValidacionError):
            norma_service.registrar(norma)

        mock_auditoria.registrar.assert_not_called()


# ══════════════════════════════════════════════════════════════════════════════
# Permisos — AuthService
# ══════════════════════════════════════════════════════════════════════════════
class TestPermisos:
    """
    Verifica que verificar_permiso_escritura() se invoque en toda
    operación de escritura (registrar, editar, eliminar).
    """

    def test_registrar_verifica_permiso(
        self, norma_service, mock_auth, mock_repo
    ):
        mock_repo.crear.return_value = norma_creada()
        norma_service.registrar(norma_valida())
        mock_auth.verificar_permiso_escritura.assert_called_once()

    @patch("services.norma_service.get_cursor")
    def test_editar_verifica_permiso(
        self, mock_get_cursor, norma_service, mock_auth, mock_repo
    ):
        mock_cursor = MagicMock()
        mock_cursor.fetchone.return_value = {"siguiente": 1}
        mock_cm = MagicMock()
        mock_cm.__enter__ = MagicMock(return_value=mock_cursor)
        mock_cm.__exit__  = MagicMock(return_value=False)
        mock_get_cursor.return_value = mock_cm
        mock_repo.obtener_por_id.return_value = norma_creada()

        norma_service.editar(norma_creada())
        mock_auth.verificar_permiso_escritura.assert_called_once()

    def test_eliminar_verifica_permiso(
        self, norma_service, mock_auth, mock_repo
    ):
        mock_repo.obtener_por_id.return_value = norma_creada()
        norma_service.eliminar(1)
        mock_auth.verificar_permiso_escritura.assert_called_once()
