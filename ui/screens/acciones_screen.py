"""
Pantalla "Acciones correctivas" — v5.2.

Cambios respecto a v5:
  • La acción correctiva se registra SOBRE UN SEGUIMIENTO con estado
    'No Cumple' (antes se elegía la norma).
  • Se muestran, en solo lectura, el título de la norma, su objeto, las
    acciones de mejora del seguimiento y el responsable.
  • El responsable se toma automáticamente de la norma (Normas legales).
  • Tabla reorganizada: Código, Norma, Seguimiento, Descripción, Estado,
    Responsable, Fecha límite y Opciones; filas sin superposición.
"""
import tkinter as tk
from datetime import date

from models.entities import AccionCorrectiva
from repositories.catalogo_repository import CatalogoRepository
from repositories.seguimiento_repository import SeguimientoRepository
from services.accion_service import AccionCorrectivaService
from services.auth_service import AccesoNoAutorizadoError
from services.norma_service import NormaService, ValidacionError
from ui.components.dialogs import confirmar, mostrar_error, mostrar_info
from ui.components.inputs import AreaTexto, CampoTexto, combobox_redondeado, date_entry_redondeado
from ui.components.tooltip import agregar_tooltip
from ui.components.validators import (COLOR_ERR, COLOR_OK, validar_campo_al_guardar,
                                      validar_descripcion)
from ui.theme import (BLANCO, FONDO_APP, FUENTE, GRIS_BORDE, GRIS_TEXTO, NEGRO_TEXTO,
                      PRIMARIO, PRIMARIO_CLARO, crear_badge, crear_boton_outline, vincular_hover)

# (clave, título, ancho mínimo). La descripción se estira con la ventana.
_COLS_TABLA = [
    ("codigo",      "Código",                   100),
    ("norma",       "Norma",                    115),
    ("seguimiento", "Seguimiento",               85),
    ("descripcion", "Descripción de la acción", 200),
    ("estado",      "Estado",                    95),
    ("responsable", "Responsable",              115),
    ("fecha",       "Fecha límite",              85),
    ("opciones",    "Opciones",                  70),
]
_COL_EXPANDIBLE = 3

_FONDO_INFO = "#F7F9FC"
_ROJO = "#C0392B"


def _etiqueta_seguimiento(s: dict) -> str:
    texto = (f"{s['nombre_tipo']} {s['numero']}/{s['anio']}  ·  "
             f"Seguimiento del {s['fecha_evaluacion']}")
    if s.get("descripcion"):
        texto += f"  ·  {s['descripcion'][:40]}"
    if s.get("n_acciones"):
        texto += f"   (ya tiene {s['n_acciones']} acción(es))"
    return texto


class PantallaAcciones(tk.Frame):

    def __init__(self, master, norma_service: NormaService,
                 accion_service: AccionCorrectivaService,
                 solo_lectura: bool = False):
        super().__init__(master, bg=FONDO_APP)
        self._normas = norma_service
        self._solo_lectura = solo_lectura
        self._acciones = accion_service
        self._catalogo = CatalogoRepository()
        self._seguimientos = SeguimientoRepository()
        self._vista: tk.Frame | None = None
        self._mostrar_lista()

    def _limpiar(self):
        if self._vista:
            self._vista.destroy()
        self._vista = None

    def _mostrar_lista(self):
        self._limpiar()
        v = _VistaListaAcciones(self, self._acciones, self._catalogo,
                                solo_lectura=self._solo_lectura,
                                on_nueva=self._abrir_nueva,
                                on_editar=self._abrir_editar)
        v.pack(fill="both", expand=True)
        self._vista = v

    def _abrir_nueva(self):
        try:
            disponibles = self._seguimientos.listar_no_cumple()
        except Exception as exc:
            mostrar_error(self, f"Error al consultar seguimientos: {exc}", "Error")
            return
        if not disponibles:
            mostrar_info(
                self,
                "No hay seguimientos con estado 'No Cumple' registrados.\n\n"
                "Las acciones correctivas se registran sobre un seguimiento.\n"
                "Primero registre un seguimiento con estado 'No Cumple'\n"
                "en el módulo Cumplimiento.",
                "Sin seguimientos disponibles")
            return
        self._abrir_formulario(None, disponibles)

    def _abrir_editar(self, accion: AccionCorrectiva):
        try:
            disponibles = self._seguimientos.listar_no_cumple()
        except Exception as exc:
            mostrar_error(self, f"Error al consultar seguimientos: {exc}", "Error")
            return
        self._abrir_formulario(accion, disponibles)

    def _abrir_formulario(self, accion, disponibles):
        self._limpiar()
        v = _VistaFormularioAccion(self, self._acciones, self._catalogo, disponibles,
                                   accion=accion, on_done=self._mostrar_lista)
        v.pack(fill="both", expand=True)
        self._vista = v


