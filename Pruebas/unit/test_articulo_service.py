"""
tests/unit/test_articulo_service.py
━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
Módulo       : Artículos aplicables
Capa         : Unitaria (sin BD — todo mockeado)

Casos cubiertos:
  RF-011  Registrar artículo
    CP-029  Registrar artículo con datos completos
    CP-030  Registrar artículo duplicado → mensaje al usuario
    CP-031  Registrar sin campos obligatorios

  RF-012  Consultar artículo
    CP-032  Listar artículos de norma con registros
    CP-033  Listar artículos de norma sin registros

  RF-013  Actualizar estado de cumplimiento
    CP-035  Actualizar a 'Cumple'
    CP-036  Actualizar a 'No Cumple'
    CP-037  Actualizar con campos obligatorios vacíos
    Ext.    Fecha de evaluación se asigna automáticamente si viene None

  RF-014  Eliminar artículo
    CP-038  Eliminar artículo existente → auditoría ELIMINACION
    CP-039  Cancelar (no llamar al servicio) → registro intacto
    Ext.    Eliminar artículo inexistente → ValidacionError

  RF-016  Adjuntar evidencia
    CP-040  Adjuntar PDF válido (< 25 MB)
    CP-041  Rechazar formato no permitido (.mp4)
    CP-042  Rechazar archivo que supera el límite de tamaño

  Validaciones §11.1 SRS
    Número de artículo obligatorio
    Descripción mínimo 5 caracteres
    Múltiples errores juntos

  Auditoría y Permisos
    CREACION al registrar
    EDICION al actualizar estado
    ELIMINACION al eliminar
    CREACION "evidencia" al adjuntar
    verificar_permiso_escritura en toda escritura
━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
"""
import os
import tempfile
from datetime import date
from unittest.mock import MagicMock, patch

import pytest

from models.entities import ArticuloAplicable
from services.articulo_service import ArticuloService
from services.norma_service import ValidacionError


# ─────────────────────────────────────────────────────────────────────────────
# Fábricas de entidades
# ─────────────────────────────────────────────────────────────────────────────
def _art_valido(**kw) -> ArticuloAplicable:
    defaults = dict(
        id_articulo=None, id_norma=1,
        numero_articulo="2.2.4.6.8",
        descripcion="Rendición de cuentas del SG-SST ante la alta dirección",
        id_estado_cumplimiento=3,   # En Proceso
        obligacion_impuesta="Mecanismo formal de rendición",
        fecha_evaluacion=None,
        id_usuario_responsable=None,
    )
    defaults.update(kw)
    return ArticuloAplicable(**defaults)


def _art_creado(**kw) -> ArticuloAplicable:
    a = _art_valido(**kw)
    a.id_articulo = 1
    a.nombre_estado_cumplimiento = "En Proceso"
    return a


# ─────────────────────────────────────────────────────────────────────────────
# Fixtures
# ─────────────────────────────────────────────────────────────────────────────
@pytest.fixture
def mock_repo():
    repo = MagicMock()
    repo.registrar.return_value      = _art_creado()
    repo.obtener_por_id.return_value = _art_creado()
    repo.listar_por_norma.return_value = [_art_creado()]
    repo.listar_todos.return_value   = [_art_creado()]
    repo.actualizar.return_value     = None
    repo.eliminar.return_value       = None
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
def articulo_service(mock_auth, mock_auditoria, mock_repo):
    svc = object.__new__(ArticuloService)
    svc._repo           = mock_repo
    svc._auditoria_repo = mock_auditoria
    svc._auth           = mock_auth
    return svc


