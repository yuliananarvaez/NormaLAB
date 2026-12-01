"""
Rutas de NormaLAB.

Distingue dos tipos de carpetas, porque dentro de un .exe de PyInstaller se
comportan distinto:

* Carpeta de la aplicación (escribible): junto al .exe. Aquí viven los datos
  del usuario (base de datos, evidencias, reportes, logs, config.ini). Es la
  carpeta que la clienta copia para llevarse toda su información.
* Carpeta de recursos (solo lectura): assets y schema.sql, empaquetados dentro
  del .exe (sys._MEIPASS en PyInstaller).

En desarrollo ambas coinciden con la raíz del proyecto. La variable de entorno
NORMALAB_HOME permite forzar otra carpeta (útil para pruebas).
"""
import os
import sys


def esta_empaquetado() -> bool:
    return bool(getattr(sys, "frozen", False))


def carpeta_app() -> str:
    """Carpeta escribible que contiene los datos del usuario."""
    forzada = os.getenv("NORMALAB_HOME")
    if forzada:
        return os.path.abspath(forzada)
    if esta_empaquetado():
        return os.path.dirname(sys.executable)
    return os.path.dirname(os.path.dirname(os.path.abspath(__file__)))


def carpeta_recursos() -> str:
    """Carpeta de solo lectura con assets y schema.sql."""
    if esta_empaquetado():
        return getattr(sys, "_MEIPASS", os.path.dirname(sys.executable))
    return os.path.dirname(os.path.dirname(os.path.abspath(__file__)))


def _asegurar(ruta: str) -> str:
    os.makedirs(ruta, exist_ok=True)
    return ruta


# ── Datos del usuario (junto al .exe) ────────────────────────────────────────
def carpeta_datos() -> str:
    return _asegurar(os.path.join(carpeta_app(), "datos"))


def carpeta_pgdata() -> str:
    """Directorio de datos del PostgreSQL embebido."""
    return os.path.join(carpeta_datos(), "pgdata")


def carpeta_logs() -> str:
    return _asegurar(os.path.join(carpeta_app(), "logs"))


def carpeta_reportes() -> str:
    return _asegurar(os.path.join(carpeta_app(), "reportes"))


def carpeta_evidencias() -> str:
    return _asegurar(os.path.join(carpeta_app(), "evidencias"))


def ruta_config_ini() -> str:
    return os.path.join(carpeta_app(), "config.ini")


# ── Recursos empaquetados (solo lectura) ─────────────────────────────────────
def carpeta_assets() -> str:
    return os.path.join(carpeta_recursos(), "assets")


def ruta_asset(nombre: str) -> str:
    return os.path.join(carpeta_assets(), nombre)


def ruta_schema_sql() -> str:
    return os.path.join(carpeta_recursos(), "db", "schema.sql")


# ── PostgreSQL portable ──────────────────────────────────────────────────────
def carpeta_pg_bin() -> str:
    """Carpeta bin del PostgreSQL portable (pgsql/bin junto al .exe).

    NORMALAB_PG_BIN permite apuntar a otra instalación (pruebas en Linux).
    """
    forzada = os.getenv("NORMALAB_PG_BIN")
    if forzada:
        return forzada
    return os.path.join(carpeta_app(), "pgsql", "bin")
