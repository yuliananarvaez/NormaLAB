"""
Diálogos limpios para NormaLAB — sin cabecera de color ni ícono.
Solo mensaje de texto y botón(es). El título va únicamente en la barra del SO.
"""
import tkinter as tk
from ui.theme import BLANCO, FUENTE, GRIS_BORDE, GRIS_TEXTO, NEGRO_TEXTO, PRIMARIO

_AZUL_BTN   = "#1A4E8C"
_ROJO_BTN   = "#B91C1C"
_GRIS_BTN   = "#6B7280"


def _btn(padre, texto, bg, cmd):
    b = tk.Label(padre, text=texto, bg=bg, fg=BLANCO,
                 font=(FUENTE, 9, "bold"), padx=20, pady=8, cursor="hand2")
    def _oscurecer(c):
        r,g,b_ = int(c[1:3],16), int(c[3:5],16), int(c[5:7],16)
        f = 0.82
        return f"#{int(r*f):02X}{int(g*f):02X}{int(b_*f):02X}"
    b.bind("<Button-1>", lambda _e: cmd())
    b.bind("<Enter>",    lambda _e: b.configure(bg=_oscurecer(bg)))
    b.bind("<Leave>",    lambda _e: b.configure(bg=bg))
    return b


def _base(padre, titulo, mensaje, ancho=380):
    w = tk.Toplevel(padre)
    w.withdraw()
    w.title(titulo)
    w.configure(bg=BLANCO)
    w.resizable(False, False)

    # Contenedor único: mensaje + botones
    body = tk.Frame(w, bg=BLANCO, padx=32, pady=28)
    body.pack(fill="both", expand=True)

    tk.Label(body, text=mensaje, bg=BLANCO, fg=NEGRO_TEXTO,
             font=(FUENTE, 10), wraplength=ancho,
             justify="left").pack(anchor="w", pady=(0, 22))

    return w, body


def _centrar(w):
    w.update_idletasks()
    sw, sh = w.winfo_screenwidth(), w.winfo_screenheight()
    ww, wh = w.winfo_reqwidth(), w.winfo_reqheight()
    w.geometry(f"{ww}x{wh}+{(sw-ww)//2}+{(sh-wh)//2}")
    w.deiconify()
    w.lift()
    w.focus_force()


# ── Diálogos de un solo botón ─────────────────────────────────────────────

def mostrar_error(padre, mensaje: str, titulo: str = "Error") -> None:
    w, body = _base(padre, titulo, mensaje)
    pie = tk.Frame(body, bg=BLANCO); pie.pack(anchor="e")
    _btn(pie, "  Cerrar  ", _ROJO_BTN, w.destroy).pack()
    w.grab_set(); _centrar(w); w.wait_window(w)


def mostrar_info(padre, mensaje: str, titulo: str = "Información") -> None:
    w, body = _base(padre, titulo, mensaje)
    pie = tk.Frame(body, bg=BLANCO); pie.pack(anchor="e")
    _btn(pie, "  Aceptar  ", _AZUL_BTN, w.destroy).pack()
    w.grab_set(); _centrar(w); w.wait_window(w)


def mostrar_ok(padre, mensaje: str, titulo: str = "Operación exitosa") -> None:
    w, body = _base(padre, titulo, mensaje)
    pie = tk.Frame(body, bg=BLANCO); pie.pack(anchor="e")
    _btn(pie, "  Aceptar  ", _AZUL_BTN, w.destroy).pack()
    w.grab_set(); _centrar(w); w.wait_window(w)


def mostrar_alerta(padre, mensaje: str, titulo: str = "Advertencia") -> None:
    w, body = _base(padre, titulo, mensaje)
    pie = tk.Frame(body, bg=BLANCO); pie.pack(anchor="e")
    _btn(pie, "  Entendido  ", _AZUL_BTN, w.destroy).pack()
    w.grab_set(); _centrar(w); w.wait_window(w)


# ── Diálogos de confirmación ─────────────────────────────────────────────

def confirmar(padre, mensaje: str, titulo: str = "Confirmar",
              texto_si: str = "Sí, continuar",
              texto_no: str = "Cancelar") -> bool:
    resultado = [False]
    w, body = _base(padre, titulo, mensaje)
    pie = tk.Frame(body, bg=BLANCO); pie.pack(anchor="e")

    def _si(): resultado[0] = True;  w.destroy()
    def _no(): resultado[0] = False; w.destroy()

    _btn(pie, f"  {texto_no}  ", _GRIS_BTN, _no).pack(side="left", padx=(0, 10))
    _btn(pie, f"  {texto_si}  ", _AZUL_BTN, _si).pack(side="left")
    w.grab_set(); _centrar(w); w.wait_window(w)
    return resultado[0]


def confirmar_eliminar(padre, nombre_entidad: str,
                       detalle: str = "") -> bool:
    resultado = [False]
    partes = [f"¿Eliminar '{nombre_entidad}'?" if nombre_entidad else "¿Eliminar este registro?"]
    if detalle:
        partes.append(detalle)
    partes.append("Esta acción no se puede deshacer.")
    mensaje = "\n\n".join(partes)

    w, body = _base(padre, "Confirmar eliminación", mensaje, ancho=400)
    pie = tk.Frame(body, bg=BLANCO); pie.pack(anchor="e")

    def _si(): resultado[0] = True;  w.destroy()
    def _no(): resultado[0] = False; w.destroy()

    _btn(pie, "  Cancelar  ", _GRIS_BTN, _no).pack(side="left", padx=(0, 10))
    _btn(pie, "  Eliminar  ", _ROJO_BTN, _si).pack(side="left")
    w.grab_set(); _centrar(w); w.wait_window(w)
    return resultado[0]
