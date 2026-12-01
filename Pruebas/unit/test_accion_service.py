"""
tests/unit/test_accion_service.py
━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
Módulo       : Acciones correctivas
Capa         : Unitaria (sin BD — todo mockeado)

Casos cubiertos:
  RF-017  Registrar acción correctiva
    CP-043  Registrar acción para norma en 'No Cumple'
    CP-044  Registrar sin campos obligatorios

  RF-018  Consultar acciones
    CP-045  Listar todas las acciones
    CP-046  Filtrar por estado de avance 'Abierta'
    CP-047  Sin acciones registradas → lista vacía

  RF-023  Editar acción correctiva
    CP-048  Editar acción con datos válidos
    CP-049  Editar con descripción vacía
    CP-050  Editar fecha límite a fecha futura válida
    CP-051  Cambiar estado de avance a 'En Proceso'

  RF-022  Eliminar acción correctiva
    CP-052  Eliminar acción existente → auditoría ELIMINACION
    CP-053  Cancelar eliminación → registro intacto

  Validaciones §11.1 SRS
    Descripción mínimo 5 caracteres
    Fecha compromiso obligatoria
    Fecha compromiso no puede ser anterior a hoy
    Múltiples errores juntos

  Código autogenerado
    registrar() asigna código vía repo.generar_siguiente_codigo()
    id_usuario_registro se asigna desde auth

  Auditoría y Permisos
    CREACION al registrar
    EDICION al actualizar / cambiar_estado
    ELIMINACION al eliminar
━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
"""
from datetime import date, timedelta
from unittest.mock import MagicMock

import pytest

from models.entities import AccionCorrectiva
from services.accion_service import AccionCorrectivaService
from services.norma_service import ValidacionError


# ─────────────────────────────────────────────────────────────────────────────
# Fábricas
# ─────────────────────────────────────────────────────────────────────────────
_FECHA_FUTURA = date.today() + timedelta(days=30)


def _accion_valida(**kw) -> AccionCorrectiva:
    defaults = dict(
        id_accion=None, codigo="",
        id_norma=1,
        descripcion="Implementar programa de prevención de riesgos laborales",
        id_estado_accion=1,       # Abierta
        fecha_compromiso=_FECHA_FUTURA,
        articulo_relacionado_texto="Art. 2.2.4.6.8",
        nombre_responsable="Coordinador SST",
        id_usuario_registro=None,
    )
    defaults.update(kw)
    return AccionCorrectiva(**defaults)


def _accion_creada(**kw) -> AccionCorrectiva:
    a = _accion_valida(**kw)
    a.id_accion = 5
    a.codigo    = "AC-2026-001"
    a.nombre_estado_accion = "Abierta"
    a.norma_titulo = "Resolución 0312/2019"
    return a


# ─────────────────────────────────────────────────────────────────────────────
# Fixtures
# ─────────────────────────────────────────────────────────────────────────────
@pytest.fixture
def mock_repo():
    repo = MagicMock()
    repo.crear.return_value                  = _accion_creada()
    repo.obtener_por_id.return_value         = _accion_creada()
    repo.listar.return_value                 = [_accion_creada()]
    repo.actualizar.return_value             = None
    repo.eliminar.return_value               = None
    repo.actualizar_estado.return_value      = None
    repo.generar_siguiente_codigo.return_value = "AC-2026-001"
    return repo


@pytest.fixture
def mock_auth():
    auth = MagicMock()
    auth.verificar_permiso_escritura.return_value = None
    usuario = MagicMock()
    usuario.id_usuario = 1
    auth.obtener_usuario_actual.return_value = usuario
    return auth


@pytest.fixture
def mock_auditoria():
    return MagicMock()


@pytest.fixture
def accion_service(mock_auth, mock_auditoria, mock_repo):
    svc = object.__new__(AccionCorrectivaService)
    svc._repo           = mock_repo
    svc._auditoria_repo = mock_auditoria
    svc._auth           = mock_auth
    return svc