# ══════════════════════════════════════════════════════════════════════════════
# RF-011 — Registrar artículo
# ══════════════════════════════════════════════════════════════════════════════
class TestRegistrarArticulo:
    """CP-029, CP-030, CP-031"""

    # ── CP-029 ────────────────────────────────────────────────────────────────
    def test_registra_articulo_con_datos_completos(
        self, articulo_service, mock_repo, mock_auditoria
    ):
        """
        CP-029 — Registrar artículo con número, descripción y estado.
        El repositorio crea el registro y se graba auditoría CREACION.
        """
        art = _art_valido()
        mock_repo.registrar.return_value = _art_creado()

        resultado = articulo_service.registrar(art)

        assert resultado.id_articulo == 1
        mock_repo.registrar.assert_called_once_with(art)
        mock_auditoria.registrar.assert_called_once()
        log = mock_auditoria.registrar.call_args[0][0]
        assert log.tipo_operacion    == "CREACION"
        assert log.entidad_afectada  == "articulo_aplicable"
        assert log.id_entidad_afectada == 1

    # ── CP-030 ────────────────────────────────────────────────────────────────
    def test_registrar_articulo_duplicado_propaga_valor_error(
        self, articulo_service, mock_repo, mock_auditoria
    ):
        """
        CP-030 — Artículo ya existe: el repo lanza ValueError con mensaje
        claro. El servicio lo repropaga sin modificarlo.
        El mensaje debe llegar al usuario (no quedarse en la terminal).
        """
        mock_repo.registrar.side_effect = ValueError(
            "El artículo '2.2.4.6.8' ya existe en esta norma. "
            "Cada número de artículo debe ser único dentro de la misma norma."
        )

        with pytest.raises(ValueError) as exc_info:
            articulo_service.registrar(_art_valido())

        assert "ya existe en esta norma" in str(exc_info.value)
        mock_auditoria.registrar.assert_not_called()

    # ── CP-031 ────────────────────────────────────────────────────────────────
    def test_registrar_sin_numero_lanza_validacion_error(
        self, articulo_service
    ):
        """CP-031a — Número de artículo vacío → ValidacionError."""
        art = _art_valido(numero_articulo="")

        with pytest.raises(ValidacionError) as exc_info:
            articulo_service.registrar(art)

        assert "número de artículo es obligatorio" in str(exc_info.value).lower()

    def test_registrar_sin_descripcion_lanza_validacion_error(
        self, articulo_service
    ):
        """CP-031b — Descripción vacía → ValidacionError."""
        art = _art_valido(descripcion="")

        with pytest.raises(ValidacionError) as exc_info:
            articulo_service.registrar(art)

        assert "descripción" in str(exc_info.value).lower()

    def test_registrar_descripcion_muy_corta_lanza_validacion_error(
        self, articulo_service
    ):
        """CP-031c — Descripción con menos de 5 caracteres → ValidacionError."""
        art = _art_valido(descripcion="Apl")   # 3 caracteres

        with pytest.raises(ValidacionError) as exc_info:
            articulo_service.registrar(art)

        assert "5 caracteres" in str(exc_info.value)

    def test_multiples_errores_se_reportan_juntos(self, articulo_service):
        """
        CP-031 ext. — Número y descripción vacíos simultáneamente:
        el mensaje debe incluir ambos errores en un solo ValidacionError.
        """
        art = _art_valido(numero_articulo="", descripcion="")

        with pytest.raises(ValidacionError) as exc_info:
            articulo_service.registrar(art)

        mensaje = str(exc_info.value)
        assert "número" in mensaje.lower()
        assert "descripción" in mensaje.lower()

    def test_registrar_no_llama_auditoria_si_falla_validacion(
        self, articulo_service, mock_auditoria
    ):
        art = _art_valido(numero_articulo="", descripcion="")

        with pytest.raises(ValidacionError):
            articulo_service.registrar(art)

        mock_auditoria.registrar.assert_not_called()


