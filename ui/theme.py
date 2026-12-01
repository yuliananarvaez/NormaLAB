"""
Tema visual NormaLAB — diseño moderno institucional.
Paleta actualizada para un look profesional y contemporáneo.
"""
import tkinter as tk
from tkinter import ttk

# ── Paleta institucional ─────────────────────────────────────────────────────
PRIMARIO         = "#1A4E8C"   # Azul institucional principal
PRIMARIO_OSCURO  = "#0F3266"
PRIMARIO_CLARO   = "#E8F0FC"   # Fondo hover / badge
PRIMARIO_SUAVE   = "#D0E3F8"

# ── Sidebar (moderno oscuro) ─────────────────────────────────────────────────
SIDEBAR_BG        = "#0F2547"   # Azul muy oscuro
SIDEBAR_BG_ACTIVO = "#1A4E8C"   # Azul primario para ítem activo
SIDEBAR_HOVER     = "#172D5A"
SIDEBAR_TEXTO     = "#9BB3D0"   # Gris azulado claro
SIDEBAR_TEXTO_ACTIVO = "#FFFFFF"

# ── Contenido ────────────────────────────────────────────────────────────────
FONDO_APP    = "#F0F4FA"   # Fondo ligeramente azulado
BLANCO       = "#FFFFFF"
GRIS_FONDO   = "#F0F4FA"

# ── Bordes y texto ───────────────────────────────────────────────────────────
GRIS_BORDE       = "#D1DCF0"   # Borde de inputs (azulado suave)
GRIS_BORDE_SUAVE = "#E8EDF8"
GRIS_TEXTO       = "#6B7A99"   # Etiquetas de campo
GRIS_TEXTO_SUAVE = "#9FAABE"
NEGRO_TEXTO      = "#1A2236"   # Texto principal (casi negro azulado)

# ── Colores semánticos ───────────────────────────────────────────────────────
VERDE_BG, VERDE_FG     = "#E6F9F0", "#0E7C4A"
NARANJA_BG, NARANJA_FG = "#FFF4E6", "#C47D0A"
ROJO_BG, ROJO_FG       = "#FEE8E8", "#C0392B"
GRIS_BG, GRIS_FG       = "#EEF1F8", "#5A6680"
AZUL_BG, AZUL_FG       = "#E8F0FC", "#1A4E8C"

# ── Tarjetas / cards ─────────────────────────────────────────────────────────
TARJETA_AZUL    = (PRIMARIO,    PRIMARIO_CLARO)
TARJETA_VERDE   = ("#0E7C4A",   "#E6F9F0")
TARJETA_NARANJA = ("#C47D0A",   "#FFF4E6")
TARJETA_ROJO    = ("#C0392B",   "#FEE8E8")
TARJETA_DORADO  = ("#9A6E00",   "#FFF9E6")

# ── Fuente ───────────────────────────────────────────────────────────────────
FUENTE = "Georgia"

# ── Mapeo de badges ──────────────────────────────────────────────────────────
_MAPA_BADGES = {
    "Cumple":         (VERDE_BG,   VERDE_FG),
    "Vigente":        (VERDE_BG,   VERDE_FG),
    "Cerrada":        (VERDE_BG,   VERDE_FG),
    "En Proceso":     (NARANJA_BG, NARANJA_FG),
    "En proceso":     (NARANJA_BG, NARANJA_FG),
    "En Proceso":   (NARANJA_BG, NARANJA_FG),
    "No Cumple":      (ROJO_BG,    ROJO_FG),
    "No cumple":      (ROJO_BG,    ROJO_FG),
    "Abierta":        (ROJO_BG,    ROJO_FG),
    "Vencida":        (ROJO_BG,    ROJO_FG),
    "No Aplica":      (GRIS_BG,    GRIS_FG),
    "No aplica":      (GRIS_BG,    GRIS_FG),
    "Modificada":     (GRIS_BG,    GRIS_FG),
    "Derogada":       (GRIS_BG,    GRIS_FG),
    "Sin evaluar":    (GRIS_BG,    GRIS_FG),
}

COLORES_GRAFICO = {
    "Cumple":    "#0E7C4A",
    "En Proceso": "#C47D0A",
    "No Cumple": "#C0392B",
    "No Aplica": "#5A6680",
}

DORADO = "#C9940A"
DORADO_OSCURO = "#9A6E00"
ACENTO = DORADO


def colores_badge(nombre_estado: str) -> tuple[str, str]:
    return _MAPA_BADGES.get(nombre_estado, (GRIS_BG, GRIS_FG))


def crear_badge(padre, texto: str) -> tk.Label:
    fondo, letra = colores_badge(texto)
    badge = tk.Label(padre, text=texto, bg=fondo, fg=letra,
                     font=(FUENTE, 8, "bold"), padx=10, pady=3)
    return badge


