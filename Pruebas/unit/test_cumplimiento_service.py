"""
tests/unit/test_cumplimiento_service.py
━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
Módulo       : Seguimiento de cumplimiento
Capa         : Unitaria (sin BD — todo mockeado)

Casos cubiertos:
  RF-008  Registrar seguimiento de cumplimiento
    CP-026  Registrar seguimiento con estado 'Cumple' y acciones realizadas
    CP-027  Registrar seguimiento sin norma seleccionada (UI) / fecha futura
    CP-028  Ver historial de seguimientos

  Validaciones
    Fecha de evaluación futura → ValidacionError
    Fecha None → se asigna date.today() automáticamente
    id_usuario_registro se asigna desde auth

  Efectos secundarios
    Tras registrar: actualiza fecha_ultima_evaluacion en la norma
    Auditoría EDICION registrada en seguimiento_cumplimiento

  Eliminar seguimiento
    Llama a repo.eliminar con el id correcto
    Verifica permiso de escritura
━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
"""
from datetime import date, timedelta
from unittest.mock import MagicMock

import pytest

from models.entities import SeguimientoCumplimiento
from services.cumplimiento_service import CumplimientoService
from services.norma_service import ValidacionError


# ─────────────────────────────────────────────────────────────────────────────
# Fábricas
# ─────────────────────────────────────────────────────────────────────────────
def _seg_valido(**kw) -> SeguimientoCumplimiento:
    defaults = dict(
        id_seguimiento=None, id_norma=1, id_estado_cumplimiento=1,
        fecha_evaluacion=date.today(), id_usuario_registro=None,
        nombre_responsable="Profesional SST",
        acciones_realizadas="Verificado en auditoría interna",
    )
    defaults.update(kw)
    return SeguimientoCumplimiento(**defaults)


def _seg_creado(**kw) -> SeguimientoCumplimiento:
    s = _seg_valido(**kw)
    s.id_seguimiento = 10
    s.nombre_estado_cumplimiento = "Cumple"
    return s


# ─────────────────────────────────────────────────────────────────────────────
# Fixtures
# ─────────────────────────────────────────────────────────────────────────────
@pytest.fixture
def mock_repo_seguimiento():
    repo = MagicMock()
    repo.registrar.return_value = _seg_creado()
    repo.obtener_ultimo_por_norma.return_value = _seg_creado()
    repo.listar_historial_por_norma.return_value = [_seg_creado(), _seg_creado()]
    repo.eliminar.return_value = None
    return repo


@pytest.fixture
def mock_norma_repo():
    repo = MagicMock()
    repo.actualizar_fecha_ultima_evaluacion.return_value = None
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
def cumplimiento_service(mock_auth, mock_auditoria,
                          mock_repo_seguimiento, mock_norma_repo):
    svc = object.__new__(CumplimientoService)
    svc._repo           = mock_repo_seguimiento
    svc._norma_repo     = mock_norma_repo
    svc._auditoria_repo = mock_auditoria
    svc._auth           = mock_auth
    return svc