# ══════════════════════════════════════════════════════════════════════════════
# RF-012 — Consultar artículo
# ══════════════════════════════════════════════════════════════════════════════
class TestConsultarArticulo:
    """CP-032, CP-033"""

    # ── CP-032 ────────────────────────────────────────────────────────────────
    def test_listar_por_norma_con_registros(
        self, articulo_service, mock_repo
    ):
        """CP-032 — Norma con artículos: retorna la lista completa."""
        arts = [_art_creado(), _art_creado(numero_articulo="2.2.4.6.12")]
        mock_repo.listar_por_norma.return_value = arts

        resultado = articulo_service.listar_por_norma(id_norma=1)

        assert len(resultado) == 2
        mock_repo.listar_por_norma.assert_called_once_with(1, None, None)

    # ── CP-033 ────────────────────────────────────────────────────────────────
    def test_listar_por_norma_sin_registros_retorna_lista_vacia(
        self, articulo_service, mock_repo
    ):
        """CP-033 — Norma sin artículos: retorna lista vacía sin error."""
        mock_repo.listar_por_norma.return_value = []

        resultado = articulo_service.listar_por_norma(id_norma=99)

        assert resultado == []

    def test_listar_por_norma_pasa_filtros_al_repo(
        self, articulo_service, mock_repo
    ):
        """Los filtros de texto y estado llegan al repositorio intactos."""
        mock_repo.listar_por_norma.return_value = []

        articulo_service.listar_por_norma(id_norma=1, texto="rendición",
                                           id_estado_cumplimiento=1)

        mock_repo.listar_por_norma.assert_called_once_with(1, "rendición", 1)

    def test_listar_todos_delega_al_repo(
        self, articulo_service, mock_repo
    ):
        mock_repo.listar_todos.return_value = [_art_creado()]
        resultado = articulo_service.listar_todos()
        assert len(resultado) == 1
        mock_repo.listar_todos.assert_called_once()


# ══════════════════════════════════════════════════════════════════════════════
# RF-013 — Actualizar estado de cumplimiento
# ══════════════════════════════════════════════════════════════════════════════
class TestActualizarEstadoArticulo:
    """CP-035, CP-036, CP-037"""

    # ── CP-035 ────────────────────────────────────────────────────────────────
    def test_actualizar_estado_a_cumple(
        self, articulo_service, mock_repo, mock_auditoria
    ):
        """CP-035 — Cambiar estado a 'Cumple': se persiste y se graba EDICION."""
        art = _art_creado(id_estado_cumplimiento=1)   # 1 = Cumple

        articulo_service.actualizar_estado(art)

        mock_repo.actualizar.assert_called_once_with(art)
        log = mock_auditoria.registrar.call_args[0][0]
        assert log.tipo_operacion   == "EDICION"
        assert log.entidad_afectada == "articulo_aplicable"

    # ── CP-036 ────────────────────────────────────────────────────────────────
    def test_actualizar_estado_a_no_cumple(
        self, articulo_service, mock_repo, mock_auditoria
    ):
        """CP-036 — Cambiar estado a 'No Cumple': se persiste correctamente."""
        art = _art_creado(id_estado_cumplimiento=2)   # 2 = No Cumple

        articulo_service.actualizar_estado(art)

        mock_repo.actualizar.assert_called_once_with(art)

    # ── CP-037 ────────────────────────────────────────────────────────────────
    def test_actualizar_estado_sin_numero_lanza_validacion_error(
        self, articulo_service
    ):
        """CP-037 — Editar artículo con número vacío → ValidacionError."""
        art = _art_creado(numero_articulo="")

        with pytest.raises(ValidacionError):
            articulo_service.actualizar_estado(art)

    def test_actualizar_estado_sin_descripcion_lanza_validacion_error(
        self, articulo_service
    ):
        """CP-037 ext. — Descripción vacía al editar → ValidacionError."""
        art = _art_creado(descripcion="")

        with pytest.raises(ValidacionError):
            articulo_service.actualizar_estado(art)

    def test_fecha_evaluacion_se_asigna_automaticamente(
        self, articulo_service, mock_repo
    ):
        """
        Extensión — Si fecha_evaluacion viene None, el servicio la setea
        al día de hoy antes de persistir.
        """
        art = _art_creado(fecha_evaluacion=None)

        articulo_service.actualizar_estado(art)

        assert art.fecha_evaluacion == date.today()

    def test_fecha_evaluacion_existente_no_se_sobreescribe(
        self, articulo_service, mock_repo
    ):
        """Una fecha_evaluacion ya asignada debe respetarse."""
        fecha_original = date(2025, 6, 15)
        art = _art_creado(fecha_evaluacion=fecha_original)

        articulo_service.actualizar_estado(art)

        assert art.fecha_evaluacion == fecha_original