# ══════════════════════════════════════════════════════════════════════════════
# RF-017 — Registrar acción correctiva
# ══════════════════════════════════════════════════════════════════════════════
class TestRegistrarAccion:
    """CP-043, CP-044"""

    # ── CP-043 ────────────────────────────────────────────────────────────────
    def test_registra_accion_con_datos_completos(
        self, accion_service, mock_repo, mock_auditoria
    ):
        """
        CP-043 — Registrar acción con todos los campos.
        Verifica: código autogenerado, id_usuario asignado, auditoría CREACION.
        """
        accion = _accion_valida()
        mock_repo.crear.return_value = _accion_creada()

        resultado = accion_service.registrar(accion)

        assert resultado.id_accion == 5
        assert resultado.codigo    == "AC-2026-001"
        mock_repo.crear.assert_called_once_with(accion)
        log = mock_auditoria.registrar.call_args[0][0]
        assert log.tipo_operacion   == "CREACION"
        assert log.entidad_afectada == "accion_correctiva"

    def test_codigo_autogenerado_asignado_antes_de_crear(
        self, accion_service, mock_repo
    ):
        """El código viene de repo.generar_siguiente_codigo() no del caller."""
        accion = _accion_valida(codigo="")

        accion_service.registrar(accion)

        assert accion.codigo == "AC-2026-001"
        mock_repo.generar_siguiente_codigo.assert_called_once()

    def test_id_usuario_se_asigna_desde_auth(
        self, accion_service, mock_repo
    ):
        accion = _accion_valida(id_usuario_registro=None)

        accion_service.registrar(accion)

        assert accion.id_usuario_registro == 1

    def test_registrar_no_llama_auditoria_si_falla(
        self, accion_service, mock_repo, mock_auditoria
    ):
        mock_repo.crear.side_effect = RuntimeError("BD error")

        with pytest.raises(RuntimeError):
            accion_service.registrar(_accion_valida())

        mock_auditoria.registrar.assert_not_called()

    # ── CP-044 ────────────────────────────────────────────────────────────────
    def test_registrar_sin_descripcion_lanza_validacion_error(
        self, accion_service
    ):
        """CP-044a — Descripción vacía → ValidacionError."""
        accion = _accion_valida(descripcion="")

        with pytest.raises(ValidacionError) as exc_info:
            accion_service.registrar(accion)

        assert "descripción" in str(exc_info.value).lower()

    def test_registrar_descripcion_corta_lanza_validacion_error(
        self, accion_service
    ):
        """CP-044b — Descripción < 5 caracteres → ValidacionError."""
        accion = _accion_valida(descripcion="Impl")

        with pytest.raises(ValidacionError):
            accion_service.registrar(accion)

    def test_registrar_sin_fecha_compromiso_lanza_validacion_error(
        self, accion_service
    ):
        """CP-044c — Fecha de compromiso None → ValidacionError."""
        accion = _accion_valida(fecha_compromiso=None)

        with pytest.raises(ValidacionError) as exc_info:
            accion_service.registrar(accion)

        assert "fecha de compromiso" in str(exc_info.value).lower()

    def test_registrar_fecha_compromiso_pasada_lanza_validacion_error(
        self, accion_service
    ):
        """
        CP-044d — Fecha de compromiso anterior a hoy → ValidacionError.
        Regla: no se puede registrar una acción con fecha ya vencida.
        """
        accion = _accion_valida(fecha_compromiso=date.today() - timedelta(days=1))

        with pytest.raises(ValidacionError) as exc_info:
            accion_service.registrar(accion)

        assert "anterior a hoy" in str(exc_info.value).lower()

    def test_multiples_errores_se_reportan_juntos(self, accion_service):
        accion = _accion_valida(descripcion="", fecha_compromiso=None)

        with pytest.raises(ValidacionError) as exc_info:
            accion_service.registrar(accion)

        msg = str(exc_info.value)
        assert "descripción"      in msg.lower()
        assert "fecha de compromiso" in msg.lower()