# ══════════════════════════════════════════════════════════════════════════════
# RF-008 — Registrar seguimiento
# ══════════════════════════════════════════════════════════════════════════════
class TestRegistrarSeguimiento:
    """CP-026, CP-027"""

    # ── CP-026 ────────────────────────────────────────────────────────────────
    def test_registra_seguimiento_cumple_con_acciones(
        self, cumplimiento_service, mock_repo_seguimiento,
        mock_norma_repo, mock_auditoria
    ):
        """
        CP-026 — Registrar seguimiento con estado 'Cumple' y acciones realizadas.
        Verifica: repo.registrar llamado, fecha_ultima_evaluacion actualizada,
        auditoría EDICION registrada, id_usuario asignado.
        """
        seg = _seg_valido(id_estado_cumplimiento=1,
                           acciones_realizadas="Verificado en auditoría interna")
        mock_repo_seguimiento.registrar.return_value = _seg_creado()

        resultado = cumplimiento_service.registrar_seguimiento(seg)

        assert resultado.id_seguimiento == 10
        mock_repo_seguimiento.registrar.assert_called_once_with(seg)
        mock_norma_repo.actualizar_fecha_ultima_evaluacion.assert_called_once_with(
            seg.id_norma, seg.fecha_evaluacion
        )
        mock_auditoria.registrar.assert_called_once()
        log = mock_auditoria.registrar.call_args[0][0]
        assert log.tipo_operacion    == "EDICION"
        assert log.entidad_afectada  == "seguimiento_cumplimiento"

    def test_id_usuario_se_asigna_desde_auth(
        self, cumplimiento_service, mock_repo_seguimiento
    ):
        """El id_usuario_registro debe venir del AuthService, no del caller."""
        seg = _seg_valido(id_usuario_registro=None)
        cumplimiento_service.registrar_seguimiento(seg)
        assert seg.id_usuario_registro == 1

    def test_fecha_none_se_asigna_hoy(
        self, cumplimiento_service, mock_repo_seguimiento
    ):
        """Fecha de evaluación None → se rellena con date.today()."""
        seg = _seg_valido(fecha_evaluacion=None)
        cumplimiento_service.registrar_seguimiento(seg)
        assert seg.fecha_evaluacion == date.today()

    def test_fecha_existente_no_se_sobreescribe(
        self, cumplimiento_service, mock_repo_seguimiento
    ):
        """Una fecha_evaluacion explícita no debe ser sobreescrita."""
        fecha = date(2025, 3, 15)
        seg = _seg_valido(fecha_evaluacion=fecha)
        cumplimiento_service.registrar_seguimiento(seg)
        assert seg.fecha_evaluacion == fecha

    # ── CP-027 ────────────────────────────────────────────────────────────────
    def test_fecha_futura_lanza_validacion_error(
        self, cumplimiento_service
    ):
        """
        CP-027 — Fecha de evaluación futura → ValidacionError.
        Mensaje: 'La fecha de evaluación no puede ser futura.'
        """
        seg = _seg_valido(fecha_evaluacion=date.today() + timedelta(days=1))

        with pytest.raises(ValidacionError) as exc_info:
            cumplimiento_service.registrar_seguimiento(seg)

        assert "no puede ser futura" in str(exc_info.value).lower()

    def test_fecha_futura_no_llama_repo(
        self, cumplimiento_service, mock_repo_seguimiento
    ):
        """Con fecha futura el repositorio no debe ser llamado."""
        seg = _seg_valido(fecha_evaluacion=date.today() + timedelta(days=5))

        with pytest.raises(ValidacionError):
            cumplimiento_service.registrar_seguimiento(seg)

        mock_repo_seguimiento.registrar.assert_not_called()

    def test_fecha_futura_no_graba_auditoria(
        self, cumplimiento_service, mock_auditoria
    ):
        seg = _seg_valido(fecha_evaluacion=date.today() + timedelta(days=3))

        with pytest.raises(ValidacionError):
            cumplimiento_service.registrar_seguimiento(seg)

        mock_auditoria.registrar.assert_not_called()

    def test_fecha_hoy_es_valida(
        self, cumplimiento_service, mock_repo_seguimiento
    ):
        """La fecha de hoy (no futura) debe ser aceptada."""
        seg = _seg_valido(fecha_evaluacion=date.today())
        cumplimiento_service.registrar_seguimiento(seg)
        mock_repo_seguimiento.registrar.assert_called_once()

    def test_fecha_pasada_es_valida(
        self, cumplimiento_service, mock_repo_seguimiento
    ):
        """Una fecha pasada también es válida."""
        seg = _seg_valido(fecha_evaluacion=date.today() - timedelta(days=30))
        cumplimiento_service.registrar_seguimiento(seg)
        mock_repo_seguimiento.registrar.assert_called_once()


