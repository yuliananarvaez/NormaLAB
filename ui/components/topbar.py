"""
Cabecera institucional — banda azul con logo + NormaLAB + rol + cerrar sesión.
"""
import os
import tkinter as tk

from config.settings import APP_CONFIG
from utils import paths

_AZUL     = "#0F2547"
_CAJA     = "#172D5A"
_BLANCO   = "#FFFFFF"
_AMARILLO = "#FFC107"
_FUENTE   = "Georgia"

try:
    from PIL import Image as _PILImage, ImageTk
    _PIL = True
except ImportError:
    _PIL = False


def _cargar_logo_blanco(alto_px: int):
    ruta = paths.ruta_asset("logo_universidad.png")
    if not _PIL or not os.path.exists(ruta):
        return None
    try:
        img = _PILImage.open(ruta).convert("RGB")
        factor = alto_px / img.height
        new_w = max(1, int(img.width * factor))
        img = img.resize((new_w, alto_px), _PILImage.LANCZOS)
        return ImageTk.PhotoImage(img)
    except Exception:
        return None


class BarraSuperior(tk.Frame):

    def __init__(self, master, nombre_rol: str = "",
                 on_cerrar_sesion=None):
        super().__init__(master, bg=_AZUL)
        self._logo_ref = None
        self._on_cerrar_sesion = on_cerrar_sesion

        b1 = tk.Frame(self, bg=_AZUL, height=47)
        b1.pack(fill="x")
        b1.pack_propagate(False)

        # ── Izquierda: logo + nombre ─────────────────────────────────────────
        izq = tk.Frame(b1, bg=_AZUL)
        izq.pack(side="left", padx=16)

        caja_ext = tk.Frame(izq, bg=_CAJA, padx=2, pady=2)
        caja_ext.pack(side="left", padx=(0, 10))
        caja = tk.Frame(caja_ext, bg=_BLANCO, padx=2, pady=1)
        caja.pack()

        logo_img = _cargar_logo_blanco(alto_px=30)
        if logo_img:
            self._logo_ref = logo_img
            tk.Label(caja, image=logo_img, bg=_BLANCO).pack()
        else:
            tk.Label(caja, text="🏛", bg=_BLANCO, fg=_CAJA,
                     font=(_FUENTE, 16)).pack()

        tk.Label(izq, text="NormaLAB", bg=_AZUL, fg=_BLANCO,
                 font=(_FUENTE, 14, "bold")).pack(side="left")

        # ── Derecha: cerrar sesión + rol ─────────────────────────────────────
        if on_cerrar_sesion:
            btn = tk.Label(b1, text="⏻  Cerrar sesión",
                            bg=_AZUL, fg="#90A4AE",
                            font=(_FUENTE, 9), padx=16, cursor="hand2")
            btn.pack(side="right")
            btn.bind("<Button-1>", lambda _e: on_cerrar_sesion())
            btn.bind("<Enter>",    lambda _e: btn.configure(fg=_BLANCO))
            btn.bind("<Leave>",    lambda _e: btn.configure(fg="#90A4AE"))

            tk.Frame(b1, bg="#1A3A6A", width=1).pack(
                side="right", fill="y", pady=8)

        if nombre_rol:
            tk.Label(b1, text=f"👤  {nombre_rol}", bg=_AZUL, fg="#90CAF9",
                      font=(_FUENTE, 9), padx=12).pack(side="right")

        # ── Línea amarilla ───────────────────────────────────────────────────
        tk.Frame(self, bg=_AMARILLO, height=2).pack(fill="x")

    def dibujar_separador(self, master):
        pass
