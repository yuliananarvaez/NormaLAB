"""
inputs.py — Componentes de entrada con validación de caracteres en tiempo real.

Tipos de validación (parámetro tipo_val):
  "numero"  → solo dígitos 0-9. Bloquea letras, símbolos, espacios.
  "texto"   → solo letras (incluye tildes y ñ) y espacios. Bloquea números y símbolos.
  "alfanum" → letras, números, espacio, guión, punto, /. Bloquea < > " ' ; { }
  "libre"   → todo excepto < > " ' ; { }
  None      → sin restricción de caracteres

Implementación con <KeyPress>:
  Más confiable que validate="key" de tkinter porque funciona aunque
  el placeholder esté activo y no se desactiva con insert() programático.
"""
import re
import tkinter as tk
from tkinter import ttk

from ui.theme import BLANCO, FUENTE, GRIS_BORDE, GRIS_TEXTO, NEGRO_TEXTO, PRIMARIO

# ── Conjuntos de caracteres permitidos ───────────────────────────────────────
_LETRAS = set(
    "ABCDEFGHIJKLMNOPQRSTUVWXYZabcdefghijklmnopqrstuvwxyz"
    "ÁÉÍÓÚáéíóúÜüÑñ"
)
_DIGITOS = set("0123456789")
_ESPECIALES_PROHIBIDOS = set('<>"\';{}')


def _es_tecla_control(event) -> bool:
    """
    Retorna True si la tecla presionada es una tecla de control que
    siempre debe permitirse: Backspace, Delete, flechas, Home, End,
    Tab, Enter, Escape, Ctrl+A/C/V/X/Z.
    """
    keysym = event.keysym
    # Teclas de navegación y edición
    if keysym in ("BackSpace", "Delete", "Left", "Right", "Up", "Down",
                  "Home", "End", "Tab", "Return", "Escape",
                  "KP_Delete", "KP_Enter"):
        return True
    # Combinaciones con Ctrl (copiar, pegar, cortar, seleccionar todo, deshacer)
    if event.state & 0x4:   # bit Ctrl activo
        return True
    # Combinaciones con Command en Mac
    if event.state & 0x8:
        return True
    return False


def _filtro(tipo_val: str):
    """Devuelve una función (event) -> 'break'|None que bloquea teclas inválidas."""
    if tipo_val == "numero":
        def _fn(event):
            if _es_tecla_control(event):
                return None          # siempre permitir Backspace, Delete, etc.
            ch = event.char
            if not ch or len(ch) != 1:
                return None
            if ch in _DIGITOS:
                return None
            return "break"           # bloquear letras y símbolos
        return _fn

    elif tipo_val == "texto":
        def _fn(event):
            if _es_tecla_control(event):
                return None
            ch = event.char
            if not ch or len(ch) != 1:
                return None
            if ch in _LETRAS or ch == " ":
                return None
            return "break"           # bloquear números y símbolos
        return _fn

    elif tipo_val == "alfanum":
        permitidos = _LETRAS | _DIGITOS | {" ", "-", ".", "/", "_"}
        def _fn(event):
            if _es_tecla_control(event):
                return None
            ch = event.char
            if not ch or len(ch) != 1:
                return None
            if ch in permitidos:
                return None
            return "break"
        return _fn

    elif tipo_val == "libre":
        def _fn(event):
            if _es_tecla_control(event):
                return None
            ch = event.char
            if not ch or len(ch) != 1:
                return None
            if ch in _ESPECIALES_PROHIBIDOS:
                return "break"
            return None
        return _fn

    return None   # sin filtro


