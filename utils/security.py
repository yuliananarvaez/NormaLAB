"""
Utilidades de seguridad. RNF-006: las contraseñas se almacenan con bcrypt,
nunca en texto plano.
"""
import bcrypt


def hash_contrasena(contrasena_plana: str) -> str:
    return bcrypt.hashpw(contrasena_plana.encode("utf-8"), bcrypt.gensalt()).decode("utf-8")


def verificar_contrasena(contrasena_plana: str, contrasena_hash: str) -> bool:
    try:
        return bcrypt.checkpw(contrasena_plana.encode("utf-8"), contrasena_hash.encode("utf-8"))
    except (ValueError, TypeError):
        return False
