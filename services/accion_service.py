"""
Servicio de Acciones Correctivas. RF-018 Registrar, RF-019 Consultar,
RF-024 Eliminar. HU-008.
"""
from datetime import date

from models.entities import AccionCorrectiva, LogAuditoria
from repositories.accion_repository import AccionCorrectivaRepository
from repositories.auditoria_repository import AuditoriaRepository
from services.auth_service import AuthService
from services.norma_service import ValidacionError


class AccionCorrectivaService:

    def __init__(self, auth_service: AuthService):
        self._repo = AccionCorrectivaRepository()
        self._auditoria_repo = AuditoriaRepository()
        self._auth = auth_service

    def _nombre_norma(self, id_norma: int) -> str:
        """Descripción legible de la norma para el log de auditoría."""
        try:
            from repositories.norma_repository import NormaRepository
            norma = NormaRepository().obtener_por_id(id_norma)
            if norma:
                return f"{norma.nombre_tipo_norma} {norma.numero}/{norma.anio}"
        except Exception:
            pass
        return f"norma #{id_norma}"

    def listar(self, id_estado_accion: int | None = None) -> list[AccionCorrectiva]:
        return self._repo.listar(id_estado_accion)

    def _completar_desde_seguimiento(self, accion: AccionCorrectiva) -> None:
        """La acción se hace sobre un seguimiento 'No Cumple': de él se toman la
        norma y el responsable (el mismo registrado en Normas legales)."""
        if not accion.id_seguimiento:
            raise ValidacionError(
                "No es posible guardar. Seleccione el seguimiento 'No Cumple' "
                "sobre el que se registra la acción correctiva.")
        from db.connection import get_cursor
        with get_cursor() as cur:
            cur.execute(
                """SELECT sc.id_norma, ec.nombre_estado, n.responsable_cargo
                   FROM seguimiento_cumplimiento sc
                   JOIN estado_cumplimiento ec ON ec.id_estado_cumplimiento = sc.id_estado_cumplimiento
                   JOIN norma n ON n.id_norma = sc.id_norma
                   WHERE sc.id_seguimiento = %s""",
                (accion.id_seguimiento,))
            fila = cur.fetchone()
        if not fila:
            raise ValidacionError("El seguimiento seleccionado ya no existe.")
        if fila["nombre_estado"] != "No Cumple":
            raise ValidacionError(
                "Las acciones correctivas solo se registran sobre seguimientos 'No Cumple'.")
        accion.id_norma = fila["id_norma"]
        accion.nombre_responsable = fila["responsable_cargo"]

    def registrar(self, accion: AccionCorrectiva) -> AccionCorrectiva:
        self._auth.verificar_permiso_escritura()
        self._completar_desde_seguimiento(accion)
        self._validar(accion)
        usuario = self._auth.obtener_usuario_actual()
        accion.id_usuario_registro = usuario.id_usuario
        accion.codigo = self._repo.generar_siguiente_codigo(date.today().year)
        creada = self._repo.crear(accion)
        self._auditoria_repo.registrar(LogAuditoria(
            id_log=None, id_usuario=usuario.id_usuario, tipo_operacion="CREACION",
            entidad_afectada="accion_correctiva", id_entidad_afectada=creada.id_accion,
            descripcion_registro=f"Nueva acción correctiva — {self._nombre_norma(accion.id_norma)}: {accion.descripcion[:60]}",
        ))
        return creada

    def actualizar(self, accion: AccionCorrectiva) -> None:
        """RF-019: edita los campos de una acción correctiva existente."""
        self._auth.verificar_permiso_escritura()
        self._completar_desde_seguimiento(accion)
        self._validar(accion)
        self._repo.actualizar(accion)
        usuario = self._auth.obtener_usuario_actual()
        self._auditoria_repo.registrar(LogAuditoria(
            id_log=None, id_usuario=usuario.id_usuario, tipo_operacion="EDICION",
            entidad_afectada="accion_correctiva", id_entidad_afectada=accion.id_accion,
            descripcion_registro=f"Actualización de acción correctiva — {self._nombre_norma(accion.id_norma)}: {accion.descripcion[:60]}",
        ))

    def cambiar_estado(self, id_accion: int, id_estado_accion: int, cerrar: bool = False) -> None:
        self._auth.verificar_permiso_escritura()
        fecha_cierre = date.today() if cerrar else None
        self._repo.actualizar_estado(id_accion, id_estado_accion, fecha_cierre)
        usuario = self._auth.obtener_usuario_actual()
        self._auditoria_repo.registrar(LogAuditoria(
            id_log=None, id_usuario=usuario.id_usuario, tipo_operacion="EDICION",
            entidad_afectada="accion_correctiva", id_entidad_afectada=id_accion,
            descripcion_registro="Cambio de estado de acción correctiva",
        ))

    def eliminar(self, id_accion: int) -> None:
        """RF-024."""
        self._auth.verificar_permiso_escritura()
        accion = self._repo.obtener_por_id(id_accion)
        if not accion:
            raise ValidacionError(f"No existe una acción correctiva con id {id_accion}.")
        # Registrar auditoría ANTES de eliminar
        usuario = self._auth.obtener_usuario_actual()
        self._auditoria_repo.registrar(LogAuditoria(
            id_log=None, id_usuario=usuario.id_usuario, tipo_operacion="ELIMINACION",
            entidad_afectada="accion_correctiva", id_entidad_afectada=id_accion,
            descripcion_registro=f"Eliminación de acción correctiva — {self._nombre_norma(accion.id_norma)}",
        ))
        self._repo.eliminar(id_accion)

    @staticmethod
    def _validar(accion: AccionCorrectiva) -> None:
        from ui.components.validators import validar_guardar
        errores_raw = validar_guardar([
            (str(accion.descripcion or ""), "desc",  "Descripción de la acción", True),
        ], accion="guardar")

        if not accion.fecha_compromiso:
            errores_raw.append(
                "No es posible guardar. La fecha límite es obligatoria.")
        elif accion.fecha_compromiso < date.today():
            errores_raw.append(
                "No es posible guardar. La fecha límite no puede ser una fecha pasada. "
                "Seleccione una fecha presente o futura.")

        if accion.nombre_responsable:
            v = accion.nombre_responsable.strip()
            import re
            if any(c.isdigit() for c in v):
                errores_raw.append(
                    "No es posible guardar. El campo 'Responsable' solo permite letras y espacios.")

        if errores_raw:
            raise ValidacionError("\n".join(errores_raw))