# ─── Lista ────────────────────────────────────────────────────────────────────
class _VistaListaAcciones(tk.Frame):

    def __init__(self, master, accion_service, catalogo, on_nueva, on_editar,
                 solo_lectura=False):
        super().__init__(master, bg=FONDO_APP, padx=28, pady=22)
        self._acciones = accion_service
        self._catalogo = catalogo
        self._on_nueva = on_nueva
        self._on_editar = on_editar
        self._solo_lectura = solo_lectura
        self._construir()
        self._cargar()

    def _construir(self):
        enc = tk.Frame(self, bg=FONDO_APP)
        enc.pack(fill="x", pady=(0, 4))
        bloque = tk.Frame(enc, bg=FONDO_APP)
        bloque.pack(side="left")
        tk.Frame(bloque, bg=PRIMARIO, width=5).pack(side="left", fill="y", padx=(0, 12))
        tk.Label(bloque, text="Acciones correctivas", font=(FUENTE, 16, "bold"),
                 bg=FONDO_APP, fg=NEGRO_TEXTO).pack(side="left")
        if not self._solo_lectura:
            crear_boton_outline(enc, "+  Registrar acción",
                                comando=self._on_nueva).pack(side="right")

        tk.Label(self, text="Acciones registradas sobre los seguimientos de cumplimiento "
                            "con estado 'No Cumple'.",
                 bg=FONDO_APP, fg=GRIS_TEXTO, font=(FUENTE, 9)).pack(anchor="w", pady=(0, 12))

        barra = tk.Frame(self, bg=FONDO_APP)
        barra.pack(fill="x", pady=(0, 10))
        tk.Label(barra, text="Estado de avance:", bg=FONDO_APP,
                 fg=GRIS_TEXTO, font=(FUENTE, 9)).pack(side="left", padx=(0, 8))
        todos = self._catalogo.estados_accion_correctiva()
        orden = {"En Proceso": 0, "Cerrada": 1}
        solo = sorted([(id_, n) for id_, n in todos if n in orden], key=lambda e: orden[e[1]])
        self._estados = [("", "Todos los estados")] + solo
        mc, self.combo_estado = combobox_redondeado(
            barra, [e[1] for e in self._estados], ancho_caracteres=22)
        mc.pack(side="left")
        self.combo_estado.bind("<<ComboboxSelected>>", lambda _e: self._cargar())
        crear_boton_outline(barra, "🔍  Filtrar",
                            comando=self._cargar).pack(side="left", padx=8)
        self._lbl_total = tk.Label(self, text="", bg=FONDO_APP, fg=GRIS_TEXTO, font=(FUENTE, 8))
        self._lbl_total.pack(anchor="w", pady=(0, 6))

        cont = tk.Frame(self, bg=FONDO_APP)
        cont.pack(fill="both", expand=True)
        self._canvas = tk.Canvas(cont, bg=FONDO_APP, highlightthickness=0)
        bv = tk.Scrollbar(cont, orient="vertical", command=self._canvas.yview)
        bh = tk.Scrollbar(cont, orient="horizontal", command=self._canvas.xview)
        self._canvas.configure(yscrollcommand=bv.set, xscrollcommand=bh.set)
        bv.pack(side="right", fill="y")
        bh.pack(side="bottom", fill="x")
        self._canvas.pack(side="left", fill="both", expand=True)
        self._contenido = tk.Frame(self._canvas, bg=FONDO_APP)
        self._win = self._canvas.create_window((0, 0), window=self._contenido, anchor="nw")
        self._contenido.bind(
            "<Configure>",
            lambda _e: self._canvas.configure(scrollregion=self._canvas.bbox("all")))
        self._canvas.bind("<Configure>", self._ajustar_ancho)
        self._canvas.bind(
            "<MouseWheel>",
            lambda e: self._canvas.yview_scroll(int(-1 * (e.delta / 120)), "units"))

    def _ajustar_ancho(self, e):
        # La tabla ocupa todo el ancho disponible, pero nunca menos que la
        # suma de columnas (en ese caso aparece la barra horizontal).
        minimo = sum(a for _, _, a in _COLS_TABLA) + 8 * len(_COLS_TABLA) + 4
        self._canvas.itemconfig(self._win, width=max(e.width, minimo))

    def _cargar(self):
        for w in self._contenido.winfo_children():
            w.destroy()
        id_est = self._estados[self.combo_estado.current()][0] or None
        acciones = self._acciones.listar(id_est)
        self._lbl_total.config(text=f"{len(acciones)} acción(es)")
        if not acciones:
            tk.Label(self._contenido, text="No hay acciones correctivas registradas.",
                     bg=FONDO_APP, fg=GRIS_TEXTO, font=(FUENTE, 9)).pack(pady=20)
            return
        tabla = tk.Frame(self._contenido, bg=BLANCO,
                         highlightbackground=GRIS_BORDE, highlightthickness=1)
        tabla.pack(fill="x", padx=2, pady=2)
        for idx, (_, _, ancho) in enumerate(_COLS_TABLA):
            tabla.columnconfigure(idx, minsize=ancho,
                                  weight=1 if idx == _COL_EXPANDIBLE else 0)
        tk.Frame(tabla, bg="#EEF2FC").grid(row=0, column=0, columnspan=len(_COLS_TABLA),
                                           sticky="nsew")
        for col, (_, titulo, _) in enumerate(_COLS_TABLA):
            tk.Label(tabla, text=titulo, bg="#EEF2FC", fg=GRIS_TEXTO,
                     font=(FUENTE, 8, "bold"), anchor="w").grid(
                row=0, column=col, sticky="we", padx=4, pady=8)
        tk.Frame(tabla, bg=GRIS_BORDE, height=1).grid(
            row=1, column=0, columnspan=len(_COLS_TABLA), sticky="we")
        for k, a in enumerate(acciones):
            fi = 2 + 2 * k                     # fila de datos; fi+1 = separador
            self._fila(tabla, fi, a, alterna=k % 2 == 1)
            tk.Frame(tabla, bg="#E8EDF8", height=1).grid(
                row=fi + 1, column=0, columnspan=len(_COLS_TABLA), sticky="we")

    def _celda(self, tabla, fi, col, texto, bg, fg=NEGRO_TEXTO, negrita=False,
               ajustar=True):
        ancho = _COLS_TABLA[col][2]
        tk.Label(tabla, text=texto, bg=bg, fg=fg,
                 font=(FUENTE, 9, "bold" if negrita else "normal"),
                 anchor="nw", justify="left",
                 wraplength=(ancho - 4) if ajustar else 0).grid(
            row=fi, column=col, sticky="nsew", padx=4, pady=7)

    def _fila(self, tabla, fi: int, a: AccionCorrectiva, alterna: bool):
        bg = "#F8F9FC" if alterna else BLANCO
        # Fondo continuo de la fila (evita "huecos" entre celdas)
        tk.Frame(tabla, bg=bg).grid(row=fi, column=0, columnspan=len(_COLS_TABLA),
                                    sticky="nsew")

        descripcion = a.descripcion or ""
        if len(descripcion) > 160:
            descripcion = descripcion[:157] + "…"
        vencida = (a.fecha_compromiso and a.fecha_compromiso < date.today()
                   and a.nombre_estado_accion != "Cerrada")

        self._celda(tabla, fi, 0, a.codigo or "—", bg, fg=PRIMARIO, negrita=True,
                    ajustar=False)
        self._celda(tabla, fi, 1, a.norma_titulo or "—", bg)
        self._celda(tabla, fi, 2, str(a.fecha_seguimiento or "—"), bg)
        self._celda(tabla, fi, 3, descripcion, bg)
        m_est = tk.Frame(tabla, bg=bg)
        m_est.grid(row=fi, column=4, sticky="nw", padx=4, pady=7)
        crear_badge(m_est, a.nombre_estado_accion or "—").pack(anchor="w")
        self._celda(tabla, fi, 5, a.nombre_responsable or "—", bg)
        fecha_txt = str(a.fecha_compromiso or "—") + ("\nVencida" if vencida else "")
        self._celda(tabla, fi, 6, fecha_txt, bg, fg=_ROJO if vencida else NEGRO_TEXTO)

        m_op = tk.Frame(tabla, bg=bg)
        m_op.grid(row=fi, column=7, sticky="nw", padx=4, pady=4)
        if self._solo_lectura:
            tk.Label(m_op, text="—", bg=bg, fg=GRIS_TEXTO, font=(FUENTE, 9)).pack()
            return
        btn_ed = tk.Label(m_op, text="✏️", bg=bg, fg=PRIMARIO,
                          font=("Segoe UI Emoji", 12), cursor="hand2", padx=4)
        btn_ed.pack(side="left")
        btn_ed.bind("<Button-1>", lambda _e, ac=a: self._on_editar(ac))
        agregar_tooltip(btn_ed, "Editar acción")
        vincular_hover(btn_ed, bg, PRIMARIO_CLARO)
        btn_del = tk.Label(m_op, text="🗑", bg=bg, fg=_ROJO,
                           font=("Segoe UI Emoji", 12), cursor="hand2", padx=4)
        btn_del.pack(side="left")
        btn_del.bind("<Button-1>", lambda _e, ac=a: self._eliminar(ac))
        agregar_tooltip(btn_del, "Eliminar acción")
        vincular_hover(btn_del, bg, "#FBEAE8")

    def _eliminar(self, a: AccionCorrectiva):
        norma_nombre = a.norma_titulo or f"norma #{a.id_norma}"
        msg = (f"¿Está seguro de eliminar la acción correctiva {a.codigo}\n"
               f"asociada a la norma:\n\n"
               f"  {norma_nombre}\n\n"
               f"Esta acción no se puede deshacer.")
        if not confirmar(self, msg, "Confirmar eliminación"):
            return
        try:
            self._acciones.eliminar(a.id_accion)
            self._cargar()
        except (ValidacionError, AccesoNoAutorizadoError) as exc:
            mostrar_error(self, str(exc), "Error")