# ══════════════════════════════════════════════════════════════════════════════
# RF-018 — Consultar acciones
# ══════════════════════════════════════════════════════════════════════════════
class TestConsultarAcciones:
    """CP-045, CP-046, CP-047"""

    # ── CP-045 ────────────────────────────────────────────────────────────────
    def test_listar_todas_sin_filtro(self, accion_service, mock_repo):
        """CP-045 — Sin filtro: retorna todas las acciones."""
        mock_repo.listar.return_value = [_accion_creada(), _accion_creada()]

        resultado = accion_service.listar()

        assert len(resultado) == 2
        mock_repo.listar.assert_called_once_with(None)

    # ── CP-046 ────────────────────────────────────────────────────────────────
    def test_filtrar_por_estado_abierta(self, accion_service, mock_repo):
        """CP-046 — Filtro por estado id=1 (Abierta): se pasa al repo."""
        mock_repo.listar.return_value = [_accion_creada()]

        resultado = accion_service.listar(id_estado_accion=1)

        mock_repo.listar.assert_called_once_with(1)
        assert len(resultado) == 1

    # ── CP-047 ────────────────────────────────────────────────────────────────
    def test_listar_sin_acciones_retorna_lista_vacia(
        self, accion_service, mock_repo
    ):
        """CP-047 — Sin acciones registradas: lista vacía sin error."""
        mock_repo.listar.return_value = []

        resultado = accion_service.listar()

        assert resultado == []


# ══════════════════════════════════════════════════════════════════════════════
# RF-023 — Editar acción correctiva
# ══════════════════════════════════════════════════════════════════════════════
class TestEditarAccion:
    """CP-048, CP-049, CP-050, CP-051"""

    # ── CP-048 ────────────────────────────────────────────────────────────────
    def test_actualizar_accion_con_datos_validos(
        self, accion_service, mock_repo, mock_auditoria
    ):
        """
        CP-048 — Editar acción existente.
        Verifica: repo.actualizar llamado, log EDICION registrado.
        """
        accion = _accion_creada(nombre_responsable="Ing. Carlos Pérez",
                                 fecha_compromiso=date.today() + timedelta(days=60))

        accion_service.actualizar(accion)

        mock_repo.actualizar.assert_called_once_with(accion)
        log = mock_auditoria.registrar.call_args[0][0]
        assert log.tipo_operacion   == "EDICION"
        assert log.entidad_afectada == "accion_correctiva"

    # ── CP-049 ────────────────────────────────────────────────────────────────
    def test_actualizar_descripcion_vacia_lanza_validacion_error(
        self, accion_service
    ):
        """CP-049 — Editar con descripción vacía → ValidacionError."""
        accion = _accion_creada(descripcion="")

        with pytest.raises(ValidacionError):
            accion_service.actualizar(accion)

    # ── CP-050 ────────────────────────────────────────────────────────────────
    def test_actualizar_fecha_futura_valida(
        self, accion_service, mock_repo
    ):
        """
        CP-050 — Nueva fecha de compromiso futura válida: se acepta.
        """
        nueva_fecha = date.today() + timedelta(days=90)
        accion = _accion_creada(fecha_compromiso=nueva_fecha)

        accion_service.actualizar(accion)

        mock_repo.actualizar.assert_called_once_with(accion)

    # ── CP-051 ────────────────────────────────────────────────────────────────
    def test_cambiar_estado_en_proceso(
        self, accion_service, mock_repo, mock_auditoria
    ):
        """
        CP-051 — Cambiar estado a 'En Proceso' (id=2):
        repo.actualizar_estado llamado, log EDICION.
        """
        accion_service.cambiar_estado(id_accion=5, id_estado_accion=2)

        mock_repo.actualizar_estado.assert_called_once_with(5, 2, None)
        log = mock_auditoria.registrar.call_args[0][0]
        assert log.tipo_operacion   == "EDICION"
        assert log.entidad_afectada == "accion_correctiva"

    def test_cambiar_estado_cerrado_asigna_fecha_cierre(
        self, accion_service, mock_repo
    ):
        """Cerrar acción (cerrar=True) debe pasar fecha_cierre = hoy."""
        accion_service.cambiar_estado(id_accion=5, id_estado_accion=3, cerrar=True)

        _, kwargs = mock_repo.actualizar_estado.call_args
        call_args = mock_repo.actualizar_estado.call_args[0]
        # actualizar_estado(id_accion, id_estado, fecha_cierre)
        assert call_args[2] == date.today()

    def test_actualizar_no_llama_auditoria_si_validacion_falla(
        self, accion_service, mock_auditoria
    ):
        accion = _accion_creada(descripcion="")

        with pytest.raises(ValidacionError):
            accion_service.actualizar(accion)

        mock_auditoria.registrar.assert_not_called()


