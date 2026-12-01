"""
Pantalla Seguimiento de cumplimiento — v4 limpia.

Bug fixes:
  • _toggle_historial: antes usaba before=self._tarjeta que está dentro de self._sombra,
    causando que el marco historial se insertara fuera del orden visible.
    Ahora self._sombra se usa como referencia para before=.
  • _precargar en formularios: CampoTexto.insert() ahora limpia el placeholder primero.
"""
import tkinter as tk
from datetime import datetime
from ui.components.dialogs import (mostrar_error, mostrar_info, mostrar_ok,
    mostrar_alerta, confirmar, confirmar_eliminar)

from models.entities import SeguimientoCumplimiento
from repositories.catalogo_repository import CatalogoRepository
from services.auth_service import AccesoNoAutorizadoError
from services.cumplimiento_service import CumplimientoService
from services.norma_service import NormaService, ValidacionError
from ui.components.validators import validar_campo_al_guardar, validar_guardar
from ui.components.inputs import AreaTexto, CampoTexto, combobox_redondeado, date_entry_redondeado
from ui.components.tooltip import agregar_tooltip
from ui.theme import (BLANCO, FONDO_APP, FUENTE, GRIS_BORDE, GRIS_TEXTO, NEGRO_TEXTO,
                      PRIMARIO, PRIMARIO_CLARO, crear_badge, crear_boton_outline, vincular_hover)

_COLS = [
    ("fecha",       "Fecha",                  100),
    ("estado",      "Estado",                 115),
    ("responsable", "Responsable evaluador",  160),
    ("ejecutadas",  "Acciones ejecutadas",    260),
    ("mejora",      "Acciones de mejora",     260),
    ("opciones",    "Opciones",                70),
]

_GRIS_DESHABILITADO = "#F2F2F2"


