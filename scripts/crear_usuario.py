"""
Crea el usuario inicial de NormaLAB.

Uso:
    python scripts/crear_usuario.py --usuario sfigueroa --nombre "Stefany Figueroa Ortiz" \
        --rol "Profesional SST" --contrasena 123456
"""
import argparse
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.dirname(__file__)))

from db.connection import get_cursor, init_pool  # noqa: E402
from utils.security import hash_contrasena  # noqa: E402


def main():
    parser = argparse.ArgumentParser(description="Crear usuario inicial de NormaLAB.")
    parser.add_argument("--usuario", required=True)
    parser.add_argument("--nombre", required=True)
    parser.add_argument("--rol", required=True,
                          choices=["Responsable", "Auditoría"])
    parser.add_argument("--contrasena", required=True)
    args = parser.parse_args()

    init_pool()
    with get_cursor(commit=True) as cur:
        cur.execute("SELECT id_rol FROM rol WHERE nombre_rol = %s", (args.rol,))
        id_rol = cur.fetchone()["id_rol"]
        cur.execute(
            """
            INSERT INTO usuario (nombre_usuario, nombre_completo, contrasena_hash, id_rol)
            VALUES (%s, %s, %s, %s)
            ON CONFLICT (nombre_usuario) DO NOTHING
            """,
            (args.usuario, args.nombre, hash_contrasena(args.contrasena), id_rol),
        )
    print(f"Usuario '{args.usuario}' creado con rol '{args.rol}'.")


if __name__ == "__main__":
    main()
