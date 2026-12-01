"""
Repositorio de Usuario. Capa de Persistencia: única responsable de
construir SQL y mapear filas a objetos de dominio (RNF-006, RNF-007).
"""
from typing import Optional

from db.connection import get_cursor
from models.entities import Usuario


class UsuarioRepository:

    def obtener_por_nombre_completo(self, nombre_completo: str) -> Optional[Usuario]:
        with get_cursor() as cur:
            cur.execute(
                """                SELECT u.id_usuario, u.nombre_usuario, u.nombre_completo,
                       u.contrasena_hash, u.id_rol, r.nombre_rol, u.activo, u.ultimo_acceso
                FROM usuario u
                JOIN rol r ON r.id_rol = u.id_rol
                WHERE u.nombre_completo = %s AND u.activo = TRUE
                """,
                (nombre_completo,),
            )
            row = cur.fetchone()
            return self._map(row) if row else None

    def obtener_por_nombre_usuario(self, nombre_usuario: str) -> Optional[Usuario]:
        with get_cursor() as cur:
            cur.execute(
                """
                SELECT u.id_usuario, u.nombre_usuario, u.nombre_completo,
                       u.contrasena_hash, u.id_rol, r.nombre_rol, u.activo, u.ultimo_acceso
                FROM usuario u
                JOIN rol r ON r.id_rol = u.id_rol
                WHERE u.nombre_usuario = %s
                """,
                (nombre_usuario,),
            )
            row = cur.fetchone()
            return self._map(row) if row else None

    def obtener_por_id(self, id_usuario: int) -> Optional[Usuario]:
        with get_cursor() as cur:
            cur.execute(
                """
                SELECT u.id_usuario, u.nombre_usuario, u.nombre_completo,
                       u.contrasena_hash, u.id_rol, r.nombre_rol, u.activo, u.ultimo_acceso
                FROM usuario u
                JOIN rol r ON r.id_rol = u.id_rol
                WHERE u.id_usuario = %s
                """,
                (id_usuario,),
            )
            row = cur.fetchone()
            return self._map(row) if row else None

    def crear(self, usuario: Usuario) -> Usuario:
        with get_cursor(commit=True) as cur:
            cur.execute(
                """
                INSERT INTO usuario (nombre_usuario, nombre_completo, contrasena_hash, id_rol, activo)
                VALUES (%s, %s, %s, %s, %s)
                RETURNING id_usuario
                """,
                (usuario.nombre_usuario, usuario.nombre_completo,
                 usuario.contrasena_hash, usuario.id_rol, usuario.activo),
            )
            usuario.id_usuario = cur.fetchone()["id_usuario"]
            return usuario

    def actualizar_ultimo_acceso(self, id_usuario: int) -> None:
        with get_cursor(commit=True) as cur:
            cur.execute(
                "UPDATE usuario SET ultimo_acceso = NOW() WHERE id_usuario = %s",
                (id_usuario,),
            )

    @staticmethod
    def _map(row) -> Usuario:
        return Usuario(
            id_usuario=row["id_usuario"],
            nombre_usuario=row["nombre_usuario"],
            nombre_completo=row["nombre_completo"],
            contrasena_hash=row["contrasena_hash"],
            id_rol=row["id_rol"],
            nombre_rol=row["nombre_rol"],
            activo=row["activo"],
            ultimo_acceso=row["ultimo_acceso"],
        )
