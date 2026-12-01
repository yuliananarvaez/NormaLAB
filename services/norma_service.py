"""
Servicio de Gestión Normativa. RF-002, RF-004, RF-005, RF-006, RF-007,
RF-022. Versionado (RF-003/RNF-007), validaciones (Sección 11.1 SRS) y
auditoría de toda operación de escritura (RNF-006/RNF-007).
"""
import json
from datetime import date
from typing import Optional

from db.connection import get_cursor
from models.entities import LogAuditoria, Norma
from repositories.auditoria_repository import AuditoriaRepository
from repositories.norma_repository import NormaRepository
from services.auth_service import AuthService


class ValidacionError(Exception):
    pass


class NormaService:

    def __init__(self, auth_service: AuthService):
        self._repo = NormaRepository()
        self._auditoria_repo = AuditoriaRepository()
        self._auth = auth_service

    # ---- RF-005 Buscar / RF-002 Consultar total -------------------------
    def buscar(self, texto: Optional[str] = None, id_estado_vigencia: Optional[int] = None,
               id_tipo_norma: Optional[int] = None,
               id_estado_cumplimiento: Optional[int] = None) -> list[Norma]:
        return self._repo.listar(filtro_texto=texto, id_estado_vigencia=id_estado_vigencia,
                                  id_tipo_norma=id_tipo_norma,
                                  id_estado_cumplimiento=id_estado_cumplimiento)

    def buscar_sin_cumplimiento(self) -> list[Norma]:
        """Solo normas que aún NO cumplen o sin evaluar, para el módulo de Acciones correctivas."""
        return self._repo.listar_sin_cumplimiento()

    def buscar_no_cumple(self) -> list[Norma]:
        """Normas cuyo último seguimiento tiene estado 'No Cumple'."""
        return self._repo.listar_no_cumple()

    def matriz_expandida(self) -> list[dict]:
        """Datos completos de todas las normas + artículos + cumplimiento + acciones."""
        return self._repo.matriz_expandida()

    def obtener_por_id(self, id_norma: int) -> Optional[Norma]:
        return self._repo.obtener_por_id(id_norma)

    def contar_total(self) -> int:
        return self._repo.contar_total()

    def resumen_cumplimiento(self) -> dict:
        """RF-001: indicadores del dashboard."""
        return self._repo.resumen_cumplimiento()

    def proximas_revisiones(self, dias: int = 30) -> list[dict]:
        return self._repo.proximas_revisiones(dias)

    # ---- RF-007 Registrar norma ------------------------------------------
    def registrar(self, norma: Norma) -> Norma:
        self._auth.verificar_permiso_escritura()
        self._validar(norma)
        norma_creada = self._repo.crear(norma)
        usuario = self._auth.obtener_usuario_actual()
        self._auditoria_repo.registrar(LogAuditoria(
            id_log=None, id_usuario=usuario.id_usuario, tipo_operacion="CREACION",
            entidad_afectada="norma", id_entidad_afectada=norma_creada.id_norma,
            descripcion_registro=f"Nueva norma registrada — {norma_creada.nombre_tipo_norma} {norma_creada.numero}/{norma_creada.anio}: {norma_creada.titulo[:60]}",
        ))
        return norma_creada

    # ---- RF-006 Editar norma (con versionado) ----------------------------
    def editar(self, norma: Norma) -> None:
        self._auth.verificar_permiso_escritura()
        self._validar(norma)
        anterior = self._repo.obtener_por_id(norma.id_norma)
        if not anterior:
            raise ValidacionError(f"No existe una norma con id {norma.id_norma}.")

        usuario = self._auth.obtener_usuario_actual()
        with get_cursor(commit=True) as cur:
            cur.execute(
                "SELECT COALESCE(MAX(numero_version), 0) + 1 AS siguiente FROM version_norma WHERE id_norma = %s",
                (norma.id_norma,),
            )
            siguiente_version = cur.fetchone()["siguiente"]
            cur.execute(
                """
                INSERT INTO version_norma (id_norma, numero_version, contenido_anterior)
                VALUES (%s, %s, %s)
                """,
                (norma.id_norma, siguiente_version,
                 json.dumps(self._serializar(anterior), default=str)),
            )

        self._repo.actualizar(norma)
        self._auditoria_repo.registrar(LogAuditoria(
            id_log=None, id_usuario=usuario.id_usuario, tipo_operacion="EDICION",
            entidad_afectada="norma", id_entidad_afectada=norma.id_norma,
            descripcion_registro=f"Actualización de norma — {norma.nombre_tipo_norma} {norma.numero}/{norma.anio}: {norma.titulo[:60]}",
            detalle={"version_anterior": siguiente_version - 1},
        ))

    def historial_versiones(self, id_norma: int) -> list[dict]:
        """RF-003: trazabilidad de cambios normativos."""
        with get_cursor() as cur:
            cur.execute(
                """
                SELECT v.numero_version, v.contenido_anterior, v.fecha_version
                FROM version_norma v
                WHERE v.id_norma = %s
                ORDER BY v.numero_version DESC
                """,
                (id_norma,),
            )
            return [dict(row) for row in cur.fetchall()]

    # ---- RF-022 Eliminar norma --------------------------------------------
    def eliminar(self, id_norma: int) -> None:
        self._auth.verificar_permiso_escritura()
        norma = self._repo.obtener_por_id(id_norma)
        if not norma:
            raise ValidacionError(f"No existe una norma con id {id_norma}.")
        # Registrar auditoría ANTES de eliminar para conservar evidencia
        usuario = self._auth.obtener_usuario_actual()
        self._auditoria_repo.registrar(LogAuditoria(
            id_log=None, id_usuario=usuario.id_usuario, tipo_operacion="ELIMINACION",
            entidad_afectada="norma", id_entidad_afectada=id_norma,
            descripcion_registro=f"Eliminación: {norma.nombre_tipo_norma} {norma.numero}/{norma.anio} — {norma.titulo}",
        ))
        self._repo.eliminar(id_norma)

    # ---- Validaciones (Sección 11.1 SRS) ----------------------------------
    @staticmethod
    def _validar(norma: Norma) -> None:
        from ui.components.validators import validar_guardar
        import re

        errores_raw = validar_guardar([
            (str(norma.numero or ""),    "alfanum", "Número de norma", True),
            (str(norma.anio or ""),      "anio",    "Año",            True),
            (str(norma.titulo or ""),    "desc",    "Título",         True),
        ], accion="guardar")

        # Validaciones adicionales de backend
        if norma.responsable_cargo:
            v = norma.responsable_cargo.strip()
            if any(c.isdigit() for c in v):
                errores_raw.append(
                    "No es posible guardar. El campo 'Responsable' solo permite letras y espacios. "
                    "Retire los números ingresados.")

        if errores_raw:
            raise ValidacionError("\n".join(errores_raw))

    @staticmethod
    def _serializar(norma: Norma) -> dict:
        return {
            "numero": norma.numero, "anio": norma.anio, "titulo": norma.titulo,
            "descripcion": norma.descripcion, "id_estado_vigencia": norma.id_estado_vigencia,
            "id_tipo_norma": norma.id_tipo_norma, "id_entidad_emisora": norma.id_entidad_emisora,
            "fecha_vigencia": norma.fecha_vigencia,
            "id_frecuencia_seguimiento": norma.id_frecuencia_seguimiento,
        }