# ── CampoTexto ────────────────────────────────────────────────────────────────
class CampoTexto(tk.Entry):
    """
    Entry con placeholder y validación de caracteres en tiempo real.
    El bloqueo de teclas opera con <KeyPress>, no con validate="key",
    por lo que funciona siempre: con placeholder, en edición y en creación.
    """

    def __init__(self, master, placeholder: str = "", ancho: int = 30,
                 tipo_val: str | None = None, **kwargs):
        super().__init__(
            master, width=ancho, bg=BLANCO, fg=NEGRO_TEXTO,
            relief="flat", highlightthickness=1,
            highlightbackground=GRIS_BORDE, highlightcolor=PRIMARIO,
            insertbackground=NEGRO_TEXTO, font=(FUENTE, 10), **kwargs)

        self._ph = placeholder
        self._ph_activo = False
        self._tipo_val = tipo_val

        if placeholder:
            self._mostrar_ph()

        self.bind("<FocusIn>",  self._al_entrar)
        self.bind("<FocusOut>", self._al_salir)

        # Filtro de teclas
        fn = _filtro(tipo_val)
        if fn:
            self.bind("<KeyPress>", fn)

    # ── placeholder ───────────────────────────────────────────────────────────
    def _mostrar_ph(self):
        self.configure(validate="none")     # evitar que el validate bloquee insert
        self.delete(0, "end")
        self.insert(0, self._ph)
        self.configure(fg=GRIS_TEXTO)
        self._ph_activo = True

    def _al_entrar(self, _e=None):
        if self._ph_activo:
            self.configure(validate="none")
            self.delete(0, "end")
            self.configure(fg=NEGRO_TEXTO)
            self._ph_activo = False

    def _al_salir(self, _e=None):
        if not super().get().strip() and self._ph:
            self._mostrar_ph()

    def get(self):
        return "" if self._ph_activo else super().get()

    def insert(self, index, string):
        """Inserción programática (precargar datos al editar) — sin restricción."""
        self.configure(validate="none")
        super().insert(index, string)


# ── AreaTexto ─────────────────────────────────────────────────────────────────
class AreaTexto(tk.Text):
    """
    Text con placeholder y filtro de caracteres (solo "libre" aplica aquí:
    bloquea < > " ' ; { }).
    """

    def __init__(self, master, placeholder: str = "",
                 ancho: int = 40, alto_lineas: int = 4,
                 tipo_val: str | None = None, **kwargs):
        super().__init__(
            master, width=ancho, height=alto_lineas,
            bg=BLANCO, fg=NEGRO_TEXTO,
            relief="flat", highlightthickness=1,
            highlightbackground=GRIS_BORDE, highlightcolor=PRIMARIO,
            insertbackground=NEGRO_TEXTO, font=(FUENTE, 10),
            padx=8, pady=6, wrap="word", **kwargs)

        self._ph = placeholder
        self._ph_activo = False

        if placeholder:
            self._mostrar_ph()

        self.bind("<FocusIn>",  self._al_entrar)
        self.bind("<FocusOut>", self._al_salir)

        # Para AreaTexto aplica el filtro de "libre" (bloquear chars peligrosos)
        fn = _filtro(tipo_val)
        if fn:
            self.bind("<KeyPress>", fn)

    def _mostrar_ph(self):
        self.delete("1.0", "end")
        self.insert("1.0", self._ph)
        self.configure(fg=GRIS_TEXTO)
        self._ph_activo = True

    def _al_entrar(self, _e=None):
        if self._ph_activo:
            self.delete("1.0", "end")
            self.configure(fg=NEGRO_TEXTO)
            self._ph_activo = False

    def _al_salir(self, _e=None):
        contenido = super().get("1.0", "end").strip()
        if not contenido and self._ph:
            self._mostrar_ph()

    def get(self, index1="1.0", index2="end"):
        if self._ph_activo:
            return ""
        raw = super().get(index1, index2)
        return raw.strip() if index2 == "end" else raw


# ── Combobox redondeado ───────────────────────────────────────────────────────
def combobox_redondeado(master, valores: list,
                         ancho_caracteres: int = 20) -> tuple:
    marco = tk.Frame(master, bg=BLANCO,
                     highlightbackground=GRIS_BORDE, highlightthickness=1)
    combo = ttk.Combobox(marco, values=valores, width=ancho_caracteres,
                          state="readonly", font=(FUENTE, 10))
    combo.pack(fill="x", padx=1, pady=1)
    if valores:
        combo.current(0)
    return marco, combo


# ── DateEntry redondeado ──────────────────────────────────────────────────────
def date_entry_redondeado(master, ancho_caracteres: int = 16) -> tuple:
    from tkcalendar import DateEntry
    marco = tk.Frame(master, bg=BLANCO,
                     highlightbackground=GRIS_BORDE, highlightthickness=1)
    entry = DateEntry(
        marco, width=ancho_caracteres, font=(FUENTE, 10),
        background=PRIMARIO, foreground="white",
        borderwidth=0, relief="flat", date_pattern="yyyy-mm-dd")
    entry.pack(fill="x", padx=1, pady=1)
    return marco, entry
