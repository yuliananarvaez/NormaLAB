"""
validators.py — Validación completa de campos para NormaLAB.

Niveles:
  1. Al escribir (KeyPress en inputs.py): bloqueo de teclas inválidas.
  2. Al guardar (validar_guardar): valida todos los campos y retorna errores.
  3. Backend (services): re-valida antes de insertar/actualizar en la BD.

Función principal: validar_guardar(campos, accion) → list[str]
  campos: lista de (valor, tipo, nombre, obligatorio)
  tipos:  "numero" | "anio" | "alfanum" | "texto" | "desc" | "libre" | "email"
"""
import re
from datetime import date as _date

COLOR_ERR = "#E53935"
COLOR_OK  = "#CDD5E0"

_LETRAS   = set("ABCDEFGHIJKLMNOPQRSTUVWXYZabcdefghijklmnopqrstuvwxyz"
                "ÁÉÍÓÚáéíóúÜüÑñ")
_PROHIBIDOS = set('<>"{|}')


# ── Validadores internos ──────────────────────────────────────────────────────
def _val_numero(v, nombre, accion):
    pre = f"No es posible {accion}."
    if not v:
        return f"{pre} El campo '{nombre}' es obligatorio y solo permite números."
    if not v.isdigit():
        return (f"{pre} El campo '{nombre}' solo permite números.\n"
                f"El valor '{v[:20]}' contiene caracteres no permitidos.")
    return None


def _val_anio(v, nombre, accion):
    pre = f"No es posible {accion}."
    if not v:
        return f"{pre} El campo '{nombre}' es obligatorio."
    if not v.isdigit():
        return (f"{pre} El campo '{nombre}' solo permite números.\n"
                f"Ingrese el año en formato numérico (p. ej. 2025).")
    anio = int(v)
    hoy = _date.today().year
    if anio < 1900:
        return f"{pre} El campo '{nombre}' no puede ser menor a 1900."
    if anio > hoy:
        return f"{pre} El campo '{nombre}' no puede ser mayor a {hoy}."
    return None


def _val_alfanum(v, nombre, accion, obligatorio):
    pre = f"No es posible {accion}."
    if not v:
        if obligatorio:
            return f"{pre} El campo '{nombre}' es obligatorio."
        return None
    if re.search(r'[<>"\'{|}]', v):
        return f"{pre} El campo '{nombre}' contiene caracteres no permitidos."
    return None


def _val_texto(v, nombre, accion, obligatorio):
    pre = f"No es posible {accion}."
    if not v:
        if obligatorio:
            return f"{pre} El campo '{nombre}' es obligatorio."
        return None
    if any(c.isdigit() for c in v):
        return (f"{pre} El campo '{nombre}' solo permite letras y espacios.\n"
                f"Retire los números ingresados.")
    if not re.match(r'^[A-Za-záéíóúüÁÉÍÓÚÜñÑ\s\.\,\-\'\(\)]+$', v):
        chars_inv = set(c for c in v if not (c in _LETRAS or c in " .,-()'"))
        return (f"{pre} El campo '{nombre}' solo permite letras y espacios.\n"
                f"Caracteres no permitidos: {', '.join(repr(c) for c in list(chars_inv)[:5])}")
    return None


def _val_desc(v, nombre, accion, obligatorio):
    pre = f"No es posible {accion}."
    if not v:
        if obligatorio:
            return f"{pre} El campo '{nombre}' es obligatorio."
        return None
    inv = [c for c in v if c in _PROHIBIDOS]
    if inv:
        return (f"{pre} El campo '{nombre}' contiene caracteres no permitidos: "
                f"{', '.join(repr(c) for c in set(inv))}.")
    return None


def _val_libre(v, nombre, accion, obligatorio):
    pre = f"No es posible {accion}."
    if not v:
        if obligatorio:
            return f"{pre} El campo '{nombre}' es obligatorio."
        return None
    inv = [c for c in v if c in _PROHIBIDOS]
    if inv:
        return f"{pre} El campo '{nombre}' contiene caracteres no permitidos."
    return None


def _val_email(v, nombre, accion, obligatorio):
    pre = f"No es posible {accion}."
    if not v:
        if obligatorio:
            return f"{pre} El campo '{nombre}' es obligatorio."
        return None
    if not re.match(r'^[^@\s]+@[^@\s]+\.[^@\s]+$', v):
        return (f"{pre} El campo '{nombre}' no tiene formato de correo válido.\n"
                f"Ejemplo: nombre@dominio.com")
    return None


