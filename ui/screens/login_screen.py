"""
login_screen.py — Inicio de sesión NormaLAB.

El combobox muestra etiquetas legibles.
Internamente autentica siempre por nombre_usuario ('responsable' / 'auditoria'),
que es el identificador estable en la BD.
"""
import tkinter as tk
from tkinter import ttk
from services.auth_service import AuthService, CredencialesInvalidasError
from ui.theme import (BLANCO, FONDO_APP, FUENTE, GRIS_BORDE,
                       GRIS_TEXTO, NEGRO_TEXTO, PRIMARIO)

_ROJO = "#E53935"
_NEU  = "#CDD5E0"

# Etiqueta visible → nombre_usuario real en la BD (nunca cambia)
_USUARIOS = [
    ("Responsable SG-SST", "responsable"),
    ("Auditoría",          "auditoria"),
]


class PantallaLogin(tk.Frame):

    def __init__(self, master, auth: AuthService, on_exito):
        super().__init__(master, bg=FONDO_APP)
        self._auth     = auth
        self._on_exito = on_exito
        self._construir()

    def _construir(self):
        self.columnconfigure(0, weight=1)
        self.rowconfigure(0, weight=1)

        card = tk.Frame(self, bg=BLANCO, padx=48, pady=44,
                         highlightbackground=GRIS_BORDE, highlightthickness=1)
        card.grid(row=0, column=0)

        # ── Encabezado ───────────────────────────────────────────────────────
        tk.Label(card, text="NormaLAB",
                  font=("Georgia", 24, "bold"), bg=BLANCO, fg=PRIMARIO).pack(pady=(0, 4))
        tk.Label(card, text="Gestión de Cumplimiento SG-SST",
                  bg=BLANCO, fg=GRIS_TEXTO, font=("Georgia", 9)).pack(pady=(0, 16))
        tk.Frame(card, bg=GRIS_BORDE, height=1).pack(fill="x", pady=(0, 22))

        # ── Selección de usuario ─────────────────────────────────────────────
        tk.Label(card, text="Usuario", bg=BLANCO,
                  fg=NEGRO_TEXTO, font=(FUENTE, 10, "bold")).pack(anchor="w", pady=(0, 6))
        self._combo = ttk.Combobox(
            card,
            values=[u[0] for u in _USUARIOS],
            state="readonly",
            font=(FUENTE, 11),
            width=26,
        )
        self._combo.pack(fill="x", pady=(0, 16))
        self._combo.current(0)

        # ── Contraseña ───────────────────────────────────────────────────────
        tk.Label(card, text="Contraseña", bg=BLANCO,
                  fg=NEGRO_TEXTO, font=(FUENTE, 10, "bold")).pack(anchor="w", pady=(0, 6))
        self._pwd = tk.Entry(
            card, show="•", font=(FUENTE, 11), width=28,
            relief="flat", highlightbackground=_NEU, highlightthickness=1,
            insertbackground=NEGRO_TEXTO)
        self._pwd.pack(fill="x", pady=(0, 6))
        self._pwd.bind("<Return>", lambda _e: self._intentar())
        self._pwd.focus_set()

        # ── Error ────────────────────────────────────────────────────────────
        self._lbl_err = tk.Label(card, text="", fg=_ROJO,
                                  bg=BLANCO, font=(FUENTE, 8), wraplength=290)
        self._lbl_err.pack(anchor="w", pady=(0, 18))

        # ── Botón ingresar ────────────────────────────────────────────────────
        btn = tk.Label(card, text="Ingresar al sistema",
                        bg=PRIMARIO, fg=BLANCO,
                        font=(FUENTE, 10, "bold"), padx=24, pady=12, cursor="hand2")
        btn.pack(fill="x")
        btn.bind("<Button-1>", lambda _e: self._intentar())
        btn.bind("<Enter>",    lambda _e: btn.configure(bg="#1A3A6A"))
        btn.bind("<Leave>",    lambda _e: btn.configure(bg=PRIMARIO))

    def _intentar(self):
        idx = self._combo.current()
        if idx < 0:
            self._mostrar_error("Seleccione un usuario.")
            return

        nombre_usuario = _USUARIOS[idx][1]   # 'responsable' o 'auditoria'
        pwd = self._pwd.get()

        if not pwd:
            self._mostrar_error("Ingrese la contraseña.")
            self._pwd.focus_set()
            return

        try:
            # Autentica siempre por nombre_usuario (identificador estable)
            usuario = self._auth.iniciar_sesion(nombre_usuario, pwd)
            self._on_exito(usuario)
        except CredencialesInvalidasError as exc:
            self._mostrar_error(str(exc))
            self._pwd.delete(0, "end")
            self._pwd.focus_set()

    def _mostrar_error(self, msg: str):
        self._lbl_err.config(text=msg)
        self._pwd.configure(highlightbackground=_ROJO, highlightthickness=2)
        self.after(2500, lambda: self._pwd.configure(
            highlightbackground=_NEU, highlightthickness=1))