# ─── Formulario ───────────────────────────────────────────────────────────────
class _VistaFormularioAccion(tk.Frame):

    def __init__(self, master, accion_service, catalogo, seguimientos: list[dict],
                 accion, on_done):
        super().__init__(master, bg=FONDO_APP)
        self._acciones = accion_service
        self._catalogo = catalogo
        self._accion = accion
        self._on_done = on_done
        self._seg_todos: list[dict] = list(seguimientos)
        self._seg_disp: list[dict] = list(seguimientos)
        self._construir()

    def _construir(self):
        outer = tk.Frame(self, bg=FONDO_APP)
        outer.pack(fill="both", expand=True)
        canvas = tk.Canvas(outer, bg=FONDO_APP, highlightthickness=0)
        barra = tk.Scrollbar(outer, orient="vertical", command=canvas.yview)
        canvas.configure(yscrollcommand=barra.set)
        barra.pack(side="right", fill="y")
        canvas.pack(side="left", fill="both", expand=True)
        cont = tk.Frame(canvas, bg=BLANCO)
        win = canvas.create_window((0, 0), window=cont, anchor="nw")
        cont.bind("<Configure>",
                  lambda _e: canvas.configure(scrollregion=canvas.bbox("all")))
        canvas.bind("<Configure>", lambda e: canvas.itemconfig(win, width=e.width))
        self._construir_form(cont)

    def _construir_form(self, p):
        px = 28

        # ── Encabezado ───────────────────────────────────────────────────────
        enc = tk.Frame(p, bg=BLANCO)
        enc.pack(fill="x", padx=px, pady=(24, 0))
        titulo = "Editar acción correctiva" if self._accion else "Registrar acción correctiva"
        tk.Frame(enc, bg=PRIMARIO, width=5).pack(side="left", fill="y", padx=(0, 12))
        tk.Label(enc, text=titulo, font=(FUENTE, 15, "bold"),
                 bg=BLANCO, fg=NEGRO_TEXTO).pack(side="left", anchor="w")
        tk.Label(p, text="La acción correctiva se registra sobre un seguimiento de "
                         "cumplimiento con estado 'No Cumple'.",
                 bg=BLANCO, fg=GRIS_TEXTO, font=(FUENTE, 9)).pack(
            anchor="w", padx=px + 16, pady=(4, 16))
        tk.Frame(p, bg=GRIS_BORDE, height=1).pack(fill="x", padx=px, pady=(0, 20))

        grid = tk.Frame(p, bg=BLANCO)
        grid.pack(fill="x", padx=px, pady=(0, 20))
        grid.columnconfigure(0, weight=1, uniform="col")
        grid.columnconfigure(1, weight=1, uniform="col")

        # ── Buscador + filtros del seguimiento ────────────────────────────────
        m_bus = tk.Frame(grid, bg=BLANCO)
        m_bus.grid(row=0, column=0, columnspan=2, sticky="we", pady=(0, 8))
        tk.Label(m_bus, text="Buscar seguimiento 'No Cumple'", bg=BLANCO, fg=GRIS_TEXTO,
                 font=(FUENTE, 9)).pack(anchor="w", pady=(0, 4))
        fila_f = tk.Frame(m_bus, bg=BLANCO)
        fila_f.pack(fill="x")
        self._bus_txt = CampoTexto(fila_f, placeholder="Número o título de la norma…",
                                   ancho=26, tipo_val="alfanum")
        self._bus_txt.pack(side="left", padx=(0, 6))
        self._bus_txt.bind("<Return>", lambda _e: self._filtrar())
        anios = sorted({str(s["anio"]) for s in self._seg_todos}, reverse=True)
        self._anios_opts = ["Todos los años"] + anios
        mc_a, self._combo_anio = combobox_redondeado(fila_f, self._anios_opts,
                                                     ancho_caracteres=12)
        mc_a.pack(side="left", padx=(0, 6))
        self._tipos_opts = [("", "Todos los tipos")] + self._catalogo.tipos_norma()
        mc_t, self._combo_tipo = combobox_redondeado(
            fila_f, [t[1] for t in self._tipos_opts], ancho_caracteres=14)
        mc_t.pack(side="left", padx=(0, 6))
        crear_boton_outline(fila_f, "🔍", comando=self._filtrar,
                            font_size=11).pack(side="left")
        self._lbl_sin_resultados = tk.Label(m_bus, text="", fg=_ROJO, bg=BLANCO,
                                            font=(FUENTE, 8))
        self._lbl_sin_resultados.pack(anchor="w", pady=(2, 0))

        # ── Combo de seguimiento ─────────────────────────────────────────────
        m_seg = tk.Frame(grid, bg=BLANCO)
        m_seg.grid(row=1, column=0, columnspan=2, sticky="we", pady=(0, 14))
        tk.Label(m_seg, text="Seguimiento 'No Cumple' *", bg=BLANCO, fg=GRIS_TEXTO,
                 font=(FUENTE, 9)).pack(anchor="w", pady=(0, 4))
        mc_s, self.combo_seg = combobox_redondeado(
            m_seg, [_etiqueta_seguimiento(s) for s in self._seg_disp], ancho_caracteres=80)
        mc_s.pack(anchor="w", fill="x")
        self.combo_seg.bind("<<ComboboxSelected>>", lambda _e: self._al_seleccionar())

        # ── Datos del seguimiento / norma (solo lectura) ─────────────────────
        info = tk.Frame(grid, bg=_FONDO_INFO, highlightbackground=GRIS_BORDE,
                        highlightthickness=1, padx=14, pady=10)
        info.grid(row=2, column=0, columnspan=2, sticky="we", pady=(0, 18))
        info.columnconfigure(1, weight=1)
        self._info_vals = {}
        for i, (clave, etiqueta) in enumerate((
                ("titulo", "Título de la norma"),
                ("objeto", "Objeto"),
                ("mejora", "Acciones de mejora"),
                ("responsable", "Responsable"))):
            tk.Label(info, text=f"{etiqueta}:", bg=_FONDO_INFO, fg=NEGRO_TEXTO,
                     font=(FUENTE, 9, "bold"), anchor="nw").grid(
                row=i, column=0, sticky="nw", padx=(0, 10), pady=3)
            lbl = tk.Label(info, text="—", bg=_FONDO_INFO, fg=GRIS_TEXTO,
                           font=(FUENTE, 9), anchor="nw", justify="left", wraplength=700)
            lbl.grid(row=i, column=1, sticky="nwe", pady=3)
            self._info_vals[clave] = lbl
        tk.Label(info, text="El responsable es el registrado para la norma en "
                            "Normas legales.",
                 bg=_FONDO_INFO, fg=GRIS_TEXTO, font=(FUENTE, 8, "italic")).grid(
            row=4, column=0, columnspan=2, sticky="w", pady=(4, 0))

        # ── Estado de avance + Fecha límite ──────────────────────────────────
        m_est = tk.Frame(grid, bg=BLANCO)
        m_est.grid(row=3, column=0, sticky="we", pady=(0, 18))
        tk.Label(m_est, text="Estado de avance *", bg=BLANCO, fg=GRIS_TEXTO,
                 font=(FUENTE, 9)).pack(anchor="w", pady=(0, 4))
        todos = self._catalogo.estados_accion_correctiva()
        orden = {"En Proceso": 0, "Cerrada": 1}
        self._estados_accion = sorted([(id_, n) for id_, n in todos if n in orden],
                                      key=lambda e: orden[e[1]])
        mc2, self.combo_prog = combobox_redondeado(
            m_est, [e[1] for e in self._estados_accion], ancho_caracteres=22)
        mc2.pack(anchor="w", fill="x")

        m_plazo = tk.Frame(grid, bg=BLANCO)
        m_plazo.grid(row=3, column=1, sticky="we", padx=(12, 0), pady=(0, 18))
        tk.Label(m_plazo, text="Fecha límite *", bg=BLANCO, fg=GRIS_TEXTO,
                 font=(FUENTE, 9)).pack(anchor="w", pady=(0, 4))
        mf, self.sel_fecha = date_entry_redondeado(m_plazo, ancho_caracteres=20)
        mf.pack(anchor="w", fill="x")

        # ── Descripción de la acción ─────────────────────────────────────────
        md = tk.Frame(grid, bg=BLANCO)
        md.grid(row=4, column=0, columnspan=2, sticky="we", pady=(0, 18))
        tk.Label(md, text="Descripción de la acción correctiva *", bg=BLANCO, fg=GRIS_TEXTO,
                 font=(FUENTE, 9)).pack(anchor="w", pady=(0, 4))
        self._txt_desc = AreaTexto(
            md, placeholder="Describa la acción correctiva para subsanar el incumplimiento…",
            ancho=70, alto_lineas=4, tipo_val="libre")
        self._txt_desc.pack(fill="x")
        self._lbl_err_desc = tk.Label(md, text="", fg=COLOR_ERR, bg=BLANCO, font=(FUENTE, 8))
        self._lbl_err_desc.pack(anchor="w")

        # ── Botones ───────────────────────────────────────────────────────────
        tk.Frame(p, bg=GRIS_BORDE, height=1).pack(fill="x", padx=px)
        pie = tk.Frame(p, bg=BLANCO)
        pie.pack(padx=px, pady=20, anchor="e")
        crear_boton_outline(pie, "✕  Cancelar",
                            comando=self._on_done).pack(side="left", padx=(0, 10))
        crear_boton_outline(pie, "💾  Guardar acción",
                            comando=self._guardar,
                            color_borde=PRIMARIO, color_texto=PRIMARIO).pack(side="left")

        if self._accion:
            self._precargar()
        elif self._seg_disp:
            self.combo_seg.current(0)
            self._al_seleccionar()

    # ── helpers ──────────────────────────────────────────────────────────────
    def _seguimiento_actual(self) -> dict | None:
        idx = self.combo_seg.current()
        if 0 <= idx < len(self._seg_disp):
            return self._seg_disp[idx]
        return None

    def _filtrar(self):
        texto = self._bus_txt.get().strip().lower()
        anio_sel = self._combo_anio.get()
        anio_f = None if anio_sel == "Todos los años" else anio_sel
        id_tipo_f = self._tipos_opts[self._combo_tipo.current()][0] or None

        resultado = self._seg_todos
        if texto:
            resultado = [s for s in resultado
                         if texto in str(s["numero"]).lower()
                         or texto in (s["titulo"] or "").lower()
                         or texto in (s["descripcion"] or "").lower()]
        if anio_f:
            resultado = [s for s in resultado if str(s["anio"]) == anio_f]
        if id_tipo_f:
            resultado = [s for s in resultado if s["id_tipo_norma"] == id_tipo_f]

        self._seg_disp = resultado
        self.combo_seg["values"] = [_etiqueta_seguimiento(s) for s in resultado]
        if resultado:
            self.combo_seg.current(0)
            self._lbl_sin_resultados.config(text="")
        else:
            self.combo_seg.set("")
            self._lbl_sin_resultados.config(
                text="No se encontraron seguimientos con los filtros seleccionados.")
        self._al_seleccionar()

    def _al_seleccionar(self):
        s = self._seguimiento_actual()
        valores = {
            "titulo": (s or {}).get("descripcion"),
            "objeto": (s or {}).get("exigencia_legal"),
            "mejora": (s or {}).get("acciones_mejora"),
            "responsable": (s or {}).get("responsable_cargo"),
        }
        vacios = {"titulo": "Sin título registrado.",
                  "objeto": "Sin objeto registrado.",
                  "mejora": "Sin acciones de mejora registradas.",
                  "responsable": "Sin responsable registrado en Normas legales."}
        for clave, lbl in self._info_vals.items():
            if s is None:
                lbl.config(text="—", fg=GRIS_TEXTO)
            elif valores[clave]:
                lbl.config(text=valores[clave], fg=NEGRO_TEXTO)
            else:
                lbl.config(text=vacios[clave], fg=GRIS_TEXTO)

    def _precargar(self):
        a = self._accion
        # Seguimiento: si no está en la lista (caso raro), se muestran los de su norma
        ids = [s["id_seguimiento"] for s in self._seg_disp]
        if a.id_seguimiento not in ids:
            self._seg_disp = [s for s in self._seg_todos if s["id_norma"] == a.id_norma]
            self.combo_seg["values"] = [_etiqueta_seguimiento(s) for s in self._seg_disp]
            ids = [s["id_seguimiento"] for s in self._seg_disp]
        if a.id_seguimiento in ids:
            self.combo_seg.current(ids.index(a.id_seguimiento))
        elif self._seg_disp:
            self.combo_seg.current(0)
        self._al_seleccionar()
        # Estado
        nombres = [e[1] for e in self._estados_accion]
        est = a.nombre_estado_accion or ""
        self.combo_prog.current(nombres.index(est) if est in nombres else 0)
        # Descripción
        if a.descripcion:
            self._txt_desc._al_entrar()
            self._txt_desc.insert("1.0", a.descripcion)
        # Fecha
        if a.fecha_compromiso:
            self.sel_fecha.set_date(a.fecha_compromiso)

    def _guardar(self):
        # ── Seguimiento ──────────────────────────────────────────────────────
        seg = self._seguimiento_actual()
        if not seg:
            mostrar_error(self,
                          "Seleccione el seguimiento 'No Cumple' sobre el que se "
                          "registra la acción.", "Seguimiento no seleccionado")
            return

        # ── Estado de avance ─────────────────────────────────────────────────
        idx_e = self.combo_prog.current()
        if idx_e < 0:
            mostrar_error(self, "Seleccione el estado de avance.", "Error")
            return
        id_estado = self._estados_accion[idx_e][0]

        # ── Descripción: obligatoria ─────────────────────────────────────────
        desc_raw = self._txt_desc.get("1.0", "end").strip()
        ok_d, msg_d = validar_descripcion(desc_raw, "Descripción de la acción")
        if ok_d:
            ok_d, msg_d = validar_campo_al_guardar(desc_raw, "libre", "Descripción de la acción")
        if not ok_d:
            try:
                self._txt_desc.configure(highlightbackground=COLOR_ERR, highlightthickness=2)
            except Exception:
                pass
            self._lbl_err_desc.config(text=msg_d)
            mostrar_error(self, msg_d, "Campo obligatorio")
            return
        try:
            self._txt_desc.configure(highlightbackground=COLOR_OK, highlightthickness=1)
        except Exception:
            pass
        self._lbl_err_desc.config(text="")

        # ── Fecha límite: presente o futura ──────────────────────────────────
        fecha_comp = self.sel_fecha.get_date()
        if fecha_comp < date.today():
            mostrar_error(self,
                          f"La fecha límite ({fecha_comp}) no puede ser una fecha pasada.\n"
                          "Seleccione una fecha presente o futura.",
                          "Fecha inválida")
            return

        accion = AccionCorrectiva(
            id_accion=self._accion.id_accion if self._accion else None,
            codigo=self._accion.codigo if self._accion else "",
            id_norma=seg["id_norma"],
            id_seguimiento=seg["id_seguimiento"],
            descripcion=desc_raw,
            id_estado_accion=id_estado,
            fecha_compromiso=fecha_comp,
            articulo_relacionado_texto=None,
            nombre_responsable=seg.get("responsable_cargo"),   # el servicio lo confirma
        )
        try:
            if self._accion:
                self._acciones.actualizar(accion)
            else:
                self._acciones.registrar(accion)
            self._on_done()
        except (ValidacionError, AccesoNoAutorizadoError) as exc:
            mostrar_error(self, str(exc), "Error")