# ── API principal ─────────────────────────────────────────────────────────────
def validar_guardar(campos: list[tuple], accion: str = "guardar") -> list[str]:
    """
    Valida una lista de campos y retorna los errores encontrados.
    campos: [(valor, tipo, nombre, obligatorio), ...]
    """
    errores = []
    dispatch = {
        "numero":  _val_numero,
        "anio":    _val_anio,
        "alfanum": _val_alfanum,
        "texto":   _val_texto,
        "desc":    _val_desc,
        "libre":   _val_libre,
        "email":   _val_email,
    }
    for tupla in campos:
        valor, tipo, nombre, obligatorio = tupla
        v = valor.strip() if isinstance(valor, str) else ""
        fn = dispatch.get(tipo)
        if fn is None:
            continue
        if tipo in ("numero", "anio"):
            err = fn(v, nombre, accion)
        else:
            err = fn(v, nombre, accion, obligatorio)
        if err:
            errores.append(err)
    return errores


# ── Funciones de compatibilidad ───────────────────────────────────────────────
def validar_campo_al_guardar(valor: str, tipo: str,
                              nombre: str) -> tuple[bool, str]:
    """Compatibilidad: retorna (ok, mensaje)."""
    errs = validar_guardar([(valor, tipo, nombre, False)])
    return (False, errs[0]) if errs else (True, "")


def validar_todos(campos: list[tuple], accion: str = "guardar") -> list[str]:
    """Alias de validar_guardar."""
    return validar_guardar(campos, accion)


def validar_descripcion(v: str, nombre: str = "Descripción") -> tuple[bool, str]:
    """Compatibilidad: valida campos de descripción."""
    errs = validar_guardar([(v, "desc", nombre, True)])
    return (False, errs[0]) if errs else (True, "")


def validar_numero_norma(v: str) -> tuple[bool, str]:
    """Compatibilidad: valida el número de norma (para CampoValidado)."""
    v = v.strip()
    if not v:
        return False, "El número de la norma es obligatorio."
    if re.search(r'[<>"\'{|}]', v):
        return False, "El número contiene caracteres no permitidos."
    return True, ""


def validar_anio(v: str) -> tuple[bool, str]:
    """Compatibilidad: valida el año (para CampoValidado)."""
    v = v.strip()
    if not v:
        return False, "El año es obligatorio."
    if not v.isdigit():
        return False, "El año solo permite números enteros (p. ej. 2025)."
    anio = int(v)
    hoy = _date.today().year
    if anio < 1900:
        return False, "El año no puede ser menor a 1900."
    if anio > hoy:
        return False, f"El año no puede ser mayor a {hoy}."
    return True, ""


# ── CampoValidado (borde rojo en tiempo real) ─────────────────────────────────
class CampoValidado:
    """Envuelve Entry/Text con borde rojo al perder foco; se quita al corregir."""

    def __init__(self, parent, widget, fn_val, *args, bg="#FFFFFF"):
        import tkinter as tk
        self._w    = widget
        self._fn   = fn_val
        self._args = args
        self._ok   = True
        self._lbl  = tk.Label(parent, text="", fg=COLOR_ERR,
                               bg=bg, font=("Georgia", 8))
        self._lbl.pack(anchor="w")
        widget.bind("<FocusOut>",   self._blur, add="+")
        widget.bind("<KeyRelease>", self._key,  add="+")

    def _val(self):
        try:
            v = self._w.get("1.0", "end").strip()
        except Exception:
            v = self._w.get().strip()
        return "" if getattr(self._w, "_ph_activo", False) else v

    def _apply(self, ok, msg):
        self._ok = ok
        try:
            self._w.configure(
                highlightbackground=COLOR_OK if ok else COLOR_ERR,
                highlightthickness=1 if ok else 2)
        except Exception:
            pass
        self._lbl.config(text="" if ok else msg)

    def _blur(self, _e=None):
        ok, msg = self._fn(self._val(), *self._args)
        self._apply(ok, msg)

    def _key(self, _e=None):
        ok, msg = self._fn(self._val(), *self._args)
        if ok != self._ok:
            self._apply(ok, "" if ok else msg)

    def es_valido(self) -> bool:
        ok, msg = self._fn(self._val(), *self._args)
        self._apply(ok, msg)
        return ok

    def reset(self):
        self._ok = True
        try:
            self._w.configure(highlightbackground=COLOR_OK, highlightthickness=1)
        except Exception:
            pass
        self._lbl.config(text="")
