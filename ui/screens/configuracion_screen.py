"""
Pantalla Configuración — cambio de contraseñas.

El Responsable puede cambiar:
- Su propia contraseña
- La contraseña del usuario Auditoría
"""
import re
import tkinter as tk

from config.settings import APP_CONFIG
from db.connection import get_cursor
from models.entities import Usuario
from ui.components.dialogs import mostrar_error, mostrar_ok, confirmar
from ui.theme import (BLANCO, FONDO_APP, FUENTE, GRIS_BORDE, GRIS_TEXTO,
                       NEGRO_TEXTO, PRIMARIO)
from utils.security import hash_contrasena

_C_ERR = "#E53935"
_C_OK  = "#27AE60"
_C_NEU = "#CDD5E0"
_MIN   = 6


def _cambiar_contrasena_bd(nombre_usuario: str, nueva: str) -> None:
    contrasena_hasheada = hash_contrasena(nueva)
    with get_cursor(commit=True) as cur:
        cur.execute(
            "UPDATE usuario SET contrasena_hash = %s WHERE nombre_usuario = %s",
            (contrasena_hasheada, nombre_usuario))


class PantallaConfiguracion(tk.Frame):

    def __init__(self, master, usuario: Usuario):
        super().__init__(master, bg=FONDO_APP, padx=28, pady=22)
        self._usuario = usuario
        self._construir()

    def _construir(self):
        # Encabezado
        tk.Label(self, text="Configuración",
                  font=("Georgia", 16, "bold"), bg=FONDO_APP, fg=NEGRO_TEXTO).pack(anchor="w")
        tk.Label(self, text="Gestión de contraseñas del sistema.",
                  bg=FONDO_APP, fg=GRIS_TEXTO, font=("Georgia", 9)).pack(anchor="w", pady=(2, 24))

        # Info sistema
        card_info = tk.Frame(self, bg=BLANCO,
                              highlightbackground=GRIS_BORDE, highlightthickness=1)
        card_info.pack(fill="x", pady=(0, 24))
        ci = tk.Frame(card_info, bg=BLANCO, padx=20, pady=14)
        ci.pack(fill="x")
        for i, (e, v) in enumerate([
            ("Versión de NormaLAB", APP_CONFIG.version),
            ("Usuario activo",      self._usuario.nombre_completo),
            ("Rol",                 self._usuario.nombre_rol),
        ]):
            tk.Label(ci, text=e, font=(FUENTE, 9, "bold"),
                      bg=BLANCO, fg=NEGRO_TEXTO).grid(row=i, column=0, sticky="w", pady=3)
            tk.Label(ci, text=str(v), bg=BLANCO, fg=GRIS_TEXTO,
                      font=(FUENTE, 9)).grid(row=i, column=1, sticky="w", padx=(20, 0), pady=3)

        # Contenedor de dos tarjetas lado a lado
        fila = tk.Frame(self, bg=FONDO_APP)
        fila.pack(fill="x", expand=False)
        fila.columnconfigure(0, weight=1)
        fila.columnconfigure(1, weight=1)

        self._construir_tarjeta(fila, 0,
            titulo="Cambiar contraseña — Responsable SG-SST",
            color_borde=PRIMARIO,
            nombre_usuario="responsable")

        self._construir_tarjeta(fila, 1,
            titulo="Cambiar contraseña — Auditoría",
            color_borde="#7B5EA7",
            nombre_usuario="auditoria")

    def _construir_tarjeta(self, parent, col, titulo, color_borde, nombre_usuario):
        card = tk.Frame(parent, bg=BLANCO,
                         highlightbackground=color_borde, highlightthickness=2)
        card.grid(row=0, column=col, sticky="nsew",
                   padx=(0 if col == 0 else 10, 0 if col == 1 else 10),
                   pady=4)
        c = tk.Frame(card, bg=BLANCO, padx=20, pady=18)
        c.pack(fill="x")

        tk.Label(c, text=titulo, font=(FUENTE, 10, "bold"),
                  bg=BLANCO, fg=NEGRO_TEXTO, wraplength=280, justify="left").pack(anchor="w", pady=(0, 14))

        # Nueva contraseña
        tk.Label(c, text="Nueva contraseña", bg=BLANCO, fg=NEGRO_TEXTO,
                  font=(FUENTE, 9, "bold")).pack(anchor="w", pady=(0, 4))
        e1 = tk.Entry(c, show="•", font=(FUENTE, 10), width=30, relief="flat",
                       highlightbackground=_C_NEU, highlightthickness=1,
                       insertbackground=NEGRO_TEXTO)
        e1.pack(fill="x", pady=(0, 4))
        l1 = tk.Label(c, text="", fg=_C_ERR, bg=BLANCO, font=(FUENTE, 8))
        l1.pack(anchor="w", pady=(0, 10))

        # Confirmar contraseña
        tk.Label(c, text="Confirmar contraseña", bg=BLANCO, fg=NEGRO_TEXTO,
                  font=(FUENTE, 9, "bold")).pack(anchor="w", pady=(0, 4))
        e2 = tk.Entry(c, show="•", font=(FUENTE, 10), width=30, relief="flat",
                       highlightbackground=_C_NEU, highlightthickness=1,
                       insertbackground=NEGRO_TEXTO)
        e2.pack(fill="x", pady=(0, 4))
        l2 = tk.Label(c, text="", fg=_C_ERR, bg=BLANCO, font=(FUENTE, 8))
        l2.pack(anchor="w", pady=(0, 4))

        # Requisitos en tiempo real
        req = tk.Label(c, text=f"Mínimo {_MIN} caracteres, al menos 1 letra y 1 número.",
                        bg=BLANCO, fg=GRIS_TEXTO, font=(FUENTE, 8), wraplength=260)
        req.pack(anchor="w", pady=(0, 14))

        def _live(_e=None):
            p1 = e1.get()
            p2 = e2.get()
            ok_len  = len(p1) >= _MIN
            ok_let  = bool(re.search(r'[A-Za-záéíóúüÁÉÍÓÚÜñÑ]', p1))
            ok_num  = bool(re.search(r'\d', p1))
            todo_ok = ok_len and ok_let and ok_num
            if p1:
                e1.configure(highlightbackground=_C_OK if todo_ok else _C_ERR,
                              highlightthickness=2 if not todo_ok else 1)
                if not todo_ok:
                    fallos = []
                    if not ok_len:  fallos.append(f"mínimo {_MIN} chars")
                    if not ok_let:  fallos.append("una letra")
                    if not ok_num:  fallos.append("un número")
                    l1.config(text="Necesita: " + ", ".join(fallos))
                else:
                    l1.config(text="")
            if p2:
                ok2 = p1 == p2
                e2.configure(highlightbackground=_C_OK if ok2 else _C_ERR,
                              highlightthickness=2 if not ok2 else 1)
                l2.config(text="" if ok2 else "Las contraseñas no coinciden.")

        e1.bind("<KeyRelease>", _live)
        e2.bind("<KeyRelease>", _live)

        # Botón guardar
        tk.Frame(c, bg=GRIS_BORDE, height=1).pack(fill="x", pady=(0, 12))
        btn_g = tk.Label(c, text="🔒  Guardar contraseña",
                          bg=color_borde, fg=BLANCO,
                          font=(FUENTE, 9, "bold"), padx=16, pady=8, cursor="hand2")
        btn_g.pack(anchor="e")
        btn_g.bind("<Button-1>",
                   lambda _e, n=nombre_usuario, en1=e1, en2=e2, ln1=l1, ln2=l2:
                   self._guardar(n, en1, en2, ln1, ln2))
        btn_g.bind("<Enter>", lambda _e: btn_g.configure(bg="#1A3A6A" if color_borde==PRIMARIO else "#5C3D7A"))
        btn_g.bind("<Leave>", lambda _e: btn_g.configure(bg=color_borde))

    def _guardar(self, nombre_usuario, e1, e2, l1, l2):
        p1 = e1.get()
        p2 = e2.get()

        if not p1:
            l1.config(text="Ingrese la nueva contraseña.")
            e1.focus_set()
            return

        ok_len = len(p1) >= _MIN
        ok_let = bool(re.search(r'[A-Za-záéíóúüÁÉÍÓÚÜñÑ]', p1))
        ok_num = bool(re.search(r'\d', p1))
        if not (ok_len and ok_let and ok_num):
            fallos = []
            if not ok_len:  fallos.append(f"mínimo {_MIN} caracteres")
            if not ok_let:  fallos.append("al menos una letra")
            if not ok_num:  fallos.append("al menos un número")
            mostrar_error(self, "La contraseña no cumple los requisitos:\n• " +
                          "\n• ".join(fallos), "Contraseña inválida")
            return

        if p1 != p2:
            l2.config(text="Las contraseñas no coinciden.")
            mostrar_error(self, "Las contraseñas no coinciden.", "Error")
            return

        label = "Responsable SG-SST" if nombre_usuario == "responsable" else "Auditoría"
        if not confirmar(self,
            f"¿Cambiar la contraseña del usuario {label}?", "Confirmar"):
            return

        try:
            _cambiar_contrasena_bd(nombre_usuario, p1)
            mostrar_ok(self,
                f"✅  Contraseña del usuario {label}\ncambiada correctamente.",
                "Contraseña actualizada")
            e1.delete(0, "end")
            e2.delete(0, "end")
            l1.config(text="")
            l2.config(text="")
            for e in (e1, e2):
                e.configure(highlightbackground=_C_NEU, highlightthickness=1)
        except Exception as exc:
            mostrar_error(self, f"No se pudo cambiar la contraseña:\n{exc}", "Error")