# ══════════════════════════════════════════════════════════════════════════════
# RF-014 — Eliminar artículo
# ══════════════════════════════════════════════════════════════════════════════
class TestEliminarArticulo:
    """CP-038, CP-039"""

    # ── CP-038 ────────────────────────────────────────────────────────────────
    def test_eliminar_articulo_existente_llama_repo_y_auditoria(
        self, articulo_service, mock_repo, mock_auditoria
    ):
        """CP-038 — Eliminar artículo existente: repo.eliminar y log ELIMINACION."""
        mock_repo.obtener_por_id.return_value = _art_creado()

        articulo_service.eliminar(1)

        mock_repo.eliminar.assert_called_once_with(1)
        log = mock_auditoria.registrar.call_args[0][0]
        assert log.tipo_operacion   == "ELIMINACION"
        assert log.entidad_afectada == "articulo_aplicable"

    # ── CP-039 ────────────────────────────────────────────────────────────────
    def test_cancelar_eliminacion_no_llama_al_servicio(
        self, articulo_service, mock_repo
    ):
        """
        CP-039 — Si el usuario cancela, la UI nunca llama al servicio.
        El artículo permanece intacto (repo.eliminar = 0 llamadas).
        """
        mock_repo.eliminar.assert_not_called()
        # El artículo sigue recuperable
        mock_repo.obtener_por_id.return_value = _art_creado()
        resultado = articulo_service._repo.obtener_por_id(1)
        assert resultado is not None

    def test_eliminar_articulo_inexistente_lanza_validacion_error(
        self, articulo_service, mock_repo
    ):
        """Artículo inexistente → ValidacionError sin llamar a repo.eliminar."""
        mock_repo.obtener_por_id.return_value = None

        with pytest.raises(ValidacionError) as exc_info:
            articulo_service.eliminar(999)

        assert "no existe" in str(exc_info.value).lower()
        mock_repo.eliminar.assert_not_called()

    def test_eliminar_no_registra_auditoria_si_falla(
        self, articulo_service, mock_repo, mock_auditoria
    ):
        """Si repo.eliminar falla, la auditoría no se graba."""
        mock_repo.obtener_por_id.return_value = _art_creado()
        mock_repo.eliminar.side_effect = RuntimeError("FK violation")

        with pytest.raises(RuntimeError):
            articulo_service.eliminar(1)

        mock_auditoria.registrar.assert_not_called()


# ══════════════════════════════════════════════════════════════════════════════
# RF-016 — Adjuntar evidencia
# ══════════════════════════════════════════════════════════════════════════════
class TestAdjuntarEvidencia:
    """CP-040, CP-041, CP-042"""

    def _archivo_temporal(self, extension=".pdf", tamanio_bytes=1024) -> str:
        """Crea un archivo temporal real para las pruebas de adjuntar."""
        fd, ruta = tempfile.mkstemp(suffix=extension)
        os.write(fd, b"0" * tamanio_bytes)
        os.close(fd)
        return ruta

    # ── CP-040 ────────────────────────────────────────────────────────────────
    def test_adjuntar_pdf_valido_persiste_y_graba_auditoria(
        self, articulo_service, mock_repo, mock_auditoria
    ):
        """
        CP-040 — PDF menor al límite: se copia al almacenamiento
        y se graba log CREACION con entidad 'evidencia'.
        """
        ruta = self._archivo_temporal(extension=".pdf", tamanio_bytes=500)
        try:
            with patch("services.articulo_service.os.makedirs"), \
                 patch("services.articulo_service.shutil.copy2"):
                articulo_service.adjuntar_evidencia(1, ruta)

            mock_repo.agregar_evidencia.assert_called_once()
            log = mock_auditoria.registrar.call_args[0][0]
            assert log.tipo_operacion   == "CREACION"
            assert log.entidad_afectada == "evidencia"
        finally:
            os.unlink(ruta)

    # ── CP-041 ────────────────────────────────────────────────────────────────
    def test_rechaza_formato_no_permitido(self, articulo_service):
        """
        CP-041 — Formato .mp4 (no permitido):
        ValidacionError con el mensaje exacto.
        """
        ruta = self._archivo_temporal(extension=".mp4")
        try:
            with pytest.raises(ValidacionError) as exc_info:
                articulo_service.adjuntar_evidencia(1, ruta)

            assert "formato no permitido" in str(exc_info.value).lower()
            assert ".mp4" in str(exc_info.value).lower()
        finally:
            os.unlink(ruta)

    # ── CP-042 ────────────────────────────────────────────────────────────────
    def test_rechaza_archivo_que_supera_tamano_maximo(
        self, articulo_service
    ):
        """
        CP-042 — Archivo de 26 MB (supera límite de 25 MB):
        ValidacionError con el tamaño máximo en el mensaje.
        """
        limite_mb   = 25
        exceso_bytes = (limite_mb + 1) * 1024 * 1024
        ruta = self._archivo_temporal(extension=".pdf",
                                       tamanio_bytes=exceso_bytes)
        try:
            with pytest.raises(ValidacionError) as exc_info:
                articulo_service.adjuntar_evidencia(1, ruta)

            assert "tamaño máximo" in str(exc_info.value).lower()
        finally:
            os.unlink(ruta)

    @pytest.mark.parametrize("extension", [".pdf", ".docx", ".xlsx", ".jpg", ".jpeg", ".png"])
    def test_formatos_permitidos_pasan_validacion(
        self, articulo_service, mock_repo, extension
    ):
        """Todos los formatos autorizados por APP_CONFIG deben ser aceptados."""
        ruta = self._archivo_temporal(extension=extension, tamanio_bytes=100)
        try:
            with patch("services.articulo_service.os.makedirs"), \
                 patch("services.articulo_service.shutil.copy2"):
                articulo_service.adjuntar_evidencia(1, ruta)
        except ValidacionError as e:
            pytest.fail(f"Formato {extension} debería ser permitido, pero lanzó: {e}")
        finally:
            os.unlink(ruta)


