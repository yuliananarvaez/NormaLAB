"""
Tooltip reutilizable: muestra una breve descripción al pasar el mouse
sobre cualquier widget. Implementado como un ÚNICO popup compartido a
nivel de módulo (patrón singleton): en todo momento existe como máximo
una ventana de tooltip visible en toda la aplicación. Esto garantiza
que, sin importar cuántas veces se reconstruyan o reestilicen los
widgets (por ejemplo al cambiar el ítem activo del menú lateral), nunca
queden textos de ayuda "huérfanos" acumulados en pantalla: cualquier
tooltip nuevo retira automáticamente al anterior, y un temporizador de
seguridad lo oculta si por cualquier motivo no llega el evento
`<Leave>`.
"""
import tkinter as tk

_VENTANA_TOOLTIP: tk.Toplevel | None = None
_ID_TEMPORIZADOR_MOSTRAR = None
_ID_TEMPORIZADOR_SEGURIDAD = None
_RAIZ: tk.Misc | None = None

_RETRASO_MOSTRAR_MS = 350
_TIEMPO_MAXIMO_VISIBLE_MS = 6000  # seguridad: se autodestruye aunque falle <Leave>


def _ocultar_inmediatamente(_evento=None):
    """Destruye el tooltip activo (si existe) y cancela cualquier temporizador
    pendiente. Es la única función que crea o destruye la ventana, por lo
    que no puede haber más de una instancia viva al mismo tiempo."""
    global _VENTANA_TOOLTIP, _ID_TEMPORIZADOR_MOSTRAR, _ID_TEMPORIZADOR_SEGURIDAD
    if _ID_TEMPORIZADOR_MOSTRAR is not None and _RAIZ is not None:
        try:
            _RAIZ.after_cancel(_ID_TEMPORIZADOR_MOSTRAR)
        except tk.TclError:
            pass
        _ID_TEMPORIZADOR_MOSTRAR = None
    if _ID_TEMPORIZADOR_SEGURIDAD is not None and _RAIZ is not None:
        try:
            _RAIZ.after_cancel(_ID_TEMPORIZADOR_SEGURIDAD)
        except tk.TclError:
            pass
        _ID_TEMPORIZADOR_SEGURIDAD = None
    if _VENTANA_TOOLTIP is not None:
        try:
            _VENTANA_TOOLTIP.destroy()
        except tk.TclError:
            pass
        _VENTANA_TOOLTIP = None


def _mostrar_para(widget, texto: str):
    global _VENTANA_TOOLTIP, _ID_TEMPORIZADOR_SEGURIDAD, _RAIZ
    _ocultar_inmediatamente()  # garantiza que nunca coexistan dos tooltips
    if not widget.winfo_exists():
        return
    _RAIZ = widget.winfo_toplevel()
    x = widget.winfo_rootx() + 12
    y = widget.winfo_rooty() + widget.winfo_height() + 6
    ventana = tk.Toplevel(widget)
    ventana.wm_overrideredirect(True)
    ventana.wm_geometry(f"+{x}+{y}")
    ventana.attributes("-topmost", True)
    tk.Label(ventana, text=texto, justify="left", background="#1F2937", foreground="#FFFFFF",
              font=("Georgia", 8), padx=8, pady=4).pack()
    _VENTANA_TOOLTIP = ventana
    # Temporizador de seguridad: si por cualquier razón el widget nunca
    # recibe <Leave> (p. ej. fue destruido o reestilizado a mitad de
    # camino), el tooltip igualmente desaparece solo.
    _ID_TEMPORIZADOR_SEGURIDAD = _RAIZ.after(_TIEMPO_MAXIMO_VISIBLE_MS, _ocultar_inmediatamente)


class ToolTip:
    """
    Vincula el tooltip compartido a un widget concreto. Todas las
    instancias comparten el mismo popup singleton (ver funciones de
    módulo arriba), por lo que vincular un tooltip varias veces al
    mismo widget —algo que puede ocurrir si una pantalla se reconstruye—
    nunca produce ventanas duplicadas.
    """

    def __init__(self, widget, texto: str, retraso_ms: int = _RETRASO_MOSTRAR_MS):
        self.widget = widget
        self.texto = texto
        self.retraso_ms = retraso_ms
        widget.bind("<Enter>", self._al_entrar, add="+")
        widget.bind("<Leave>", _ocultar_inmediatamente, add="+")
        widget.bind("<ButtonPress>", _ocultar_inmediatamente, add="+")
        widget.bind("<Destroy>", _ocultar_inmediatamente, add="+")

    def _al_entrar(self, _evento=None):
        global _ID_TEMPORIZADOR_MOSTRAR, _RAIZ
        _ocultar_inmediatamente()
        if not self.widget.winfo_exists():
            return
        _RAIZ = self.widget.winfo_toplevel()
        _ID_TEMPORIZADOR_MOSTRAR = _RAIZ.after(
            self.retraso_ms, lambda: _mostrar_para(self.widget, self.texto))


def agregar_tooltip(widget, texto: str) -> ToolTip:
    return ToolTip(widget, texto)
