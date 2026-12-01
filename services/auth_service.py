"""
auth_service.py — Autenticación NormaLAB.

Login siempre por nombre_usuario (identificador estable en BD).
  'responsable' → Responsable SG-SST, acceso completo.
  'auditoria'   → Auditoría, solo lectura.
"""
import logging
from typing import Optional
from models.entities import Usuario
from utils.security import verificar_contrasena

logger = logging.getLogger("normalab.auth")

ROL_RESPONSABLE = "Responsable"
ROL_AUDITORIA   = "Auditoría"


class CredencialesInvalidasError(Exception):
    pass

class AccesoNoAutorizadoError(Exception):
    pass

class SesionExpiradaError(Exception):
    pass


class AuthService:

    def __init__(self):
        self._usuario_actual: Optional[Usuario] = None

    def iniciar_sesion(self, nombre_usuario: str, contrasena: str) -> Usuario:
        """Autentica por nombre_usuario + contraseña verificada con hash bcrypt."""
        from repositories.usuario_repository import UsuarioRepository
        repo = UsuarioRepository()

        nombre_usuario = nombre_usuario.strip()
        logger.info("Intento de login — usuario: '%s'", nombre_usuario)

        usuario = repo.obtener_por_nombre_usuario(nombre_usuario)

        if not usuario:
            logger.warning("Login fallido — usuario '%s' no encontrado en BD", nombre_usuario)
            raise CredencialesInvalidasError(
                f"Usuario '{nombre_usuario}' no encontrado. "
                "Es posible que la base de datos no se haya inicializado correctamente.")

        if not usuario.activo:
            logger.warning("Login fallido — usuario '%s' desactivado", nombre_usuario)
            raise CredencialesInvalidasError("El usuario está desactivado.")

        pwd_bd = (usuario.contrasena_hash or "").strip()

        if not pwd_bd:
            logger.warning("Usuario '%s' no tiene contraseña configurada", nombre_usuario)
            raise CredencialesInvalidasError(
                "El usuario no tiene contraseña configurada. Ejecute db/schema.sql.")

        if not pwd_bd.startswith(("$2b$", "$2a$", "$2y$")):
            logger.warning(
                "Usuario '%s' tiene contraseña en formato inválido (no es hash bcrypt).",
                nombre_usuario)
            raise CredencialesInvalidasError(
                "Contraseña en formato incompatible. "
                "Contacte a soporte para regenerar los usuarios.")

        if not verificar_contrasena(contrasena, pwd_bd):
            # Nunca escribir contraseñas en el log (la carpeta logs se envía a soporte).
            logger.warning("Login fallido — contraseña incorrecta para '%s'", nombre_usuario)
            raise CredencialesInvalidasError("Contraseña incorrecta.")

        repo.actualizar_ultimo_acceso(usuario.id_usuario)
        self._usuario_actual = usuario
        logger.info("Login exitoso — usuario '%s' (%s)", nombre_usuario, usuario.nombre_rol)
        return usuario

    # Alias para compatibilidad con código anterior
    def iniciar_sesion_por_nombre_completo(self, nombre_completo: str,
                                           contrasena: str) -> Usuario:
        """Redirige a iniciar_sesion buscando por nombre_completo → nombre_usuario."""
        from repositories.usuario_repository import UsuarioRepository
        repo = UsuarioRepository()
        usuario = repo.obtener_por_nombre_completo(nombre_completo.strip())
        if usuario:
            return self.iniciar_sesion(usuario.nombre_usuario, contrasena)
        raise CredencialesInvalidasError(
            f"Usuario '{nombre_completo}' no encontrado.")

    def requiere_contrasena(self) -> bool:
        return True

    def obtener_usuario_actual(self) -> Optional[Usuario]:
        return self._usuario_actual

    def es_auditoria(self) -> bool:
        """Identifica auditor por nombre_usuario — independiente del rol en BD."""
        if not self._usuario_actual:
            return False
        return self._usuario_actual.nombre_usuario == "auditoria"

    def es_responsable(self) -> bool:
        return bool(self._usuario_actual) and not self.es_auditoria()

    def verificar_permiso_escritura(self) -> None:
        if self.es_auditoria():
            raise AccesoNoAutorizadoError(
                "El usuario de Auditoría no tiene permisos de escritura.")

    def cerrar_sesion(self) -> None:
        self._usuario_actual = None

    def _validar_sesion_activa(self) -> None:
        pass