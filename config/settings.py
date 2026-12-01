"""
Configuración centralizada de NormaLAB.

Dos modos de base de datos:
  * Embebido (por defecto en el .exe): el servidor PostgreSQL portable vive en
    la carpeta de la aplicación y db/servidor_local.py lo enciende y apaga.
    Rellena DB_CONFIG en tiempo de ejecución con el puerto y la clave generados.
  * Externo (desarrollo): se leen las variables de entorno NORMALAB_DB_*.
"""
import os
from dataclasses import dataclass

from utils import paths


@dataclass
class DBConfig:
    host: str = os.getenv("NORMALAB_DB_HOST", "localhost")
    port: int = int(os.getenv("NORMALAB_DB_PORT", "5432"))
    database: str = os.getenv("NORMALAB_DB_NAME", "normalab")
    user: str = os.getenv("NORMALAB_DB_USER", "postgres")
    password: str = os.getenv("NORMALAB_DB_PASSWORD", "")


@dataclass(frozen=True)
class AppConfig:
    app_name: str = "NormaLAB"
    version: str = "2.0.0"
    institucion: str = "Institución Universitaria Colegio Mayor del Cauca"
    max_evidence_size_mb: int = 25          # RF-017 control de tamaño de adjuntos
    allowed_evidence_extensions: tuple = (".pdf", ".docx", ".xlsx", ".jpg", ".jpeg", ".png")
    session_timeout_minutes: int = 480       # RNF-006 control de acceso (jornada completa, sin login manual)
    log_dir: str = paths.carpeta_logs()
    assets_dir: str = paths.carpeta_assets()
    logo_path: str = paths.ruta_asset("logo_universidad.png")
    # Usuario de sistema autenticado automáticamente al iniciar la aplicación
    # (la interfaz ya no presenta pantalla de login; RNF-006 sigue activo a
    # nivel de roles y auditoría internamente).
    usuario_sistema: str = "sistema"


# DB_CONFIG es mutable a propósito: el servidor embebido lo actualiza al arrancar.
# Los demás módulos deben leerlo como `settings.DB_CONFIG` (no con `from ... import`).
DB_CONFIG = DBConfig()
APP_CONFIG = AppConfig()


def configurar_db(host: str, port: int, database: str, user: str, password: str) -> None:
    DB_CONFIG.host = host
    DB_CONFIG.port = port
    DB_CONFIG.database = database
    DB_CONFIG.user = user
    DB_CONFIG.password = password