# ══════════════════════════════════════════════════════════════════════════════
# RF-008 — Obtener último seguimiento y Historial
# ══════════════════════════════════════════════════════════════════════════════
class TestConsultarSeguimiento:
    """CP-028"""

    # ── CP-028 ────────────────────────────────────────────────────────────────
    def test_historial_retorna_lista_ordenada(
        self, cumplimiento_service, mock_repo_seguimiento
    ):
        """
        CP-028 — Ver historial: retorna todos los registros de la norma.
        El orden descendente es responsabilidad del repositorio.
        """
        mock_repo_seguimiento.listar_historial_por_norma.return_value = [
            _seg_creado(), _seg_creado()
        ]

        resultado = cumplimiento_service.historial(id_norma=1)

        assert len(resultado) == 2
        mock_repo_seguimiento.listar_historial_por_norma.assert_called_once_with(1)

    def test_historial_norma_sin_seguimientos_retorna_lista_vacia(
        self, cumplimiento_service, mock_repo_seguimiento
    ):
        mock_repo_seguimiento.listar_historial_por_norma.return_value = []

        resultado = cumplimiento_service.historial(id_norma=99)

        assert resultado == []

    def test_obtener_ultimo_retorna_mas_reciente(
        self, cumplimiento_service, mock_repo_seguimiento
    ):
        ultimo = _seg_creado()   # id_seguimiento=10 (del fixture)
        mock_repo_seguimiento.obtener_ultimo_por_norma.return_value = ultimo

        resultado = cumplimiento_service.obtener_ultimo(id_norma=1)

        assert resultado.id_seguimiento == 10
        mock_repo_seguimiento.obtener_ultimo_por_norma.assert_called_once_with(1)

    def test_obtener_ultimo_norma_sin_seguimiento_retorna_none(
        self, cumplimiento_service, mock_repo_seguimiento
    ):
        mock_repo_seguimiento.obtener_ultimo_por_norma.return_value = None

        resultado = cumplimiento_service.obtener_ultimo(id_norma=99)

        assert resultado is None


# ══════════════════════════════════════════════════════════════════════════════
# Eliminar seguimiento
# ══════════════════════════════════════════════════════════════════════════════
class TestEliminarSeguimiento:

    def test_eliminar_seguimiento_llama_repo(
        self, cumplimiento_service, mock_repo_seguimiento
    ):
        cumplimiento_service.eliminar_seguimiento(10)
        mock_repo_seguimiento.eliminar.assert_called_once_with(10)

    def test_eliminar_verifica_permiso(
        self, cumplimiento_service, mock_auth
    ):
        cumplimiento_service.eliminar_seguimiento(10)
        mock_auth.verificar_permiso_escritura.assert_called_once()


# ══════════════════════════════════════════════════════════════════════════════
# Efecto secundario: actualizar fecha_ultima_evaluacion
# ══════════════════════════════════════════════════════════════════════════════
class TestEfectoSecundario:

    def test_registrar_seguimiento_actualiza_fecha_norma(
        self, cumplimiento_service, mock_norma_repo
    ):
        """
        Tras registrar un seguimiento la norma debe quedar con
        fecha_ultima_evaluacion = fecha del seguimiento.
        """
        fecha_eval = date(2025, 11, 20)
        seg = _seg_valido(id_norma=7, fecha_evaluacion=fecha_eval)

        cumplimiento_service.registrar_seguimiento(seg)

        mock_norma_repo.actualizar_fecha_ultima_evaluacion.assert_called_once_with(
            7, fecha_eval
        )

    def test_si_repo_falla_norma_no_se_actualiza(
        self, cumplimiento_service, mock_repo_seguimiento, mock_norma_repo
    ):
        """
        Si el repositorio de seguimiento lanza error, la norma
        no debe ser actualizada (transaccionalidad conceptual).
        """
        mock_repo_seguimiento.registrar.side_effect = RuntimeError("BD error")
        seg = _seg_valido()

        with pytest.raises(RuntimeError):
            cumplimiento_service.registrar_seguimiento(seg)

        mock_norma_repo.actualizar_fecha_ultima_evaluacion.assert_not_called()


# ══════════════════════════════════════════════════════════════════════════════
# Permisos
# ══════════════════════════════════════════════════════════════════════════════
class TestPermisosCumplimiento:

    def test_registrar_verifica_permiso(
        self, cumplimiento_service, mock_auth
    ):
        cumplimiento_service.registrar_seguimiento(_seg_valido())
        mock_auth.verificar_permiso_escritura.assert_called_once()
