"""
Sidebar moderno — fondo azul muy oscuro (#0F2547) con iconos coloridos.
Ítem activo: fondo azul medio con texto blanco y borde izquierdo brillante.
"""
import tkinter as tk
from ui.components.tooltip import agregar_tooltip
from ui.theme import (BLANCO, FUENTE, PRIMARIO, PRIMARIO_CLARO,
                       SIDEBAR_BG, SIDEBAR_BG_ACTIVO,
                       SIDEBAR_HOVER, SIDEBAR_TEXTO,
                       SIDEBAR_TEXTO_ACTIVO)

# Cada ítem: (clave, icono, color_icono, etiqueta, tooltip)
ITEMS = [
    ("dashboard",    "📊",  "#4FC3F7", "Dashboard",           "Panel general de indicadores"),
    ("normas",       "📜",  "#81D4FA", "Normas legales",       "Registrar y consultar normas"),
    ("cumplimiento", "✅",  "#A5D6A7", "Cumplimiento",         "Seguimiento de cumplimiento"),
    ("acciones",     "🛠️",  "#EF9A9A", "Acciones correctivas", "Seguimiento de incumplimientos"),
    ("reportes",     "📈",  "#FFE082", "Reportes",             "Exportar la matriz normativa"),
    ("auditoria",    "🔍",  "#CE93D8", "Log auditoría",        "Historial de operaciones"),
    ("configuracion","⚙️",  "#B0BEC5", "Configuración",        "Configuración del sistema"),
]

_F_NORMAL = (FUENTE, 10)
_F_ACTIVO  = (FUENTE, 10, "bold")
_PAD_LADO  = 14
_ANCHO     = 220


class BarraLateral(tk.Frame):

    def __init__(self, master, on_navegar):
        super().__init__(master, bg=SIDEBAR_BG, width=_ANCHO)
        self.pack_propagate(False)
        self._on_navegar = on_navegar
        self._items: dict[str, dict] = {}
        self._activo: str | None = None
        self._construir()

    def _construir(self):
        # Logo/marca en la parte superior del sidebar
        cab = tk.Frame(self, bg=SIDEBAR_BG, height=40)
        cab.pack(fill="x")

        tk.Frame(self, bg="#1A3A6A", height=1).pack(fill="x")

        tk.Frame(self, bg=SIDEBAR_BG, height=12).pack(fill="x")

        for clave, icono, color_ico, etiqueta, tooltip in ITEMS:
            self._crear_item(clave, icono, color_ico, etiqueta, tooltip)

        # Pie del sidebar
        tk.Frame(self, bg="#1A3A6A", height=1).pack(side="bottom", fill="x")
        pie = tk.Frame(self, bg=SIDEBAR_BG, height=40)
        pie.pack(side="bottom", fill="x")

    def _crear_item(self, clave, icono, color_ico, etiqueta, tooltip):
        # Contenedor de fila
        fila = tk.Frame(self, bg=SIDEBAR_BG, cursor="hand2")
        fila.pack(fill="x")

        # Borde izquierdo (4 px) — solo visible cuando está activo
        barra = tk.Frame(fila, bg=SIDEBAR_BG, width=4)
        barra.pack(side="left", fill="y")

        # Contenedor de ancho fijo para el icono (evita que el ancho
        # variable de los emojis desalinee el texto de cada ítem)
        marco_ico = tk.Frame(fila, bg=SIDEBAR_BG, width=44)
        marco_ico.pack(side="left", fill="y")
        marco_ico.pack_propagate(False)

        lbl_ico = tk.Label(marco_ico, text=icono, bg=SIDEBAR_BG,
                           fg=color_ico, font=(FUENTE, 14),
                           cursor="hand2")
        lbl_ico.place(relx=0.0, rely=0.5, anchor="w", x=10)

        # Texto — siempre arranca en la misma posición horizontal
        lbl_txt = tk.Label(fila, text=etiqueta, bg=SIDEBAR_BG,
                           fg=SIDEBAR_TEXTO, font=_F_NORMAL,
                           anchor="w", pady=13, cursor="hand2")
        lbl_txt.pack(side="left", fill="both", expand=True)

        self._items[clave] = {
            "fila":     fila,
            "barra":    barra,
            "marco_ico": marco_ico,
            "icono":    lbl_ico,
            "etiqueta": lbl_txt,
            "color_ico": color_ico,
        }

        for w in (fila, marco_ico, lbl_ico, lbl_txt):
            w.bind("<Button-1>", lambda _e, c=clave: self._on_navegar(c))
            w.bind("<Enter>",   lambda _e, c=clave: self._al_entrar(c), add="+")
            w.bind("<Leave>",   lambda _e, c=clave: self._al_salir(c),  add="+")

        agregar_tooltip(lbl_txt, tooltip)

    def _al_entrar(self, clave):
        if clave == self._activo:
            return
        item = self._items[clave]
        for w in (item["fila"], item["marco_ico"], item["icono"], item["etiqueta"]):
            w.configure(bg=SIDEBAR_HOVER)

    def _al_salir(self, clave):
        if clave == self._activo:
            return
        item = self._items[clave]
        for w in (item["fila"], item["marco_ico"], item["icono"], item["etiqueta"]):
            w.configure(bg=SIDEBAR_BG)

    def marcar_activo(self, clave_activa: str):
        # Desactivar anterior
        if self._activo and self._activo in self._items:
            prev = self._items[self._activo]
            for w in (prev["fila"], prev["marco_ico"], prev["icono"], prev["etiqueta"]):
                w.configure(bg=SIDEBAR_BG)
            prev["icono"].configure(fg=prev["color_ico"])
            prev["etiqueta"].configure(fg=SIDEBAR_TEXTO, font=_F_NORMAL)
            prev["barra"].configure(bg=SIDEBAR_BG)

        self._activo = clave_activa

        if clave_activa in self._items:
            act = self._items[clave_activa]
            for w in (act["fila"], act["marco_ico"], act["icono"], act["etiqueta"]):
                w.configure(bg=SIDEBAR_BG_ACTIVO)
            act["icono"].configure(fg=BLANCO)
            act["etiqueta"].configure(fg=SIDEBAR_TEXTO_ACTIVO, font=_F_ACTIVO)
            act["barra"].configure(bg="#4FC3F7")  # Borde cian brillante

    def ocultar_items(self, claves: list[str]):
        for clave in claves:
            if clave in self._items:
                self._items[clave]["fila"].pack_forget()