# ══════════════════════════════════════════════════════════════════════════════
# RF-022 — Eliminar acción correctiva
# ══════════════════════════════════════════════════════════════════════════════
class TestEliminarAccion:
    """CP-052, CP-053"""

    # ── CP-052 ────────────────────────────────────────────────────────────────
    def test_eliminar_accion_existente_llama_repo_y_auditoria(
        self, accion_service, mock_repo, mock_auditoria
    ):
        """CP-052 — Eliminar acción existente."""
        mock_repo.obtener_por_id.return_value = _accion_creada()

        accion_service.eliminar(5)

        mock_repo.eliminar.assert_called_once_with(5)
        log = mock_auditoria.registrar.call_args[0][0]
        assert log.tipo_operacion        == "ELIMINACION"
        assert log.entidad_afectada      == "accion_correctiva"
        assert log.id_entidad_afectada   == 5

    # ── CP-053 ────────────────────────────────────────────────────────────────
    def test_cancelar_eliminacion_no_llama_al_servicio(
        self, accion_service, mock_repo
    ):
        """
        CP-053 — Cancelar: la UI no llama al servicio.
        repo.eliminar = 0 llamadas.
        """
        mock_repo.eliminar.assert_not_called()

    def test_eliminar_accion_inexistente_lanza_validacion_error(
        self, accion_service, mock_repo
    ):
        mock_repo.obtener_por_id.return_value = None

        with pytest.raises(ValidacionError) as exc_info:
            accion_service.eliminar(999)

        assert "no existe" in str(exc_info.value).lower()
        mock_repo.eliminar.assert_not_called()

    def test_eliminar_no_registra_auditoria_si_falla(
        self, accion_service, mock_repo, mock_auditoria
    ):
        mock_repo.obtener_por_id.return_value = _accion_creada()
        mock_repo.eliminar.side_effect = RuntimeError("FK violation")

        with pytest.raises(RuntimeError):
            accion_service.eliminar(5)

        mock_auditoria.registrar.assert_not_called()


# ══════════════════════════════════════════════════════════════════════════════
# Validaciones parametrizadas
# ══════════════════════════════════════════════════════════════════════════════
class TestValidacionesAccion:

    @pytest.mark.parametrize("desc,debe_fallar", [
        ("",          True),
        ("Impl",      True),     # 4 chars, < 5
        ("Imple",     False),    # exactamente 5
        ("Implementar programa completo de SST", False),
    ])
    def test_validacion_descripcion(
        self, accion_service, desc, debe_fallar
    ):
        accion = _accion_valida(descripcion=desc)
        if debe_fallar:
            with pytest.raises(ValidacionError):
                accion_service._validar(accion)
        else:
            accion_service._validar(accion)

    @pytest.mark.parametrize("fecha,debe_fallar,descripcion", [
        (None,                               True,  "fecha None"),
        (date.today() - timedelta(days=1),   True,  "ayer"),
        (date.today(),                       False, "hoy"),
        (date.today() + timedelta(days=1),   False, "mañana"),
        (date.today() + timedelta(days=365), False, "un año adelante"),
    ])
    def test_validacion_fecha_compromiso(
        self, accion_service, fecha, debe_fallar, descripcion
    ):
        accion = _accion_valida(fecha_compromiso=fecha)
        if debe_fallar:
            with pytest.raises(ValidacionError):
                accion_service._validar(accion)
        else:
            accion_service._validar(accion)


# ══════════════════════════════════════════════════════════════════════════════
# Permisos
# ══════════════════════════════════════════════════════════════════════════════
class TestPermisosAccion:

    def test_registrar_verifica_permiso(self, accion_service, mock_auth):
        accion_service.registrar(_accion_valida())
        mock_auth.verificar_permiso_escritura.assert_called_once()

    def test_actualizar_verifica_permiso(self, accion_service, mock_auth):
        accion_service.actualizar(_accion_creada())
        mock_auth.verificar_permiso_escritura.assert_called_once()

    def test_cambiar_estado_verifica_permiso(self, accion_service, mock_auth):
        accion_service.cambiar_estado(5, 2)
        mock_auth.verificar_permiso_escritura.assert_called_once()

    def test_eliminar_verifica_permiso(self, accion_service, mock_auth, mock_repo):
        mock_repo.obtener_por_id.return_value = _accion_creada()
        accion_service.eliminar(5)
        mock_auth.verificar_permiso_escritura.assert_called_once()
