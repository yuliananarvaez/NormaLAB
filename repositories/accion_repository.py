"""
Repositorio de Acciones Correctivas (tarjetas "AC-2026-003" del mockup).
RF-018, RF-019, RF-024, HU-008.
"""
from typing import Optional

from db.connection import get_cursor
from models.entities import AccionCorrectiva

_SELECT_BASE = """
    SELECT ac.id_accion, ac.codigo, ac.id_norma, ac.id_articulo,
           ac.articulo_relacionado_texto, ac.descripcion, ac.id_estado_accion,
           ac.nombre_responsable, ac.fecha_apertura, ac.fecha_compromiso,
           ac.fecha_cierre, ac.id_usuario_responsable, ac.id_usuario_registro,
           eac.nombre_estado AS nombre_estado_accion,
           (t.nombre_tipo || ' ' || n.numero || '/' || n.anio) AS norma_titulo,
           ac.id_seguimiento, sc.fecha_evaluacion AS fecha_seguimiento,
           sc.acciones_mejora
    FROM accion_correctiva ac
    JOIN estado_accion_correctiva eac ON eac.id_estado_accion = ac.id_estado_accion
    JOIN norma n ON n.id_norma = ac.id_norma
    JOIN tipo_norma t ON t.id_tipo_norma = n.id_tipo_norma
    LEFT JOIN seguimiento_cumplimiento sc ON sc.id_seguimiento = ac.id_seguimiento
"""


class AccionCorrectivaRepository:

    def listar(self, id_estado_accion: Optional[int] = None) -> list[AccionCorrectiva]:
        sql = _SELECT_BASE
        parametros = ()
        if id_estado_accion:
            sql += " WHERE ac.id_estado_accion = %s"
            parametros = (id_estado_accion,)
        sql += " ORDER BY ac.fecha_compromiso ASC"
        with get_cursor() as cur:
            cur.execute(sql, parametros)
            return [self._map(row) for row in cur.fetchall()]

    def obtener_por_id(self, id_accion: int) -> Optional[AccionCorrectiva]:
        with get_cursor() as cur:
            cur.execute(_SELECT_BASE + " WHERE ac.id_accion = %s", (id_accion,))
            row = cur.fetchone()
            return self._map(row) if row else None

    def generar_siguiente_codigo(self, anio: int) -> str:
        with get_cursor() as cur:
            # MAX en vez de COUNT: si se eliminó una acción, COUNT+1 repetía un código
            # existente y el INSERT fallaba por la restricción UNIQUE.
            cur.execute(
                "SELECT COALESCE(MAX(CAST(SUBSTRING(codigo FROM '[0-9]+$') AS INTEGER)), 0) AS ultimo "
                "FROM accion_correctiva WHERE codigo LIKE %s",
                (f"AC-{anio}-%",),
            )
            siguiente = cur.fetchone()["ultimo"] + 1
            return f"AC-{anio}-{siguiente:03d}"

    def crear(self, accion: AccionCorrectiva) -> AccionCorrectiva:
        with get_cursor(commit=True) as cur:
            cur.execute(
                """
                INSERT INTO accion_correctiva (codigo, id_norma, id_seguimiento, id_articulo,
                                                 articulo_relacionado_texto, descripcion,
                                                 id_estado_accion, nombre_responsable,
                                                 fecha_compromiso, id_usuario_responsable,
                                                 id_usuario_registro)
                VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s)
                RETURNING id_accion, fecha_apertura
                """,
                (accion.codigo, accion.id_norma, accion.id_seguimiento, accion.id_articulo,
                 accion.articulo_relacionado_texto, accion.descripcion, accion.id_estado_accion,
                 accion.nombre_responsable, accion.fecha_compromiso,
                 accion.id_usuario_responsable, accion.id_usuario_registro),
            )
            result = cur.fetchone()
            accion.id_accion = result["id_accion"]
            accion.fecha_apertura = result["fecha_apertura"]
            return accion

    def actualizar(self, accion: AccionCorrectiva) -> None:
        """Actualiza los campos editables de una acción correctiva (RF-019)."""
        with get_cursor(commit=True) as cur:
            cur.execute(
                """
                UPDATE accion_correctiva
                SET id_norma = %s, id_seguimiento = %s,
                    articulo_relacionado_texto = %s, descripcion = %s,
                    id_estado_accion = %s, nombre_responsable = %s, fecha_compromiso = %s,
                    fecha_cierre = CASE
                        WHEN %s = (SELECT id_estado_accion FROM estado_accion_correctiva
                                   WHERE nombre_estado = 'Cerrada')
                        THEN COALESCE(fecha_cierre, CURRENT_DATE) ELSE NULL END
                WHERE id_accion = %s
                """,
                (accion.id_norma, accion.id_seguimiento,
                 accion.articulo_relacionado_texto, accion.descripcion,
                 accion.id_estado_accion, accion.nombre_responsable,
                 accion.fecha_compromiso, accion.id_estado_accion, accion.id_accion),
            )

    def actualizar_estado(self, id_accion: int, id_estado_accion: int,
                            fecha_cierre=None) -> None:
        with get_cursor(commit=True) as cur:
            cur.execute(
                "UPDATE accion_correctiva SET id_estado_accion = %s, fecha_cierre = %s WHERE id_accion = %s",
                (id_estado_accion, fecha_cierre, id_accion),
            )

    def eliminar(self, id_accion: int) -> None:
        with get_cursor(commit=True) as cur:
            cur.execute("DELETE FROM accion_correctiva WHERE id_accion = %s", (id_accion,))

    @staticmethod
    def _map(row) -> AccionCorrectiva:
        return AccionCorrectiva(
            id_accion=row["id_accion"], codigo=row["codigo"], id_norma=row["id_norma"],
            id_articulo=row["id_articulo"],
            articulo_relacionado_texto=row["articulo_relacionado_texto"],
            descripcion=row["descripcion"], id_estado_accion=row["id_estado_accion"],
            nombre_responsable=row["nombre_responsable"], fecha_apertura=row["fecha_apertura"],
            fecha_compromiso=row["fecha_compromiso"], fecha_cierre=row["fecha_cierre"],
            id_usuario_responsable=row["id_usuario_responsable"],
            id_usuario_registro=row["id_usuario_registro"],
            nombre_estado_accion=row["nombre_estado_accion"], norma_titulo=row["norma_titulo"],
            id_seguimiento=row["id_seguimiento"], fecha_seguimiento=row["fecha_seguimiento"],
            acciones_mejora=row["acciones_mejora"],
        )
