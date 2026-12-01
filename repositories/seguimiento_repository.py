"""
Repositorio de Seguimiento de Cumplimiento v5.2.

  - acciones_realizadas → se presenta como "Acciones ejecutadas".
  - acciones_mejora     → "Acciones de mejora" (estado No Cumple).
  - listar_no_cumple()  → seguimientos sobre los que se registran
                          acciones correctivas.
"""
from typing import Optional

from db.connection import get_cursor
from models.entities import SeguimientoCumplimiento

_SELECT_BASE = """
    SELECT sc.id_seguimiento, sc.id_norma, sc.id_estado_cumplimiento,
           sc.nombre_responsable, sc.fecha_evaluacion,
           sc.acciones_realizadas, sc.acciones_mejora, sc.id_usuario_registro,
           sc.fecha_registro,
           ec.nombre_estado AS nombre_estado_cumplimiento
    FROM seguimiento_cumplimiento sc
    JOIN estado_cumplimiento ec ON ec.id_estado_cumplimiento = sc.id_estado_cumplimiento
"""


class SeguimientoRepository:

    def obtener_ultimo_por_norma(self, id_norma: int) -> Optional[SeguimientoCumplimiento]:
        with get_cursor() as cur:
            cur.execute(
                _SELECT_BASE + """
                WHERE sc.id_norma = %s
                ORDER BY sc.fecha_evaluacion DESC, sc.id_seguimiento DESC
                LIMIT 1
                """,
                (id_norma,),
            )
            row = cur.fetchone()
            return self._map(row) if row else None

    def listar_historial_por_norma(self, id_norma: int) -> list[SeguimientoCumplimiento]:
        with get_cursor() as cur:
            cur.execute(
                _SELECT_BASE + """
                WHERE sc.id_norma = %s
                ORDER BY sc.fecha_evaluacion DESC, sc.id_seguimiento DESC
                """,
                (id_norma,),
            )
            return [self._map(row) for row in cur.fetchall()]

    def listar_no_cumple(self) -> list[dict]:
        """Seguimientos con estado 'No Cumple', con los datos de su norma.

        Son los únicos sobre los que se puede registrar una acción correctiva.
        """
        with get_cursor() as cur:
            cur.execute(
                """
                SELECT sc.id_seguimiento, sc.id_norma, sc.fecha_evaluacion,
                       sc.nombre_responsable AS evaluador, sc.acciones_mejora,
                       n.id_tipo_norma, t.nombre_tipo, n.numero, n.anio, n.titulo,
                       n.descripcion, n.exigencia_legal, n.responsable_cargo,
                       (SELECT COUNT(*) FROM accion_correctiva ac
                         WHERE ac.id_seguimiento = sc.id_seguimiento) AS n_acciones
                FROM seguimiento_cumplimiento sc
                JOIN estado_cumplimiento ec ON ec.id_estado_cumplimiento = sc.id_estado_cumplimiento
                JOIN norma n ON n.id_norma = sc.id_norma
                JOIN tipo_norma t ON t.id_tipo_norma = n.id_tipo_norma
                WHERE ec.nombre_estado = 'No Cumple'
                ORDER BY sc.fecha_evaluacion DESC, sc.id_seguimiento DESC
                """
            )
            return [dict(row) for row in cur.fetchall()]

    def contar_acciones(self, id_seguimiento: int) -> int:
        with get_cursor() as cur:
            cur.execute(
                "SELECT COUNT(*) AS c FROM accion_correctiva WHERE id_seguimiento = %s",
                (id_seguimiento,),
            )
            return cur.fetchone()["c"]

    def eliminar(self, id_seguimiento: int) -> None:
        with get_cursor(commit=True) as cur:
            cur.execute(
                "DELETE FROM seguimiento_cumplimiento WHERE id_seguimiento = %s",
                (id_seguimiento,),
            )

    def registrar(self, seguimiento: SeguimientoCumplimiento) -> SeguimientoCumplimiento:
        with get_cursor(commit=True) as cur:
            cur.execute(
                """
                INSERT INTO seguimiento_cumplimiento
                    (id_norma, id_estado_cumplimiento, nombre_responsable,
                     fecha_evaluacion, acciones_realizadas, acciones_mejora,
                     id_usuario_registro)
                VALUES (%s, %s, %s, %s, %s, %s, %s)
                RETURNING id_seguimiento, fecha_registro
                """,
                (seguimiento.id_norma, seguimiento.id_estado_cumplimiento,
                 seguimiento.nombre_responsable, seguimiento.fecha_evaluacion,
                 seguimiento.acciones_realizadas, seguimiento.acciones_mejora,
                 seguimiento.id_usuario_registro),
            )
            result = cur.fetchone()
            seguimiento.id_seguimiento = result["id_seguimiento"]
            seguimiento.fecha_registro  = result["fecha_registro"]
            return seguimiento

    @staticmethod
    def _map(row) -> SeguimientoCumplimiento:
        return SeguimientoCumplimiento(
            id_seguimiento=row["id_seguimiento"],
            id_norma=row["id_norma"],
            id_estado_cumplimiento=row["id_estado_cumplimiento"],
            fecha_evaluacion=row["fecha_evaluacion"],
            id_usuario_registro=row["id_usuario_registro"],
            nombre_responsable=row["nombre_responsable"],
            acciones_realizadas=row["acciones_realizadas"],
            acciones_mejora=row["acciones_mejora"],
            fecha_registro=row["fecha_registro"],
            nombre_estado_cumplimiento=row["nombre_estado_cumplimiento"],
        )