def crear_boton_outline(padre, texto: str, comando=None,
                         color_borde=None, color_texto=None,
                         font_size: int = 9) -> tk.Frame:
    """Botón outline moderno — fondo blanco, borde gris/azul, texto oscuro."""
    if color_borde is None:
        color_borde = GRIS_BORDE
    if color_texto is None:
        color_texto = NEGRO_TEXTO

    marco = tk.Frame(padre, bg=BLANCO)
    btn = tk.Label(marco, text=texto, bg=BLANCO, fg=color_texto,
                   font=(FUENTE, 12), padx=16, pady=8,
                   cursor="hand2",
                   highlightbackground=color_borde, highlightthickness=1)
    btn.pack()

    if comando:
        marco.bind("<Button-1>", lambda _e: comando())
        btn.bind("<Button-1>", lambda _e: comando())

    def _hi(_e=None): btn.configure(bg="#F5F8FF", highlightbackground=PRIMARIO)
    def _ho(_e=None): btn.configure(bg=BLANCO, highlightbackground=color_borde)
    for w in (marco, btn):
        w.bind("<Enter>", _hi, add="+")
        w.bind("<Leave>", _ho, add="+")
    return marco


def crear_boton_primario(padre, texto: str, comando=None, font_size: int = 9) -> tk.Label:
    """Botón primario azul relleno."""
    btn = tk.Label(padre, text=texto, bg=PRIMARIO, fg=BLANCO,
                   font=(FUENTE, font_size, "bold"), padx=18, pady=9, cursor="hand2")
    if comando:
        btn.bind("<Button-1>", lambda _e: comando())
    btn.bind("<Enter>", lambda _e: btn.configure(bg=PRIMARIO_OSCURO))
    btn.bind("<Leave>", lambda _e: btn.configure(bg=PRIMARIO))
    return btn


def crear_seccion_header(padre, titulo: str, subtitulo: str = "") -> tk.Frame:
    """Encabezado moderno de sección con borde izquierdo de color."""
    marco = tk.Frame(padre, bg=BLANCO)
    linea = tk.Frame(marco, bg=PRIMARIO, width=4)
    linea.pack(side="left", fill="y", padx=(0, 14))
    textos = tk.Frame(marco, bg=BLANCO)
    textos.pack(side="left", fill="y")
    tk.Label(textos, text=titulo, bg=BLANCO, fg=NEGRO_TEXTO,
             font=(FUENTE, 14, "bold")).pack(anchor="w")
    if subtitulo:
        tk.Label(textos, text=subtitulo, bg=BLANCO, fg=GRIS_TEXTO,
                 font=(FUENTE, 8)).pack(anchor="w")
    return marco


def card(padre, padx_int=22, pady_int=18, **kw) -> tk.Frame:
    """Tarjeta blanca con borde sutil — contenedor moderno."""
    c = tk.Frame(padre, bg=BLANCO,
                 highlightbackground=GRIS_BORDE, highlightthickness=1, **kw)
    return c


def vincular_hover(widget, color_normal: str, color_hover: str,
                   atributo: str = "bg") -> None:
    widget.bind("<Enter>", lambda _e: widget.configure(**{atributo: color_hover}), add="+")
    widget.bind("<Leave>", lambda _e: widget.configure(**{atributo: color_normal}), add="+")


def animar_color(widget, *args, **kwargs):
    pass


def aplicar_tema(raiz: tk.Tk) -> None:
    estilo = ttk.Style(raiz)
    estilo.theme_use("clam")
    raiz.configure(bg=GRIS_FONDO)

    estilo.configure(".", font=(FUENTE, 10), background=BLANCO)
    estilo.configure("TFrame", background=BLANCO)
    estilo.configure("TLabel", background=BLANCO, foreground=NEGRO_TEXTO, font=(FUENTE, 10))
    estilo.configure("TButton", font=(FUENTE, 10), padding=6)

    estilo.configure("TEntry", padding=6, fieldbackground=BLANCO,
                     borderwidth=1, bordercolor=GRIS_BORDE, relief="flat")
    estilo.configure("TCombobox", padding=5, fieldbackground=BLANCO,
                     borderwidth=1, bordercolor=GRIS_BORDE)
    estilo.configure("Redondeado.TCombobox", borderwidth=1, relief="flat",
                     fieldbackground=BLANCO, background=BLANCO,
                     bordercolor=GRIS_BORDE)
    estilo.map("Redondeado.TCombobox",
               fieldbackground=[("readonly", BLANCO)],
               bordercolor=[("focus", PRIMARIO)])

    estilo.configure("Treeview", rowheight=34, font=(FUENTE, 9),
                     fieldbackground=BLANCO, background=BLANCO, foreground=NEGRO_TEXTO)
    estilo.configure("Treeview.Heading", font=(FUENTE, 9, "bold"),
                     background="#EEF2FC", foreground=NEGRO_TEXTO, relief="flat")
    estilo.map("Treeview",
               background=[("selected", PRIMARIO_CLARO)],
               foreground=[("selected", NEGRO_TEXTO)])

    estilo.configure("Primario.TButton", background=PRIMARIO, foreground=BLANCO,
                     font=(FUENTE, 10, "bold"), padding=9, borderwidth=0)
    estilo.map("Primario.TButton", background=[("active", PRIMARIO_OSCURO)])

    estilo.configure("TNotebook", background=GRIS_FONDO, borderwidth=0)
    estilo.configure("TNotebook.Tab", padding=(14, 8), font=(FUENTE, 9, "bold"))
