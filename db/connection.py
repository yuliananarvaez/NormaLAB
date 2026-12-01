"""
Capa de Persistencia - gestión de conexión a PostgreSQL.
Usa un pool de conexiones simple ya que NormaLAB es monousuario
(una terminal, ver Sección 5.2), pero el pool evita reabrir la
conexión en cada operación y facilita pruebas con mocks.
"""
import logging
from contextlib import contextmanager

import psycopg2
import psycopg2.extras
from psycopg2 import pool

from config import settings

logger = logging.getLogger("normalab.db")

_connection_pool: pool.SimpleConnectionPool | None = None


def init_pool(minconn: int = 1, maxconn: int = 5) -> None:
    """Inicializa el pool de conexiones. Debe llamarse una sola vez al arrancar la app."""
    global _connection_pool
    if _connection_pool is not None:
        return
    try:
        _connection_pool = psycopg2.pool.SimpleConnectionPool(
            minconn,
            maxconn,
            host=settings.DB_CONFIG.host,
            port=settings.DB_CONFIG.port,
            dbname=settings.DB_CONFIG.database,
            user=settings.DB_CONFIG.user,
            password=settings.DB_CONFIG.password,
        )
        logger.info("Pool de conexiones a PostgreSQL inicializado.")
    except (psycopg2.OperationalError, UnicodeDecodeError) as exc:
        # UnicodeDecodeError: el servidor respondió con un mensaje de error en
        # español (con tildes, codificación de Windows) y psycopg2 no pudo
        # leerlo. Sigue siendo un fallo de conexión.
        logger.error("No se pudo conectar a la base de datos en %s:%s — %r",
                     settings.DB_CONFIG.host, settings.DB_CONFIG.port, exc)
        raise ConnectionError(
            "No fue posible establecer conexión con la base de datos. "
            "Verifique que PostgreSQL esté disponible y revise la configuración."
        ) from exc


@contextmanager
def get_connection():
    """Obtiene una conexión del pool y la devuelve automáticamente al finalizar."""
    if _connection_pool is None:
        init_pool()
    conn = _connection_pool.getconn()
    try:
        yield conn
    finally:
        _connection_pool.putconn(conn)


@contextmanager
def get_cursor(commit: bool = False):
    """
    Contexto que entrega un cursor tipo diccionario (RealDictCursor) y
    maneja commit/rollback automáticamente. Cumple RNF-004 (integridad):
    cualquier fallo descarta la transacción y preserva el estado anterior.
    """
    with get_connection() as conn:
        cursor = conn.cursor(cursor_factory=psycopg2.extras.RealDictCursor)
        try:
            yield cursor
            if commit:
                conn.commit()
        except Exception:
            conn.rollback()
            logger.exception("Transacción revertida por error en operación de base de datos.")
            raise
        finally:
            cursor.close()


def close_pool() -> None:
    global _connection_pool
    if _connection_pool is not None:
        _connection_pool.closeall()
        _connection_pool = None
        logger.info("Pool de conexiones cerrado.")
