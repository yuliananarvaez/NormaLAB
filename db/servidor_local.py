"""
Servidor PostgreSQL embebido (portable) de NormaLAB.

La aplicación trae los binarios de PostgreSQL en la carpeta `pgsql/` y este
módulo se encarga, sin intervención de la usuaria, de:

  1. Inicializar el clúster en `datos/pgdata` la primera vez (initdb).
  2. Encender el servidor al abrir la aplicación (pg_ctl start), solo en
     127.0.0.1 y en un puerto propio para no chocar con otro PostgreSQL.
  3. Crear la base `normalab` y cargar `schema.sql` si todavía no existe.
  4. Apagarlo limpiamente al cerrar la aplicación (pg_ctl stop).

Las credenciales se generan al azar y quedan en `config.ini` junto a la app.
Toda la información queda dentro de la carpeta de la aplicación, de modo que
copiarla (con la aplicación cerrada) a otro equipo Windows x64 basta para
llevarse todo.

CORRECCIONES (v5.1):
  - `pg_ctl start` ya NO captura la salida con PIPE. En Windows, postgres.exe
    heredaba la tubería y subprocess.run() esperaba para siempre ("Preparando
    NormaLAB..." colgado). Ahora usa DEVNULL; los mensajes van a postgres.log.
  - Todos los comandos tienen límite de tiempo: si algo se traba, se muestra
    un error en vez de congelar la aplicación.
  - La salida de initdb/pg_ctl se decodifica con la codificación de Windows
    (los mensajes con tildes ya no salen como "ser�n").
"""
import configparser
import locale
import logging
import os
import secrets
import shutil
import socket
import subprocess
import sys
import tempfile
import time

import psycopg2

from config import settings
from utils import paths

logger = logging.getLogger("normalab.servidor")

PUERTO_POR_DEFECTO = 54329
BASE_DATOS = "normalab"
USUARIO_PG = "postgres"
HOST = "127.0.0.1"
_SECCION = "servidor_local"

_ES_WINDOWS = sys.platform.startswith("win")
_EXT = ".exe" if _ES_WINDOWS else ""

# Límites de tiempo (segundos)
_TIMEOUT_COMANDO = 300      # initdb, status, stop...
_TIMEOUT_ARRANQUE = 90      # pg_ctl start (internamente espera hasta 60 s con -t 60)


# ── Migraciones ─────────────────────────────────────────────────────────────
# Se ejecutan en CADA arranque y son idempotentes (se pueden repetir sin
# problema). Así una base creada con una versión anterior de NormaLAB se
# actualiza sola, sin perder datos y sin que la usuaria haga nada.
_MIGRACIONES = """
-- v5.2: 'Semestral' como frecuencia de seguimiento
INSERT INTO frecuencia_seguimiento (nombre_frecuencia) VALUES ('Semestral')
ON CONFLICT DO NOTHING;

-- v5.2: campo 'Acciones de mejora' en el seguimiento (estado No Cumple)
ALTER TABLE seguimiento_cumplimiento ADD COLUMN IF NOT EXISTS acciones_mejora TEXT;

-- v5.2: la acción correctiva se registra sobre un seguimiento 'No Cumple'
ALTER TABLE accion_correctiva ADD COLUMN IF NOT EXISTS id_seguimiento INTEGER
    REFERENCES seguimiento_cumplimiento(id_seguimiento);
CREATE INDEX IF NOT EXISTS idx_accion_seguimiento ON accion_correctiva (id_seguimiento);

-- Acciones creadas antes de v5.2 (sin seguimiento): se asocian al último
-- seguimiento 'No Cumple' de su norma registrado hasta la fecha de apertura
-- (o, si no hay, al último 'No Cumple' de esa norma).
UPDATE accion_correctiva ac
SET id_seguimiento = (
    SELECT sc.id_seguimiento
    FROM seguimiento_cumplimiento sc
    JOIN estado_cumplimiento ec ON ec.id_estado_cumplimiento = sc.id_estado_cumplimiento
    WHERE sc.id_norma = ac.id_norma AND ec.nombre_estado = 'No Cumple'
    ORDER BY (sc.fecha_evaluacion <= ac.fecha_apertura) DESC,
             sc.fecha_evaluacion DESC, sc.id_seguimiento DESC
    LIMIT 1)
WHERE ac.id_seguimiento IS NULL;
"""