class PantallaCumplimiento(tk.Frame):

    def __init__(self, master, norma_service: NormaService,
                 cumplimiento_service: CumplimientoService,
                 solo_lectura: bool = False):
        super().__init__(master, bg=FONDO_APP, padx=28, pady=22)
        self._normas = norma_service
        self._solo_lectura = solo_lectura
        self._cumplimiento = cumplimiento_service
        self._catalogo = CatalogoRepository()
        self._norma_actual = None
        self._historial_visible = False
        self._construir()
        self._cargar_normas()

    # ── construcción ──────────────────────────────────────────────────────────
    def _construir(self):
        # ── Scroll para toda la pantalla ────────────────────────────────────
        _outer = tk.Frame(self, bg=FONDO_APP)
        _outer.pack(fill="both", expand=True)
        _canvas = tk.Canvas(_outer, bg=FONDO_APP, highlightthickness=0)
        _bv = tk.Scrollbar(_outer, orient="vertical", command=_canvas.yview)
        _canvas.configure(yscrollcommand=_bv.set)
        _bv.pack(side="right", fill="y")
        _canvas.pack(side="left", fill="both", expand=True)
        _inner = tk.Frame(_canvas, bg=FONDO_APP, padx=28, pady=22)
        _win = _canvas.create_window((0, 0), window=_inner, anchor="nw")
        _inner.bind("<Configure>", lambda _e: _canvas.configure(
            scrollregion=_canvas.bbox("all")))
        _canvas.bind("<Configure>", lambda e: _canvas.itemconfig(_win, width=e.width))
        _canvas.bind("<MouseWheel>", lambda e: _canvas.yview_scroll(
            int(-1*(e.delta/120)), "units"))
        _canvas.bind("<Button-4>", lambda _e: _canvas.yview_scroll(-1, "units"))
        _canvas.bind("<Button-5>", lambda _e: _canvas.yview_scroll(1, "units"))
        # Usar _inner como contenedor en lugar de self
        self._c = _inner

        # Título + botón historial
        fila_titulo = tk.Frame(self._c, bg=FONDO_APP)
        fila_titulo.pack(fill="x", pady=(0, 6))

        bloque = tk.Frame(fila_titulo, bg=FONDO_APP)
        bloque.pack(side="left")
        tk.Frame(bloque, bg=PRIMARIO, width=5).pack(side="left", fill="y", padx=(0, 12))
        tk.Label(bloque, text="Seguimiento de cumplimiento",
                 font=(FUENTE, 16, "bold"), bg=FONDO_APP, fg=NEGRO_TEXTO).pack(side="left")

        # Botón "Ver historial" como tk.Label para poder cambiarle el texto
        self._btn_historial = tk.Label(
            fila_titulo, text="↻  Ver historial",
            bg=BLANCO, fg=NEGRO_TEXTO, font=(FUENTE, 9),
            padx=14, pady=7, cursor="hand2",
            highlightbackground=GRIS_BORDE, highlightthickness=1)
        self._btn_historial.pack(side="right")
        self._btn_historial.bind("<Button-1>", lambda _e: self._toggle_historial())
        vincular_hover(self._btn_historial, BLANCO, "#F0F0F0")

        # ── Filtros para buscar norma ─────────────────────────────────────────
        fila_filtros = tk.Frame(self._c, bg=FONDO_APP)
        fila_filtros.pack(fill="x", pady=(0, 6))

        tk.Label(fila_filtros, text="Tipo de norma:", bg=FONDO_APP,
                 fg=NEGRO_TEXTO, font=(FUENTE, 9)).pack(side="left", padx=(0, 6))
        self._tipos_norma = [("", "Todos")] + self._catalogo.tipos_norma()
        mc_tipo, self._combo_tipo_f = combobox_redondeado(
            fila_filtros, [t[1] for t in self._tipos_norma], ancho_caracteres=16)
        mc_tipo.pack(side="left", padx=(0, 12))

        tk.Label(fila_filtros, text="Año:", bg=FONDO_APP,
                 fg=NEGRO_TEXTO, font=(FUENTE, 9)).pack(side="left", padx=(0, 6))
        self._anios_opciones = ["Todos"] + self._obtener_anios()
        mc_anio, self._combo_anio_f = combobox_redondeado(
            fila_filtros, self._anios_opciones, ancho_caracteres=10)
        mc_anio.pack(side="left", padx=(0, 12))

        btn_buscar = crear_boton_outline(fila_filtros, "🔍  Buscar norma",
                                          comando=self._buscar_norma)
        btn_buscar.pack(side="left")

        # Resultado: norma encontrada (etiqueta + combo)
        self._lbl_norma_resultado = tk.Label(self._c, text="",
                                              bg=FONDO_APP, fg=GRIS_TEXTO, font=(FUENTE, 8))
        self._lbl_norma_resultado.pack(anchor="w", pady=(2, 0))

        fila_norma = tk.Frame(self._c, bg=FONDO_APP)
        fila_norma.pack(fill="x", pady=(0, 4))
        tk.Label(fila_norma, text="Norma encontrada:", bg=FONDO_APP,
                 fg=NEGRO_TEXTO, font=(FUENTE, 9)).pack(side="left", padx=(0, 8))
        self._normas_disp = []
        mc_n, self.combo_norma = combobox_redondeado(fila_norma, [], ancho_caracteres=58)
        mc_n.pack(side="left", fill="x", expand=True)
        self.combo_norma.bind("<<ComboboxSelected>>", lambda _e: self._seleccionar_norma())

        self._lbl_sub = tk.Label(self._c, text="Aplique los filtros y pulse Buscar norma.",
                                  bg=FONDO_APP, fg=GRIS_TEXTO, font=(FUENTE, 9))
        self._lbl_sub.pack(anchor="w", pady=(0, 4))

        # Marco historial — empieza NO empacado
        self._marco_historial = tk.Frame(self._c, bg=FONDO_APP)

        # Sombra del card (referencia para pack before=)
        self._sombra = tk.Frame(self._c, bg="#B8C8E8", padx=1, pady=1)
        self._sombra.pack(fill="x", padx=1)
        self._tarjeta = tk.Frame(self._sombra, bg=BLANCO,
                                  highlightbackground=GRIS_BORDE, highlightthickness=1)
        self._tarjeta.pack(fill="x")
        c = tk.Frame(self._tarjeta, bg=BLANCO, padx=22, pady=20)
        c.pack(fill="x")

        # Estado de cumplimiento
        fila_est = tk.Frame(c, bg=BLANCO)
        fila_est.pack(fill="x")
        izq = tk.Frame(fila_est, bg=BLANCO)
        izq.pack(side="left")
        tk.Label(izq, text="Estado de cumplimiento", bg=BLANCO, fg=NEGRO_TEXTO,
                 font=(FUENTE, 10, "bold")).pack(anchor="w")
        tk.Label(izq, text="Si cumple, registre las acciones ejecutadas; "
                           "si no cumple, registre las acciones de mejora.",
                 bg=BLANCO, fg=GRIS_TEXTO, font=(FUENTE, 8)).pack(anchor="w")
        self._estados = self._catalogo.estados_cumplimiento()
        mc2, self.combo_estado = combobox_redondeado(
            fila_est, [e[1] for e in self._estados], ancho_caracteres=18)
        mc2.pack(side="right")
        self.combo_estado.bind("<<ComboboxSelected>>",
                               lambda _e: self._actualizar_campos_por_estado())

        tk.Frame(c, bg=GRIS_BORDE, height=1).pack(fill="x", pady=14)

        # Responsable
        _fr = tk.Frame(c, bg=BLANCO)
        _fr.pack(anchor="w", pady=(0, 4))
        tk.Label(_fr, text="Responsable evaluador", bg=BLANCO, fg=NEGRO_TEXTO,
                  font=(FUENTE, 9)).pack(side="left")
        tk.Label(_fr, text=" *", bg=BLANCO, fg="#E53935",
                  font=(FUENTE, 9, "bold")).pack(side="left")
        self._ent_resp = CampoTexto(c, placeholder="Nombre del responsable evaluador", ancho=70, tipo_val="texto")
        self._ent_resp.pack(fill="x", pady=(0, 14))

        # Fecha
        tk.Label(c, text="Fecha de evaluación", bg=BLANCO, fg=NEGRO_TEXTO,
                 font=(FUENTE, 9)).pack(anchor="w", pady=(0, 4))
        mf, self.sel_fecha = date_entry_redondeado(c, ancho_caracteres=20)
        mf.pack(anchor="w", pady=(0, 14))

        # Acciones ejecutadas (Cumple / En Proceso)
        self._lbl_acciones, self._ast_acciones = self._etiqueta_obligatoria(
            c, "Acciones ejecutadas")
        self._txt_acciones = AreaTexto(
            c, placeholder="Describa las acciones ejecutadas para el cumplimiento...",
            ancho=70, alto_lineas=4, tipo_val="libre")
        self._txt_acciones.pack(fill="x", pady=(0, 14))

        # Acciones de mejora (solo No Cumple)
        self._lbl_mejora, self._ast_mejora = self._etiqueta_obligatoria(
            c, "Acciones de mejora")
        self._txt_mejora = AreaTexto(
            c, placeholder="Se habilita cuando el estado es 'No Cumple'.",
            ancho=70, alto_lineas=4, tipo_val="libre")
        self._txt_mejora.pack(fill="x", pady=(0, 6))
        tk.Label(c, text="Las acciones correctivas se registran sobre los seguimientos "
                         "'No Cumple', en el módulo Acciones correctivas.",
                 bg=BLANCO, fg=GRIS_TEXTO, font=(FUENTE, 8)).pack(anchor="w", pady=(0, 14))
        self._actualizar_campos_por_estado()

        tk.Frame(c, bg=GRIS_BORDE, height=1).pack(fill="x")
        pie = tk.Frame(c, bg=BLANCO)
        pie.pack(anchor="e", pady=(12, 0))
        if not getattr(self, "_solo_lectura", False):
            crear_boton_outline(pie, "💾  Guardar seguimiento",
                            comando=self._guardar,
                            color_borde=PRIMARIO, color_texto=PRIMARIO).pack()

    # ── campos según estado ────────────────────────────────────────────────────
    @staticmethod
    def _etiqueta_obligatoria(padre, texto):
        fila = tk.Frame(padre, bg=BLANCO)
        fila.pack(anchor="w", pady=(0, 4))
        lbl = tk.Label(fila, text=texto, bg=BLANCO, fg=NEGRO_TEXTO, font=(FUENTE, 9))
        lbl.pack(side="left")
        ast = tk.Label(fila, text=" *", bg=BLANCO, fg="#E53935", font=(FUENTE, 9, "bold"))
        ast.pack(side="left")
        return lbl, ast

    def _estado_seleccionado(self) -> str:
        idx = self.combo_estado.current()
        return self._estados[idx][1] if 0 <= idx < len(self._estados) else ""

    @staticmethod
    def _habilitar_area(area, etiqueta, asterisco, habilitar: bool,
                        ph_activo: str, ph_inactivo: str):
        if habilitar:
            area.configure(state="normal", bg=BLANCO, cursor="xterm")
            if area._ph_activo:                 # cambiar el texto guía
                area._ph = ph_activo
                area._mostrar_ph()
            area._ph = ph_activo
            etiqueta.configure(fg=NEGRO_TEXTO)
            asterisco.configure(text=" *")
        else:
            area.configure(state="normal")
            area.delete("1.0", "end")
            area._ph = ph_inactivo
            area._mostrar_ph()
            area.configure(state="disabled", bg=_GRIS_DESHABILITADO, cursor="arrow",
                           highlightbackground="#CDD5E0", highlightthickness=1)
            etiqueta.configure(fg=GRIS_TEXTO)
            asterisco.configure(text="")

    def _actualizar_campos_por_estado(self):
        """Cumple / En Proceso → 'Acciones ejecutadas'.
        No Cumple → se habilita 'Acciones de mejora'."""
        no_cumple = self._estado_seleccionado() == "No Cumple"
        self._habilitar_area(self._txt_acciones, self._lbl_acciones,
                             self._ast_acciones, not no_cumple,
                             "Describa las acciones ejecutadas para el cumplimiento...",
                             "No aplica cuando el estado es 'No Cumple'.")
        self._habilitar_area(self._txt_mejora, self._lbl_mejora,
                             self._ast_mejora, no_cumple,
                             "Describa las acciones de mejora a implementar...",
                             "Se habilita cuando el estado es 'No Cumple'.")

    # ── datos ─────────────────────────────────────────────────────────────────
    def _obtener_anios(self) -> list[str]:
        """Lista de años distintos de las normas registradas, descendente."""
        try:
            todas = self._normas.buscar()
            return sorted(set(str(n.anio) for n in todas), reverse=True)
        except Exception:
            return []

    def _cargar_normas(self):
        """Llamado al iniciar: no carga nada, espera que el usuario busque."""
        self.combo_norma["values"] = []
        self._normas_disp = []
        self._lbl_norma_resultado.config(text="")

    def _buscar_norma(self):
        """Aplica los filtros Tipo y Año y carga las normas en el combo."""
        id_tipo = self._tipos_norma[self._combo_tipo_f.current()][0] or None
        anio_sel = self._combo_anio_f.get()
        anio_f = None if anio_sel == "Todos" else anio_sel

        todas = self._normas.buscar(id_tipo_norma=id_tipo)
        if anio_f:
            todas = [n for n in todas if str(n.anio) == anio_f]

        self._normas_disp = todas
        etiquetas = [
            f"{n.nombre_tipo_norma} {n.numero}/{n.anio} — {(n.descripcion or n.titulo)[:60]}"
            for n in todas
        ]
        self.combo_norma["values"] = etiquetas

        if not todas:
            self._lbl_norma_resultado.config(
                text="No se encontraron normas con esos filtros.",
                fg="#C0392B")
            self._lbl_sub.config(text="")
            self._norma_actual = None
            return

        self._lbl_norma_resultado.config(
            text=f"{len(todas)} norma(s) encontrada(s). Seleccione una del combo.",
            fg="#1B6B3A")
        self.combo_norma.current(0)
        self._seleccionar_norma()

    def _seleccionar_norma(self):
        idx = self.combo_norma.current()
        if idx < 0:
            return
        self._norma_actual = self._normas_disp[idx]
        ultimo = self._cumplimiento.obtener_ultimo(self._norma_actual.id_norma)
        self._lbl_sub.config(
            text=f"{self._norma_actual.nombre_tipo_norma} {self._norma_actual.numero} "
                 f"de {self._norma_actual.anio}  ·  "
                 f"Última evaluación: {ultimo.fecha_evaluacion if ultimo else 'Sin evaluar'}")
        self._limpiar_form()
        if self._historial_visible:
            self._renderizar_historial()

    def _limpiar_form(self):
        self._ent_resp.delete(0, "end")
        self._ent_resp._al_salir()
        for area in (self._txt_acciones, self._txt_mejora):
            area.configure(state="normal")
            area.delete("1.0", "end")
            area._al_salir()
        self.sel_fecha.set_date(datetime.now().date())
        if self._estados:
            self.combo_estado.current(0)
        self._actualizar_campos_por_estado()

    # ── guardar ───────────────────────────────────────────────────────────────
    def _guardar(self):
        if not self._norma_actual:
            mostrar_info(self,
                "Seleccione una norma usando los filtros y pulse Buscar.",
                "Norma no seleccionada")
            return

        # ── Responsable evaluador: OBLIGATORIO ───────────────────────────────────
        resp_val = self._ent_resp.get().strip()
        if not resp_val or getattr(self._ent_resp, "_ph_activo", False):
            try:
                self._ent_resp.configure(highlightbackground="#E53935", highlightthickness=2)
            except Exception:
                pass
            mostrar_error(self,
                "No es posible guardar. El campo 'Responsable evaluador' es obligatorio.",
                "Campo requerido")
            return
        ok, msg = validar_campo_al_guardar(resp_val, "texto", "Responsable evaluador")
        if not ok:
            try:
                self._ent_resp.configure(highlightbackground="#E53935", highlightthickness=2)
            except Exception:
                pass
            mostrar_error(self, msg, "Campo inválido")
            return
        try:
            self._ent_resp.configure(highlightbackground="#CDD5E0", highlightthickness=1)
        except Exception:
            pass

        # —— Acciones ejecutadas (Cumple/En Proceso) o de mejora (No Cumple): OBLIGATORIO
        estado_nombre = self._estado_seleccionado()
        no_cumple = estado_nombre == "No Cumple"
        area = self._txt_mejora if no_cumple else self._txt_acciones
        nombre_campo = "Acciones de mejora" if no_cumple else "Acciones ejecutadas"
        texto_val = area.get("1.0", "end").strip()
        if not texto_val:
            try:
                area.configure(highlightbackground="#E53935", highlightthickness=2)
            except Exception:
                pass
            mostrar_error(self,
                f"No es posible guardar. El campo '{nombre_campo}' es obligatorio.",
                "Campo requerido")
            return
        ok, msg = validar_campo_al_guardar(texto_val, "desc", nombre_campo)
        if not ok:
            try:
                area.configure(highlightbackground="#E53935", highlightthickness=2)
            except Exception:
                pass
            mostrar_error(self, msg, "Campo inválido")
            return
        try:
            area.configure(highlightbackground="#CDD5E0", highlightthickness=1)
        except Exception:
            pass

        # Fechas futuras permitidas
        id_estado = self._estados[self.combo_estado.current()][0]
        seg = SeguimientoCumplimiento(
            id_seguimiento=None,
            id_norma=self._norma_actual.id_norma,
            id_estado_cumplimiento=id_estado,
            fecha_evaluacion=self.sel_fecha.get_date(),
            id_usuario_registro=None,
            nombre_responsable=self._ent_resp.get().strip() or None,
            acciones_realizadas=None if no_cumple else texto_val,
            acciones_mejora=texto_val if no_cumple else None,
            nombre_estado_cumplimiento=estado_nombre,
        )
        try:
            self._cumplimiento.registrar_seguimiento(seg)
            if no_cumple:
                mostrar_ok(self, "Seguimiento registrado correctamente.\n\n"
                                 "Ya puede registrar la acción correctiva para este "
                                 "seguimiento en el módulo 'Acciones correctivas'.")
            else:
                mostrar_ok(self, "Seguimiento registrado correctamente.")
            self._limpiar_form()
            self._seleccionar_norma()
        except (ValidacionError, AccesoNoAutorizadoError) as exc:
            mostrar_error(self, str(exc), "Error")

    def _eliminar_seguimiento(self, id_seg: int):
        if not confirmar(self, "¿Eliminar este registro de seguimiento?", "Confirmar"):
            return
        try:
            self._cumplimiento.eliminar_seguimiento(id_seg)
            if self._historial_visible:
                self._renderizar_historial()
            self._seleccionar_norma()
        except (ValidacionError, AccesoNoAutorizadoError) as exc:
            mostrar_error(self, str(exc), "Error")

    # ── toggle historial ───────────────────────────────────────────────────────
    def _toggle_historial(self):
        self._historial_visible = not self._historial_visible
        if self._historial_visible:
            self._btn_historial.config(text="▲  Ocultar historial")
            # FIX: usar self._sombra como referencia (el _tarjeta está dentro de _sombra)
            self._marco_historial.pack(fill="x", pady=(0, 10), before=self._sombra)
            self._renderizar_historial()
        else:
            self._btn_historial.config(text="↻  Ver historial")
            self._marco_historial.pack_forget()
            for w in self._marco_historial.winfo_children():
                w.destroy()

    def _renderizar_historial(self):
        for w in self._marco_historial.winfo_children():
            w.destroy()

        if not self._norma_actual:
            tk.Label(self._marco_historial,
                     text="Seleccione una norma para ver el historial.",
                     bg=FONDO_APP, fg=GRIS_TEXTO, font=(FUENTE, 9)).pack(anchor="w")
            return

        try:
            registros = self._cumplimiento.historial(self._norma_actual.id_norma)
        except Exception as exc:
            tk.Label(self._marco_historial,
                     text=f"Error al cargar historial: {exc}",
                     bg=FONDO_APP, fg="#C0392B", font=(FUENTE, 9)).pack(anchor="w")
            return

        # Cabecera
        cab = tk.Frame(self._marco_historial, bg=FONDO_APP)
        cab.pack(fill="x", pady=(0, 6))
        tk.Label(cab, text=f"Historial — {len(registros)} registro(s)",
                 bg=FONDO_APP, fg=NEGRO_TEXTO, font=(FUENTE, 10, "bold")).pack(side="left")

        if not registros:
            tk.Label(self._marco_historial, text="Sin registros de seguimiento.",
                     bg=FONDO_APP, fg=GRIS_TEXTO, font=(FUENTE, 9)).pack(anchor="w", pady=8)
            return

        # Tabla con scroll
        cont = tk.Frame(self._marco_historial, bg=FONDO_APP)
        cont.pack(fill="x")
        canvas = tk.Canvas(cont, bg=BLANCO, highlightthickness=0, height=min(260, len(registros)*52+40))
        bh = tk.Scrollbar(cont, orient="horizontal", command=canvas.xview)
        bv = tk.Scrollbar(cont, orient="vertical", command=canvas.yview)
        canvas.configure(xscrollcommand=bh.set, yscrollcommand=bv.set)
        bv.pack(side="right", fill="y")
        bh.pack(side="bottom", fill="x")
        canvas.pack(side="left", fill="both", expand=True)

        tabla = tk.Frame(canvas, bg=BLANCO, highlightbackground=GRIS_BORDE, highlightthickness=1)
        win = canvas.create_window((0, 0), window=tabla, anchor="nw")
        tabla.bind("<Configure>", lambda _e: canvas.configure(scrollregion=canvas.bbox("all")))

        # Anchos de columna
        anchos = [a for _, _, a in _COLS]
        titulos = [t for _, t, _ in _COLS]
        ncol = len(_COLS)
        for idx, a in enumerate(anchos):
            tabla.columnconfigure(idx, minsize=a)

        # Encabezado
        for col, (titulo, ancho) in enumerate(zip(titulos, anchos)):
            tk.Label(tabla, text=titulo, bg="#EEF2FC", fg=GRIS_TEXTO,
                     font=(FUENTE, 8, "bold"), anchor="w", width=ancho//7).grid(
                row=0, column=col, sticky="we", padx=6, pady=7)
        tk.Frame(tabla, bg=GRIS_BORDE, height=1).grid(
            row=1, column=0, columnspan=ncol, sticky="we")

        for k, reg in enumerate(registros):
            i = 2 + 2 * k                      # fila de datos; i+1 = separador
            bg = BLANCO if k % 2 == 0 else "#F8F9FC"
            tk.Label(tabla, text=str(reg.fecha_evaluacion),
                     bg=bg, fg=NEGRO_TEXTO, font=(FUENTE, 8), anchor="w").grid(
                row=i, column=0, sticky="we", padx=6, pady=6)
            f_est = tk.Frame(tabla, bg=bg)
            f_est.grid(row=i, column=1, sticky="w", padx=6, pady=6)
            crear_badge(f_est, reg.nombre_estado_cumplimiento or "—").pack(anchor="w")
            tk.Label(tabla, text=reg.nombre_responsable or "—",
                     bg=bg, fg=NEGRO_TEXTO, font=(FUENTE, 8), anchor="w").grid(
                row=i, column=2, sticky="we", padx=6, pady=6)
            for col, texto in ((3, reg.acciones_realizadas), (4, reg.acciones_mejora)):
                tk.Label(tabla, text=texto or "—",
                         bg=bg, fg=NEGRO_TEXTO, font=(FUENTE, 8), anchor="nw",
                         wraplength=anchos[col] - 12, justify="left").grid(
                    row=i, column=col, sticky="nwe", padx=6, pady=6)
            f_del = tk.Frame(tabla, bg=bg)
            f_del.grid(row=i, column=5, sticky="w", padx=4, pady=4)
            btn_del = tk.Label(f_del, text="🗑", bg=bg, fg="#C0392B",
                               font=(FUENTE, 10), cursor="hand2")
            if not getattr(self, "_solo_lectura", False):
                btn_del.pack()
                btn_del.bind("<Button-1>",
                         lambda _e, sid=reg.id_seguimiento: self._eliminar_seguimiento(sid))
            agregar_tooltip(btn_del, "Eliminar este registro")
            vincular_hover(btn_del, bg, "#FBEAE8")
            tk.Frame(tabla, bg="#E8EDF8", height=1).grid(
                row=i+1, column=0, columnspan=ncol, sticky="we")

        tabla.update_idletasks()
        canvas.configure(scrollregion=canvas.bbox("all"))