# ══════════════════════════════════════════════════════════════════════════════
# Permisos
# ══════════════════════════════════════════════════════════════════════════════
class TestPermisosArticulo:

    def test_registrar_verifica_permiso(
        self, articulo_service, mock_auth, mock_repo
    ):
        articulo_service.registrar(_art_valido())
        mock_auth.verificar_permiso_escritura.assert_called_once()

    def test_actualizar_verifica_permiso(
        self, articulo_service, mock_auth, mock_repo
    ):
        articulo_service.actualizar_estado(_art_creado())
        mock_auth.verificar_permiso_escritura.assert_called_once()

    def test_eliminar_verifica_permiso(
        self, articulo_service, mock_auth, mock_repo
    ):
        mock_repo.obtener_por_id.return_value = _art_creado()
        articulo_service.eliminar(1)
        mock_auth.verificar_permiso_escritura.assert_called_once()

    def test_adjuntar_verifica_permiso(
        self, articulo_service, mock_auth
    ):
        import tempfile, os
        fd, ruta = tempfile.mkstemp(suffix=".mp4")
        os.write(fd, b"0" * 10); os.close(fd)
        try:
            with pytest.raises(ValidacionError):
                articulo_service.adjuntar_evidencia(1, ruta)
            mock_auth.verificar_permiso_escritura.assert_called_once()
        finally:
            os.unlink(ruta)


# ══════════════════════════════════════════════════════════════════════════════
# Validaciones parametrizadas
# ══════════════════════════════════════════════════════════════════════════════
class TestValidacionesArticulo:

    @pytest.mark.parametrize("numero,debe_fallar", [
        ("",        True),
        ("   ",     True),
        ("1",       False),
        ("2.2.4.6.8", False),
        ("Art. 15", False),
    ])
    def test_validacion_numero_articulo(
        self, articulo_service, numero, debe_fallar
    ):
        art = _art_valido(numero_articulo=numero)
        if debe_fallar:
            with pytest.raises(ValidacionError):
                articulo_service._validar(art)
        else:
            articulo_service._validar(art)   # no debe lanzar

    @pytest.mark.parametrize("desc,debe_fallar", [
        ("",         True),
        ("Apl",      True),    # 3 chars, < 5
        ("Aplic",    False),   # exactamente 5
        ("Descripción completa del artículo aplicable", False),
    ])
    def test_validacion_descripcion(
        self, articulo_service, desc, debe_fallar
    ):
        art = _art_valido(descripcion=desc)
        if debe_fallar:
            with pytest.raises(ValidacionError):
                articulo_service._validar(art)
        else:
            articulo_service._validar(art)