class ServidorLocalError(Exception):
    """Error al preparar o arrancar el PostgreSQL embebido."""


class ServidorLocal:

    def __init__(self):
        self._bin = paths.carpeta_pg_bin()
        self._pgdata = paths.carpeta_pgdata()
        self._config_path = paths.ruta_config_ini()
        self._puerto = PUERTO_POR_DEFECTO
        self._password = ""
        self._arrancado_por_nosotros = False

    # ── disponibilidad ───────────────────────────────────────────────────────
    @staticmethod
    def disponible() -> bool:
        """True si hay un PostgreSQL portable junto a la aplicación.

        En DESARROLLO (python main.py) la variable NORMALAB_DB_HOST permite
        usar un PostgreSQL externo (pgAdmin). En el .EXE esa variable se
        IGNORA: el ejecutable siempre usa su PostgreSQL portable, aunque el
        equipo tenga la variable definida o otro PostgreSQL instalado."""
        if os.getenv("NORMALAB_DB_HOST") and not paths.esta_empaquetado():
            return False
        return os.path.exists(os.path.join(paths.carpeta_pg_bin(), "pg_ctl" + _EXT))

    # ── API pública ──────────────────────────────────────────────────────────
    def iniciar(self) -> None:
        self._cargar_o_crear_config()
        if not self._cluster_inicializado():
            self._initdb()
        self._arrancar()
        self._asegurar_base_y_esquema()
        settings.configurar_db(HOST, self._puerto, BASE_DATOS, USUARIO_PG, self._password)
        logger.info("PostgreSQL embebido listo en %s:%s", HOST, self._puerto)

    def detener(self) -> None:
        """Apaga el servidor si esta copia de NormaLAB es su responsable.
        main.py garantiza (InstanciaUnica) que no hay otra copia abierta, así
        que también se apaga un servidor que quedó huérfano de un cierre brusco."""
        if not self._arrancado_por_nosotros:
            return
        try:
            self._pg_ctl(["stop", "-D", self._pgdata, "-m", "fast", "-w", "-t", "60"])
            logger.info("PostgreSQL embebido detenido.")
        except ServidorLocalError as exc:
            logger.error("No se pudo detener PostgreSQL limpiamente: %s", exc)
        self._arrancado_por_nosotros = False

    # ── configuración (config.ini) ───────────────────────────────────────────
    def _cargar_o_crear_config(self) -> None:
        cfg = configparser.ConfigParser()
        cfg.read(self._config_path, encoding="utf-8")
        if not cfg.has_section(_SECCION):
            cfg.add_section(_SECCION)
        cambiado = False
        if not cfg.get(_SECCION, "password", fallback=""):
            if self._cluster_inicializado():
                raise ServidorLocalError(
                    "Falta la clave de la base de datos en config.ini. "
                    "Restaure el archivo config.ini que venía con la carpeta de datos.")
            cfg.set(_SECCION, "password", secrets.token_urlsafe(24))
            cambiado = True
        if not cfg.has_option(_SECCION, "puerto"):
            cfg.set(_SECCION, "puerto", str(PUERTO_POR_DEFECTO))
            cambiado = True
        if cambiado:
            with open(self._config_path, "w", encoding="utf-8") as f:
                cfg.write(f)
        self._password = cfg.get(_SECCION, "password")
        self._puerto = cfg.getint(_SECCION, "puerto")

    def _guardar_puerto(self, puerto: int) -> None:
        cfg = configparser.ConfigParser()
        cfg.read(self._config_path, encoding="utf-8")
        if not cfg.has_section(_SECCION):
            cfg.add_section(_SECCION)
        cfg.set(_SECCION, "puerto", str(puerto))
        with open(self._config_path, "w", encoding="utf-8") as f:
            cfg.write(f)
        self._puerto = puerto

    # ── ejecución de binarios ────────────────────────────────────────────────
    def _exe(self, nombre: str) -> str:
        return os.path.join(self._bin, nombre + _EXT)

    @staticmethod
    def _creationflags() -> dict:
        if _ES_WINDOWS:
            return {"creationflags": subprocess.CREATE_NO_WINDOW}  # sin ventana negra
        return {}

    @classmethod
    def _kwargs_subprocess(cls) -> dict:
        """Para comandos que TERMINAN (initdb, status, stop): se captura su salida."""
        kw = {"stdout": subprocess.PIPE, "stderr": subprocess.STDOUT,
              "stdin": subprocess.DEVNULL, "text": True,
              # Los binarios de PostgreSQL escriben en la codificación de Windows
              # (cp1252), no en UTF-8.
              "encoding": locale.getpreferredencoding(False) if _ES_WINDOWS else "utf-8",
              "errors": "replace"}
        kw.update(cls._creationflags())
        return kw

    def _correr(self, args: list, permitir_error: bool = False):
        nombre = os.path.basename(args[0])
        try:
            res = subprocess.run(args, timeout=_TIMEOUT_COMANDO, **self._kwargs_subprocess())
        except subprocess.TimeoutExpired as exc:
            raise ServidorLocalError(f"{nombre} no respondió a tiempo.") from exc
        except OSError as exc:
            raise ServidorLocalError(f"No se pudo ejecutar {args[0]}: {exc}") from exc
        if res.returncode != 0 and not permitir_error:
            raise ServidorLocalError(
                f"{nombre} terminó con error ({res.returncode}):\n{res.stdout}")
        return res

    def _pg_ctl(self, args: list, permitir_error: bool = False):
        return self._correr([self._exe("pg_ctl")] + args, permitir_error)

    # ── inicialización del clúster ───────────────────────────────────────────
    def _cluster_inicializado(self) -> bool:
        return os.path.exists(os.path.join(self._pgdata, "PG_VERSION"))

    def _initdb(self) -> None:
        logger.info("Primer arranque: inicializando base de datos en %s", self._pgdata)
        os.makedirs(os.path.dirname(self._pgdata), exist_ok=True)
        if os.path.isdir(self._pgdata):
            # Quedó a medias de un intento anterior fallido (no tiene PG_VERSION): se limpia.
            shutil.rmtree(self._pgdata, ignore_errors=True)
        # La clave se pasa por archivo temporal para que no aparezca en la línea de comandos.
        fd, pwfile = tempfile.mkstemp(prefix="nl_pw_")
        try:
            with os.fdopen(fd, "w", encoding="utf-8") as f:
                f.write(self._password)
            self._correr([
                self._exe("initdb"), "-D", self._pgdata,
                "-U", USUARIO_PG, f"--pwfile={pwfile}",
                "-A", "scram-sha-256", "-E", "UTF8", "--locale=C",
            ])
        finally:
            try:
                os.remove(pwfile)
            except OSError:
                pass
        self._ajustar_postgresql_conf()
        logger.info("Base de datos inicializada.")

    def _ajustar_postgresql_conf(self) -> None:
        extra = [
            "",
            "# --- Ajustes de NormaLAB (servidor embebido) ---",
            f"listen_addresses = '{HOST}'",
            "max_connections = 20",
            "log_timezone = 'America/Bogota'",
            "timezone = 'America/Bogota'",
        ]
        with open(os.path.join(self._pgdata, "postgresql.conf"), "a", encoding="utf-8") as f:
            f.write("\n".join(extra) + "\n")

    # ── arranque ─────────────────────────────────────────────────────────────
    def _ya_corriendo(self) -> bool:
        res = self._pg_ctl(["status", "-D", self._pgdata], permitir_error=True)
        return res.returncode == 0

    @staticmethod
    def _puerto_libre(puerto: int) -> bool:
        with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as s:
            s.settimeout(0.5)
            return s.connect_ex((HOST, puerto)) != 0

    def _arrancar(self) -> None:
        if self._ya_corriendo():
            logger.info("PostgreSQL embebido ya estaba en marcha (cierre anterior "
                        "incompleto); se reutiliza y esta copia se encargará de apagarlo.")
            self._arrancado_por_nosotros = True
            return
        if not self._puerto_libre(self._puerto):
            nuevo = self._buscar_puerto_libre()
            logger.warning("Puerto %s ocupado; se usará %s.", self._puerto, nuevo)
            self._guardar_puerto(nuevo)
        log_pg = os.path.join(paths.carpeta_logs(), "postgres.log")
        opciones = f"-p {self._puerto}"
        if not _ES_WINDOWS:
            # En Linux/Mac el socket Unix va dentro de la carpeta de datos
            # (se pasa al arrancar, no en el .conf, para que la carpeta sea movible).
            opciones += f" -c unix_socket_directories='{self._pgdata}'"

        logger.info("Encendiendo PostgreSQL en el puerto %s...", self._puerto)
        # IMPORTANTE: sin PIPE. postgres.exe sigue vivo después de que pg_ctl
        # termina y heredaría la tubería, dejando subprocess.run() esperando para
        # siempre. Los mensajes del servidor quedan en logs\postgres.log (-l).
        kw = {"stdin": subprocess.DEVNULL, "stdout": subprocess.DEVNULL,
              "stderr": subprocess.DEVNULL}
        kw.update(self._creationflags())
        try:
            res = subprocess.run(
                [self._exe("pg_ctl"), "start", "-D", self._pgdata, "-w", "-t", "60",
                 "-l", log_pg, "-o", opciones],
                timeout=_TIMEOUT_ARRANQUE, **kw)
        except subprocess.TimeoutExpired as exc:
            raise ServidorLocalError(
                "PostgreSQL no terminó de arrancar a tiempo. Revise logs\\postgres.log") from exc
        except OSError as exc:
            raise ServidorLocalError(f"No se pudo ejecutar pg_ctl: {exc}") from exc
        if res.returncode != 0:
            raise ServidorLocalError(
                f"pg_ctl start terminó con error ({res.returncode}). Revise logs\\postgres.log")
        self._arrancado_por_nosotros = True
        logger.info("PostgreSQL encendido.")

    def _buscar_puerto_libre(self) -> int:
        with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as s:
            s.bind((HOST, 0))
            return s.getsockname()[1]

    # ── base de datos y esquema ──────────────────────────────────────────────
    def _conectar(self, dbname: str):
        ultimo = None
        for _ in range(20):          # el servidor puede tardar un instante en aceptar
            try:
                return psycopg2.connect(host=HOST, port=self._puerto, dbname=dbname,
                                        user=USUARIO_PG, password=self._password,
                                        connect_timeout=5)
            except psycopg2.OperationalError as exc:
                ultimo = exc
                time.sleep(0.5)
        raise ServidorLocalError(f"No se pudo conectar al servidor local: {ultimo}")

    def _asegurar_base_y_esquema(self) -> None:
        conn = self._conectar("postgres")
        try:
            conn.autocommit = True
            with conn.cursor() as cur:
                cur.execute("SELECT 1 FROM pg_database WHERE datname = %s", (BASE_DATOS,))
                if cur.fetchone() is None:
                    logger.info("Creando base de datos '%s'.", BASE_DATOS)
                    cur.execute(f'CREATE DATABASE "{BASE_DATOS}" ENCODING \'UTF8\' TEMPLATE template0')
        finally:
            conn.close()

        conn = self._conectar(BASE_DATOS)
        try:
            with conn.cursor() as cur:
                cur.execute("SELECT to_regclass('public.usuario')")
                existe = cur.fetchone()[0] is not None
            if not existe:
                ruta_schema = paths.ruta_schema_sql()
                if not os.path.exists(ruta_schema):
                    raise ServidorLocalError(f"No se encontró schema.sql en {ruta_schema}")
                logger.info("Cargando esquema inicial (schema.sql).")
                with open(ruta_schema, "r", encoding="utf-8") as f:
                    script = f.read()
                with conn.cursor() as cur:
                    cur.execute(script)
                conn.commit()
            # Actualizaciones de estructura para bases creadas con versiones anteriores
            with conn.cursor() as cur:
                cur.execute(_MIGRACIONES)
            conn.commit()
        except Exception:
            conn.rollback()
            raise
        finally:
            conn.close()
