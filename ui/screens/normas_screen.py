"""
Pantalla "Normas legales" — validaciones completas al guardar.
"""
import os
import tkinter as tk
from tkinter import filedialog

from ui.components.dialogs import (mostrar_error, mostrar_info, mostrar_ok,
    mostrar_alerta, confirmar, confirmar_eliminar)
from ui.components.validators import (CampoValidado, validar_numero_norma,
    validar_anio, validar_campo_al_guardar, validar_guardar, COLOR_ERR, COLOR_OK)

from models.entities import Norma
from repositories.catalogo_repository import CatalogoRepository
from services.auth_service import AccesoNoAutorizadoError
from services.norma_service import NormaService, ValidacionError
from ui.components.inputs import AreaTexto, CampoTexto, combobox_redondeado
from ui.components.tooltip import agregar_tooltip
from ui.theme import (BLANCO, FONDO_APP, FUENTE, GRIS_BORDE, GRIS_TEXTO, NEGRO_TEXTO,
                       PRIMARIO, PRIMARIO_CLARO, PRIMARIO_OSCURO,
                       crear_badge, crear_boton_outline, vincular_hover)

_GRIS_TABLA = "#EEF2FC"
_GRIS_FILA_ALTERNA = "#F5F8FF"

_COLUMNAS_TABLA = [
    ("norma",        "Norma",         170),
    ("tipo",         "Tipo",           95),
    ("numero",       "Número / Año",  110),
    ("entidad",      "Entidad",       200),
    ("cumplimiento", "Cumplimiento",  120),
    ("ver",          "Ver detalle",    80),
    ("opciones",     "Opciones",       85),
]


class PantallaNormas(tk.Frame):

    def __init__(self, master, norma_service: NormaService,
                 articulo_service=None, solo_lectura: bool = False):
        super().__init__(master, bg=FONDO_APP)
        self._normas   = norma_service
        self._catalogo = CatalogoRepository()
        self._solo_lectura = solo_lectura
        self._vista_actual = None
        self._mostrar_lista()

    def _limpiar(self):
        if self._vista_actual:
            self._vista_actual.destroy()
        self._vista_actual = None

    def _mostrar_lista(self):
        self._limpiar()
        v = _VistaListaNormas(self, self._normas, self._catalogo,
                               on_nueva=self._abrir_nueva, on_editar=self._abrir_editar,
                               solo_lectura=self._solo_lectura)
        v.pack(fill="both", expand=True)
        self._vista_actual = v

    def _abrir_nueva(self):
        self._limpiar()
        v = _VistaFormularioNorma(self, self._normas, self._catalogo,
                                    norma=None, on_done=self._mostrar_lista)
        v.pack(fill="both", expand=True)
        self._vista_actual = v

    def _abrir_editar(self, norma: Norma):
        try:
            completa = self._normas.obtener_por_id(norma.id_norma)
        except Exception as exc:
            mostrar_error(self, str(exc), "Error al cargar norma")
            return
        if completa is None:
            mostrar_error(self, "No se encontró la norma seleccionada.", "Error")
            return
        self._limpiar()
        v = _VistaFormularioNorma(self, self._normas, self._catalogo,
                                    norma=completa, on_done=self._mostrar_lista)
        v.pack(fill="both", expand=True)
        self._vista_actual = v


# ── Lista ─────────────────────────────────────────────────────────────────────
class _VistaListaNormas(tk.Frame):

    def __init__(self, master, norma_service, catalogo, on_nueva, on_editar,
                 solo_lectura=False):
        super().__init__(master, bg=FONDO_APP, padx=28, pady=22)
        self._normas    = norma_service
        self._catalogo  = catalogo
        self._on_nueva  = on_nueva
        self._on_editar = on_editar
        self._solo_lectura = solo_lectura
        self._construir()
        self._cargar()

    def _construir(self):
        enc = tk.Frame(self, bg=FONDO_APP)
        enc.pack(fill="x", pady=(0, 6))
        bloque = tk.Frame(enc, bg=FONDO_APP)
        bloque.pack(side="left")
        tk.Frame(bloque, bg=PRIMARIO, width=5).pack(side="left", fill="y", padx=(0, 12))
        tk.Label(bloque, text="Normas legales", font=(FUENTE, 16, "bold"),
                  bg=FONDO_APP, fg=NEGRO_TEXTO).pack(side="left")
        if not getattr(self, "_solo_lectura", False):
            boton_nueva = crear_boton_outline(enc, "+  Nueva norma", comando=self._on_nueva)
            boton_nueva.pack(side="right")

        self._boton_matriz = tk.Label(enc, text="📊  Matriz completa",
                                       bg=BLANCO, fg=NEGRO_TEXTO, font=(FUENTE, 9),
                                       padx=14, pady=7, cursor="hand2",
                                       highlightbackground=GRIS_BORDE, highlightthickness=1)
        self._boton_matriz.pack(side="right", padx=(0, 8))
        self._boton_matriz.bind("<Button-1>", lambda _e: self._toggle_matriz())
        self._modo_matriz = False
        self._matriz_filtros_ok = False  # flag para no duplicar filtros

        self._lbl_descripcion = tk.Label(
            self, text="Consulte, registre y gestione el cumplimiento de la normativa SG-SST.",
            bg=FONDO_APP, fg=GRIS_TEXTO, font=(FUENTE, 9))
        self._lbl_descripcion.pack(anchor="w", pady=(0, 16))

        self._barra_lista = tk.Frame(self, bg=FONDO_APP)
        self._barra_lista.pack(fill="x", pady=(0, 12))
        barra = self._barra_lista  # alias para el código siguiente
        self._busqueda = CampoTexto(barra, placeholder="Buscar por número o título…",
                                      ancho=30, tipo_val="alfanum")
        self._busqueda.pack(side="left", padx=(0, 8))
        self._busqueda.bind("<Return>", lambda _e: self._cargar())

        self._tipos = [("", "Todos los tipos")] + self._catalogo.tipos_norma()
        mc_tipo, self._combo_tipo = combobox_redondeado(
            barra, [t[1] for t in self._tipos], ancho_caracteres=15)
        mc_tipo.pack(side="left", padx=(0, 8))

        self._estados_c = [("", "Todos los estados")] + self._catalogo.estados_cumplimiento()
        mc_est, self._combo_est = combobox_redondeado(
            barra, [e[1] for e in self._estados_c], ancho_caracteres=16)
        mc_est.pack(side="left", padx=(0, 8))

        crear_boton_outline(barra, "🔍  Filtrar", comando=self._cargar,
                             font_size=12).pack(side="left")

        self._lbl_resultado = tk.Label(self, text="", bg=FONDO_APP, fg=GRIS_TEXTO,
                                        font=(FUENTE, 8))
        self._lbl_resultado.pack(anchor="w", pady=(0, 6))

        cont = tk.Frame(self, bg=FONDO_APP)
        cont.pack(fill="both", expand=True)
        self._canvas = tk.Canvas(cont, bg=FONDO_APP, highlightthickness=0)
        bv = tk.Scrollbar(cont, orient="vertical",   command=self._canvas.yview)
        bh = tk.Scrollbar(cont, orient="horizontal", command=self._canvas.xview)
        self._canvas.configure(yscrollcommand=bv.set, xscrollcommand=bh.set)
        bv.pack(side="right",  fill="y")
        bh.pack(side="bottom", fill="x")
        self._canvas.pack(side="left", fill="both", expand=True)
        self._lista = tk.Frame(self._canvas, bg=FONDO_APP)
        self._win_id = self._canvas.create_window((0, 0), window=self._lista, anchor="nw")
        self._lista.bind("<Configure>",
                          lambda _e: self._canvas.configure(
                              scrollregion=self._canvas.bbox("all")))
        def _resize(e):
            if not self._modo_matriz:
                self._canvas.itemconfig(self._win_id, width=e.width)
        self._canvas.bind("<Configure>", _resize)
        self._canvas.bind("<MouseWheel>",
                               lambda e: self._canvas.yview_scroll(
                                   int(-1*(e.delta/120)), "units"))

    def _cargar(self):
        # Resetear flag de filtros: al volver al listado se destruyen todos
        # los widgets de _lista, incluyendo la barra de filtros de la matriz
        self._matriz_filtros_ok = False
        for w in self._lista.winfo_children():
            w.destroy()
        texto    = self._busqueda.get().strip() or None
        id_tipo  = self._tipos[self._combo_tipo.current()][0] or None
        id_est_c = self._estados_c[self._combo_est.current()][0] or None
        normas   = self._normas.buscar(texto=texto, id_estado_cumplimiento=id_est_c,
                                       id_tipo_norma=id_tipo)
        total    = self._normas.contar_total()
        self._lbl_resultado.config(text=f"Mostrando {len(normas)} de {total} normas")

        if not normas:
            tk.Label(self._lista, text="No se encontraron normas con los filtros aplicados.",
                      bg=FONDO_APP, fg=GRIS_TEXTO, font=(FUENTE, 9)).pack(pady=24)
            return

        tabla = tk.Frame(self._lista, bg=BLANCO,
                          highlightbackground=GRIS_BORDE, highlightthickness=1)
        tabla.pack(fill="x", padx=2, pady=2)
        for idx, (_, _, ancho) in enumerate(_COLUMNAS_TABLA):
            tabla.columnconfigure(idx, minsize=ancho)
        for col, (_, titulo, _) in enumerate(_COLUMNAS_TABLA):
            tk.Label(tabla, text=titulo, bg=_GRIS_TABLA, fg=GRIS_TEXTO,
                      font=(FUENTE, 8, "bold"), anchor="w").grid(
                row=0, column=col, sticky="we", padx=6, pady=8)
        tk.Frame(tabla, bg=GRIS_BORDE, height=1).grid(
            row=1, column=0, columnspan=len(_COLUMNAS_TABLA), sticky="we")
        for k, norma in enumerate(normas):
            fi = 2 + 2 * k                     # fila de datos; fi+1 = separador
            self._fila(tabla, fi, norma, alterna=k % 2 == 1)
            tk.Frame(tabla, bg="#EBEBEA", height=1).grid(
                row=fi+1, column=0, columnspan=len(_COLUMNAS_TABLA), sticky="we")

    def _fila(self, tabla, fi, norma: Norma, alterna: bool = False):
        bg = _GRIS_FILA_ALTERNA if alterna else BLANCO
        tk.Label(tabla, text=f"{norma.nombre_tipo_norma} {norma.numero}/{norma.anio}",
                 bg=bg, fg=PRIMARIO, font=(FUENTE, 9, "bold"), anchor="w").grid(
            row=fi, column=0, sticky="we", padx=6, pady=7)
        tk.Label(tabla, text=norma.nombre_tipo_norma or "", bg=bg, fg=NEGRO_TEXTO,
                 font=(FUENTE, 9), anchor="w").grid(row=fi, column=1, sticky="we", padx=6, pady=7)
        tk.Label(tabla, text=f"{norma.numero}/{norma.anio}", bg=bg, fg=NEGRO_TEXTO,
                 font=(FUENTE, 9), anchor="w").grid(row=fi, column=2, sticky="we", padx=6, pady=7)
        tk.Label(tabla, text=(norma.nombre_entidad_emisora or "")[:28], bg=bg, fg=NEGRO_TEXTO,
                 font=(FUENTE, 9), anchor="w").grid(row=fi, column=3, sticky="we", padx=6, pady=7)
        mc = tk.Frame(tabla, bg=bg)
        mc.grid(row=fi, column=4, sticky="w", padx=6, pady=7)
        crear_badge(mc, norma.ultimo_estado_cumplimiento or "Sin evaluar").pack()
        # Col 5: Ver detalle
        mver = tk.Frame(tabla, bg=bg)
        mver.grid(row=fi, column=5, sticky="w", padx=4, pady=4)
        bver = tk.Label(mver, text="📋", bg=bg, fg=PRIMARIO,
                         font=("Segoe UI Emoji", 12), padx=4, cursor="hand2")
        bver.pack()
        bver.bind("<Button-1>", lambda _e, n=norma: VentanaDetalleNorma(self, n))
        agregar_tooltip(bver, "Ver detalle completo de esta norma")
        vincular_hover(bver, bg, PRIMARIO_CLARO)

        # Col 6: Editar + Eliminar (solo visibles para Responsable)
        ma = tk.Frame(tabla, bg=bg)
        ma.grid(row=fi, column=6, sticky="w", padx=4, pady=4)
        if not getattr(self, '_solo_lectura', False):
            if not getattr(self, '_solo_lectura', False):
                bed = tk.Label(ma, text="✏️", bg=bg, fg=PRIMARIO,
                                font=("Segoe UI Emoji", 12), padx=4, cursor="hand2")
                bed.pack(side="left", padx=2)
                bed.bind("<Button-1>", lambda _e, n=norma: self._on_editar(n))
                agregar_tooltip(bed, "Editar esta norma")
                vincular_hover(bed, bg, PRIMARIO_CLARO)
                bel = tk.Label(ma, text="🗑", bg=bg, fg="#C0392B",
                                font=("Segoe UI Emoji", 12), padx=4, cursor="hand2")
                bel.pack(side="left", padx=2)
                bel.bind("<Button-1>", lambda _e, n=norma: self._eliminar(n))
                agregar_tooltip(bel, "Eliminar esta norma")
                vincular_hover(bel, bg, "#FDECEA")

    def _eliminar(self, norma: Norma):
        from db.connection import get_cursor
        try:
            with get_cursor() as cur:
                cur.execute("SELECT COUNT(*) AS c FROM accion_correctiva WHERE id_norma=%s",
                            (norma.id_norma,))
                n_acc = cur.fetchone()["c"]
                cur.execute("SELECT COUNT(*) AS c FROM seguimiento_cumplimiento WHERE id_norma=%s",
                            (norma.id_norma,))
                n_seg = cur.fetchone()["c"]
        except Exception as exc:
            mostrar_error(self, f"Error al consultar registros: {exc}", "Error")
            return
        if n_acc > 0:
            mostrar_error(self,
                f"La norma tiene {n_acc} acción(es) correctiva(s) asociada(s).\n"
                "Elimine primero las acciones correctivas.", "No se puede eliminar")
            return
        detalle = [f"• {n_seg} registro(s) de seguimiento"] if n_seg else ["• Sin registros asociados."]
        nombre_norma = f"{norma.nombre_tipo_norma} {norma.numero} de {norma.anio}"
        if not confirmar_eliminar(self, nombre_norma, "\n".join(detalle)):
            return
        try:
            self._normas.eliminar(norma.id_norma)
            self._cargar()
        except (AccesoNoAutorizadoError, ValidacionError) as exc:
            mostrar_error(self, str(exc), "Error")

    def _toggle_matriz(self):
        self._modo_matriz = not self._modo_matriz
        if self._modo_matriz:
            self._boton_matriz.config(text="◀  Volver a consulta")
            # Ocultar la barra de filtros general del listado
            self._barra_lista.pack_forget()
            self._lbl_resultado.pack_forget()
            self._cargar_matriz()
        else:
            self._boton_matriz.config(text="📊  Matriz completa")
            # Restaurar barra de búsqueda general y etiqueta de resultado
            try:
                # Restaurar barra INMEDIATAMENTE después de la descripción (posición correcta)
                self._barra_lista.pack(fill="x", pady=(0, 12),
                                       after=self._lbl_descripcion)
            except Exception:
                try:
                    self._barra_lista.pack(fill="x", pady=(0, 12))
                except Exception:
                    pass
            try:
                self._lbl_resultado.pack(anchor="w", pady=(0, 6),
                                         after=self._barra_lista)
            except Exception:
                try:
                    self._lbl_resultado.pack(anchor="w", pady=(0, 6))
                except Exception:
                    pass
            # Resetear flag para que al volver a entrar a matriz reconstruya los filtros
            self._matriz_filtros_ok = False
            self._cargar()

    def _cargar_matriz(self):
        """Construye la barra de filtros UNA sola vez; solo recrea el frame de resultados."""
        # Si el frame de resultados existe, borrarlo (se recrea abajo)
        if hasattr(self, "_frame_resultados_m"):
            try:
                self._frame_resultados_m.destroy()
            except Exception:
                pass

        # Construir la barra de filtros solo si no existe aún
        # Si el flag indica que ya existen, verificar que el widget realmente existe
        _filtros_vivos = (getattr(self, "_matriz_filtros_ok", False)
                          and hasattr(self, "_bf_matriz")
                          and self._bf_matriz.winfo_exists())
        if not _filtros_vivos:
            # Limpiar el flag para forzar reconstrucción
            self._matriz_filtros_ok = False
        if not self._matriz_filtros_ok:
            # Limpiar todo antes de construir por primera vez
            for w in self._lista.winfo_children():
                w.destroy()

            self._bf_matriz = tk.Frame(self._lista, bg=FONDO_APP)
            self._bf_matriz.pack(fill="x", pady=(0, 8))
            tk.Label(self._bf_matriz, text="Filtrar:", bg=FONDO_APP, fg=GRIS_TEXTO,
                     font=(FUENTE, 8, "bold")).pack(side="left", padx=(0, 8))

            self._tipos_m = [("", "— Tipo —")] + self._catalogo.tipos_norma()
            mc_t, self._mf_tipo = combobox_redondeado(
                self._bf_matriz, [t[1] for t in self._tipos_m], ancho_caracteres=12)
            mc_t.pack(side="left", padx=(0, 6))

            self._mf_anio = CampoTexto(self._bf_matriz, placeholder="Año", ancho=6, tipo_val="numero")
            self._mf_anio.pack(side="left", padx=(0, 6))

            self._mf_num = CampoTexto(self._bf_matriz, placeholder="Número", ancho=10, tipo_val="alfanum")
            self._mf_num.pack(side="left", padx=(0, 6))

            self._mf_ent = CampoTexto(self._bf_matriz, placeholder="Entidad", ancho=14, tipo_val="texto")
            self._mf_ent.pack(side="left", padx=(0, 6))

            self._estados_m = [("", "— Cumplimiento —")] + self._catalogo.estados_cumplimiento()
            mc_e, self._mf_cum = combobox_redondeado(
                self._bf_matriz, [e[1] for e in self._estados_m], ancho_caracteres=14)
            mc_e.pack(side="left", padx=(0, 8))

            btn_f = tk.Label(self._bf_matriz, text="🔍 Filtrar", bg=PRIMARIO, fg=BLANCO,
                              font=(FUENTE, 8, "bold"), padx=10, pady=5, cursor="hand2")
            btn_f.pack(side="left", padx=(0, 4))
            btn_f.bind("<Button-1>", lambda _e: self._aplicar_filtros_matriz())
            btn_f.bind("<Enter>", lambda _e: btn_f.configure(bg="#1A3A6A"))
            btn_f.bind("<Leave>", lambda _e: btn_f.configure(bg=PRIMARIO))

            btn_l = tk.Label(self._bf_matriz, text="✕ Limpiar", bg="#E5E7EB", fg=NEGRO_TEXTO,
                              font=(FUENTE, 8), padx=10, pady=5, cursor="hand2")
            btn_l.pack(side="left")
            btn_l.bind("<Button-1>", lambda _e: self._limpiar_filtros_matriz())

            self._lbl_err_m = tk.Label(self._lista, text="", bg=FONDO_APP,
                                        fg="#C0392B", font=(FUENTE, 8))
            self._lbl_err_m.pack(anchor="w", pady=(0, 4))
            self._matriz_filtros_ok = True

        # Frame de resultados — se recrea cada vez que se entra a la matriz
        self._frame_resultados_m = tk.Frame(self._lista, bg=FONDO_APP)
        self._frame_resultados_m.pack(fill="both", expand=True)

        # Cargar datos
        self._lbl_resultado.config(text="Cargando matriz completa…")
        try:
            self._todas_filas_m = self._normas.matriz_expandida()
        except Exception as exc:
            tk.Label(self._frame_resultados_m, text=f"Error: {exc}", bg=FONDO_APP,
                     fg="#C0392B", font=(FUENTE, 9)).pack(pady=20)
            return
        self._renderizar_tabla_matriz(self._todas_filas_m)


    def _aplicar_filtros_matriz(self):
        from ui.components.validators import validar_guardar
        self._lbl_err_m.config(text="")

        anio_v = self._mf_anio.get().strip()
        if anio_v:
            errs = validar_guardar([(anio_v, "numero", "Año del filtro", False)])
            if errs:
                self._lbl_err_m.config(text=errs[0])
                return

        # Tipo: comparar contra el campo "tipo" (nombre del tipo, no el ID)
        tipo_idx = self._mf_tipo.current()
        tipo_nombre = self._tipos_m[tipo_idx][1] if tipo_idx > 0 else None
        if tipo_nombre and "—" in tipo_nombre:
            tipo_nombre = None

        anio_f = int(anio_v) if anio_v else None
        num_f  = self._mf_num.get().strip().lower() or None
        ent_f  = self._mf_ent.get().strip().lower() or None

        # Cumplimiento: comparar contra el campo "cumplimiento" (nombre del estado)
        cum_idx = self._mf_cum.current()
        cum_f   = self._estados_m[cum_idx][1] if cum_idx > 0 else None
        if cum_f and "—" in cum_f:
            cum_f = None

        filas = list(self._todas_filas_m)
        if tipo_nombre:
            filas = [f for f in filas
                     if str(f.get("tipo", "")).strip().lower() == tipo_nombre.strip().lower()]
        if anio_f:
            filas = [f for f in filas if f.get("anio") == anio_f]
        if num_f:
            filas = [f for f in filas if num_f in str(f.get("numero", "")).lower()]
        if ent_f:
            filas = [f for f in filas if ent_f in str(f.get("entidad_emisora", "")).lower()]
        if cum_f:
            filas = [f for f in filas
                     if str(f.get("cumplimiento", "")).strip().lower() == cum_f.strip().lower()]

        self._renderizar_tabla_matriz(filas)

    def _limpiar_filtros_matriz(self):
        """Limpia los valores de los filtros y restaura la tabla completa. NO recrea la barra."""
        self._mf_tipo.current(0)
        self._mf_anio.delete(0, "end"); self._mf_anio._al_salir()
        self._mf_num.delete(0, "end");  self._mf_num._al_salir()
        self._mf_ent.delete(0, "end");  self._mf_ent._al_salir()
        self._mf_cum.current(0)
        self._lbl_err_m.config(text="")
        self._renderizar_tabla_matriz(self._todas_filas_m)

    def _renderizar_tabla_matriz(self, filas: list):
        """Actualiza SOLO el contenido del frame de resultados. La barra de filtros NO se toca."""
        # Limpiar solo el frame de resultados (no la barra de filtros)
        for w in self._frame_resultados_m.winfo_children():
            w.destroy()
        total = len(getattr(self, "_todas_filas_m", filas))
        self._lbl_resultado.config(
            text=f"Matriz completa — {len(filas)} de {total} norma(s)")
        if not filas:
            tk.Label(self._frame_resultados_m,
                     text="No se encontraron registros que coincidan con los filtros aplicados.",
                     bg=FONDO_APP, fg=GRIS_TEXTO, font=(FUENTE, 9)).pack(pady=20)
            return
        COLS = [
            ("tipo",        "Tipo",                    80),
            ("numero",      "Número",                  75),
            ("anio",        "Año",                     55),
            ("entidad",     "Entidad emisora",        155),
            ("descripcion", "Título de la norma",     200),
            ("exigencia",   "Objeto",                 190),
            ("frecuencia",  "Frecuencia",              95),
            ("ver",         "Ver detalle",             65),
        ]
        cont = tk.Frame(self._frame_resultados_m, bg=FONDO_APP)
        cont.pack(fill="x", padx=2, pady=2)
        lienzo_h = tk.Canvas(cont, bg=BLANCO, highlightthickness=0, height=1)
        bh = tk.Scrollbar(cont, orient="horizontal", command=lienzo_h.xview)
        lienzo_h.configure(xscrollcommand=bh.set)
        bh.pack(side="bottom", fill="x")
        lienzo_h.pack(side="top", fill="x")
        tabla = tk.Frame(lienzo_h, bg=BLANCO, highlightbackground=GRIS_BORDE, highlightthickness=1)
        lienzo_h.create_window((0, 0), window=tabla, anchor="nw")
        tabla.bind("<Configure>", lambda e: lienzo_h.configure(
            scrollregion=lienzo_h.bbox("all"), height=min(e.height, 540)))
        for idx, (_, _, ancho) in enumerate(COLS):
            tabla.columnconfigure(idx, minsize=ancho)
        for col, (_, titulo, ancho) in enumerate(COLS):
            tk.Label(tabla, text=titulo, bg=_GRIS_TABLA, fg=GRIS_TEXTO,
                     font=(FUENTE, 8, "bold"), anchor="w",
                     wraplength=max(ancho-10, 50)).grid(
                row=0, column=col, sticky="we", padx=5, pady=8)
        tk.Frame(tabla, bg=GRIS_BORDE, height=1).grid(
            row=1, column=0, columnspan=len(COLS), sticky="we")
        for k, r in enumerate(filas):
            fi = 2 + 2 * k                     # fila de datos; fi+1 = separador
            bg = BLANCO if k % 2 == 0 else _GRIS_FILA_ALTERNA
            textos = [
                r.get("tipo", ""), r.get("numero", ""), str(r.get("anio", "")),
                (r.get("entidad_emisora") or "")[:24],
                (r.get("descripcion") or "")[:200],
                (r.get("exigencia_legal") or "")[:180],
                r.get("frecuencia", ""),
            ]
            for col, txt in enumerate(textos):
                tk.Label(tabla, text=txt, bg=bg, fg=NEGRO_TEXTO, font=(FUENTE, 8),
                         anchor="nw", wraplength=COLS[col][2]-10, justify="left").grid(
                    row=fi, column=col, sticky="nwe", padx=5, pady=5)
            id_n = r.get("id_norma")
            mver2 = tk.Frame(tabla, bg=bg)
            mver2.grid(row=fi, column=7, sticky="w", padx=4, pady=5)
            bver2 = tk.Label(mver2, text="📋", bg=bg, fg=PRIMARIO,
                             font=("Segoe UI Emoji", 12), cursor="hand2", padx=3)
            bver2.pack()
            def _abrir(event, _id=id_n):
                norma_obj = self._normas.obtener_por_id(_id)
                if norma_obj:
                    VentanaDetalleNorma(self, norma_obj)
            bver2.bind("<Button-1>", _abrir)
            agregar_tooltip(bver2, "Ver detalle completo")
            vincular_hover(bver2, bg, PRIMARIO_CLARO)
            tk.Frame(tabla, bg="#E8EDF8", height=1).grid(
                row=fi+1, column=0, columnspan=len(COLS), sticky="we")
        self._frame_resultados_m.update_idletasks()
        self.after(80, lambda: self._canvas.configure(scrollregion=self._canvas.bbox("all")))



def _validar_solo_numero(v: str) -> tuple[bool, str]:
    """El campo Número solo acepta dígitos enteros."""
    v = v.strip()
    if not v:
        return False, "El número de la norma es obligatorio."
    if not v.isdigit():
        return False, "No es posible guardar. El campo 'Número' solo permite números."
    return True, ""


# ── Formulario ────────────────────────────────────────────────────────────────
class _VistaFormularioNorma(tk.Frame):

    def __init__(self, master, norma_service, catalogo, norma, on_done):
        super().__init__(master, bg=FONDO_APP)
        self._normas   = norma_service
        self._catalogo = catalogo
        self._norma    = norma
        self._on_done  = on_done
        self._ruta_evidencia = None
        self._campos_val: list = []
        self._construir()

    def _construir(self):
        outer = tk.Frame(self, bg=FONDO_APP)
        outer.pack(fill="both", expand=True)
        canvas = tk.Canvas(outer, bg=FONDO_APP, highlightthickness=0)
        barra  = tk.Scrollbar(outer, orient="vertical", command=canvas.yview)
        canvas.configure(yscrollcommand=barra.set)
        barra.pack(side="right", fill="y")
        canvas.pack(side="left", fill="both", expand=True)
        contenedor = tk.Frame(canvas, bg=BLANCO)
        win = canvas.create_window((0, 0), window=contenedor, anchor="nw")
        contenedor.bind("<Configure>",
            lambda _e: canvas.configure(scrollregion=canvas.bbox("all")))
        canvas.bind("<Configure>", lambda e: canvas.itemconfig(win, width=e.width))
        self._construir_formulario(contenedor)

    def _construir_formulario(self, p):
        padx_val = 28
        enc = tk.Frame(p, bg=BLANCO)
        enc.pack(fill="x", padx=padx_val, pady=(24, 0))
        titulo = "Editar norma" if self._norma else "Registrar nueva norma"
        tk.Frame(enc, bg=PRIMARIO, width=5).pack(side="left", fill="y", padx=(0, 12))
        tk.Label(enc, text=titulo, font=(FUENTE, 15, "bold"),
                  bg=BLANCO, fg=NEGRO_TEXTO).pack(side="left", anchor="w")
        tk.Label(p, text="Complete los campos requeridos para registrar la norma.",
                  bg=BLANCO, fg=GRIS_TEXTO, font=(FUENTE, 9)).pack(
            anchor="w", padx=padx_val+16, pady=(4, 16))
        tk.Frame(p, bg=GRIS_BORDE, height=1).pack(fill="x", padx=padx_val, pady=(0, 20))

        self._tipos = self._catalogo.tipos_norma()
        self._frecs = self._catalogo.frecuencias_seguimiento()

        grid = tk.Frame(p, bg=BLANCO)
        grid.pack(fill="x", padx=padx_val, pady=(0, 20))
        grid.columnconfigure(0, weight=1, uniform="col")
        grid.columnconfigure(1, weight=1, uniform="col")

        # Fila 0: Tipo | Número *
        self.combo_tipo = self._combo(grid, 0, 0, "Tipo de norma *",
                                       [t[1] for t in self._tipos])
        m_num = tk.Frame(grid, bg=BLANCO)
        m_num.grid(row=0, column=1, sticky="we", padx=(12, 0), pady=(0, 4))
        tk.Label(m_num, text="Número *", bg=BLANCO, fg=GRIS_TEXTO,
                  font=(FUENTE, 9)).pack(anchor="w", pady=(0, 4))
        self.entrada_numero = CampoTexto(m_num, placeholder="Ej: 0312", ancho=24,
                                          tipo_val="numero")
        self.entrada_numero.pack(fill="x")
        self._cv_numero = CampoValidado(m_num, self.entrada_numero,
                                         _validar_solo_numero, bg=BLANCO)
        self._campos_val.append(self._cv_numero)

        # Fila 1: Año * | Entidad
        m_anio = tk.Frame(grid, bg=BLANCO)
        m_anio.grid(row=1, column=0, sticky="we", pady=(0, 4))
        tk.Label(m_anio, text="Año *", bg=BLANCO, fg=GRIS_TEXTO,
                  font=(FUENTE, 9)).pack(anchor="w", pady=(0, 4))
        self.entrada_anio = CampoTexto(m_anio, placeholder="Ej: 2019", ancho=24,
                                        tipo_val="numero")
        self.entrada_anio.pack(fill="x")
        self._cv_anio = CampoValidado(m_anio, self.entrada_anio,
                                       validar_anio, bg=BLANCO)
        self._campos_val.append(self._cv_anio)

        self.entrada_entidad = self._campo(grid, 1, 1, "Entidad emisora",
                                            placeholder="Ej: Ministerio de Trabajo",
                                            tipo_val="texto")

        # Fila 2: Descripción
        marco_desc = tk.Frame(grid, bg=BLANCO)
        marco_desc.grid(row=2, column=0, columnspan=2, sticky="we", pady=(0, 4))
        tk.Label(marco_desc, text="Título de la norma",
                  bg=BLANCO, fg=GRIS_TEXTO, font=(FUENTE, 9)).pack(anchor="w", pady=(0, 4))
        self.texto_desc = AreaTexto(marco_desc,
            placeholder="Ej: Por la cual se definen los Estándares Mínimos del SG-SST...",
            ancho=70, alto_lineas=3, tipo_val="libre")
        self.texto_desc.pack(fill="x")
        tk.Label(marco_desc, text="", bg=BLANCO, font=(FUENTE, 8)).pack(anchor="w", pady=(0, 14))

        # Fila 3: Frecuencia | Responsable
        self.combo_frec = self._combo(grid, 3, 0, "Frecuencia de seguimiento",
                                        [f[1] for f in self._frecs])
        self.ent_respon = self._campo(grid, 3, 1, "Responsable",
                                       placeholder="Nombre o cargo del responsable",
                                       tipo_val="texto")

        # Fila 4: Exigencia | Registros evidencia
        self.texto_exig = self._campo_area(grid, 4, 0, "Objeto",
                                             "¿Cuál es el objeto de la norma?",
                                             tipo_val="libre")
        marco_ev = tk.Frame(grid, bg=BLANCO)
        marco_ev.grid(row=4, column=1, sticky="nswe", padx=(12, 0), pady=(0, 18))
        tk.Label(marco_ev, text="Registros de evidencia", bg=BLANCO,
                  fg=GRIS_TEXTO, font=(FUENTE, 9)).pack(anchor="w", pady=(0, 4))
        self.texto_evid = AreaTexto(marco_ev,
            placeholder="Describa evidencias o adjunte archivo.",
            ancho=30, alto_lineas=2, tipo_val="libre")
        self.texto_evid.pack(fill="x")
        fila_adj = tk.Frame(marco_ev, bg=BLANCO)
        fila_adj.pack(fill="x", pady=(6, 0))
        self.lbl_archivo = tk.Label(fila_adj, text="Sin archivo", bg=BLANCO,
                                      fg=GRIS_TEXTO, font=(FUENTE, 8))
        self.lbl_archivo.pack(side="left")
        btn_adj = tk.Label(fila_adj, text="📤  Adjuntar", bg=PRIMARIO_CLARO,
                             fg=PRIMARIO, font=("Segoe UI Emoji", 12),
                             padx=8, pady=3, cursor="hand2")
        btn_adj.pack(side="right")
        btn_adj.bind("<Button-1>", lambda _e: self._adjuntar())
        vincular_hover(btn_adj, PRIMARIO_CLARO, "#C7D9EF")

        tk.Frame(p, bg=GRIS_BORDE, height=1).pack(fill="x", padx=padx_val)
        pie = tk.Frame(p, bg=BLANCO)
        pie.pack(padx=padx_val, pady=20, anchor="e")
        crear_boton_outline(pie, "✕  Cancelar",
                             comando=self._on_done).pack(side="left", padx=(0, 10))
        crear_boton_outline(pie, "💾  Guardar norma",
                             comando=self._guardar,
                             color_borde=PRIMARIO, color_texto=PRIMARIO).pack(side="left")

        if self._norma:
            self._precargar()

    def _campo(self, grid, fila, col, etiq, placeholder="", ancho=24, tipo_val=None):
        m = tk.Frame(grid, bg=BLANCO)
        m.grid(row=fila, column=col, sticky="we",
                padx=(0 if col == 0 else 12, 0), pady=(0, 18))
        tk.Label(m, text=etiq, bg=BLANCO, fg=GRIS_TEXTO,
                  font=(FUENTE, 9)).pack(anchor="w", pady=(0, 4))
        e = CampoTexto(m, placeholder=placeholder, ancho=ancho, tipo_val=tipo_val)
        e.pack(fill="x")
        return e

    def _combo(self, grid, fila, col, etiq, valores, ancho=22):
        m = tk.Frame(grid, bg=BLANCO)
        m.grid(row=fila, column=col, sticky="we",
                padx=(0 if col == 0 else 12, 0), pady=(0, 18))
        tk.Label(m, text=etiq, bg=BLANCO, fg=GRIS_TEXTO,
                  font=(FUENTE, 9)).pack(anchor="w", pady=(0, 4))
        mc, c = combobox_redondeado(m, valores, ancho_caracteres=ancho)
        mc.pack(anchor="w", fill="x")
        return c

    def _campo_area(self, grid, fila, col, etiq, placeholder="", ancho=30, tipo_val=None):
        m = tk.Frame(grid, bg=BLANCO)
        m.grid(row=fila, column=col, sticky="nswe",
                padx=(0 if col == 0 else 12, 0), pady=(0, 18))
        tk.Label(m, text=etiq, bg=BLANCO, fg=GRIS_TEXTO,
                  font=(FUENTE, 9)).pack(anchor="w", pady=(0, 4))
        e = AreaTexto(m, placeholder=placeholder, ancho=ancho, alto_lineas=2,
                      tipo_val=tipo_val)
        e.pack(fill="x")
        return e

    def _precargar(self):
        n = self._norma
        tipos = [t[1] for t in self._tipos]
        frecs = [f[1] for f in self._frecs]
        if n.nombre_tipo_norma in tipos:
            self.combo_tipo.current(tipos.index(n.nombre_tipo_norma))
        self.entrada_numero._al_entrar()
        self.entrada_numero.insert(0, n.numero)
        self.entrada_anio._al_entrar()
        self.entrada_anio.insert(0, str(n.anio))
        self.entrada_entidad._al_entrar()
        self.entrada_entidad.insert(0, n.nombre_entidad_emisora or "")
        if n.descripcion:
            self.texto_desc._al_entrar()
            self.texto_desc.insert("1.0", n.descripcion)
        if n.nombre_frecuencia_seguimiento and n.nombre_frecuencia_seguimiento in frecs:
            self.combo_frec.current(frecs.index(n.nombre_frecuencia_seguimiento))
        if n.responsable_cargo:
            self.ent_respon._al_entrar()
            self.ent_respon.insert(0, n.responsable_cargo)
        if n.exigencia_legal:
            self.texto_exig._al_entrar()
            self.texto_exig.insert("1.0", n.exigencia_legal)
        if n.registros_evidencia_tipo:
            self.texto_evid._al_entrar()
            self.texto_evid.insert("1.0", n.registros_evidencia_tipo)

    def _adjuntar(self):
        ruta = filedialog.askopenfilename(
            title="Adjuntar evidencia",
            filetypes=[("Documentos e imágenes",
                        "*.pdf *.doc *.docx *.xls *.xlsx *.jpg *.jpeg *.png")])
        if ruta:
            self._ruta_evidencia = ruta
            self.lbl_archivo.config(text=os.path.basename(ruta), fg=NEGRO_TEXTO)

    def _guardar(self):
        accion = "actualizar" if self._norma else "guardar"

        # Recolectar valores
        numero_val  = self.entrada_numero.get().strip()  # solo dígitos
        anio_val    = self.entrada_anio.get().strip()
        entidad_val = self.entrada_entidad.get().strip()
        respon_val  = self.ent_respon.get().strip()
        desc_val    = "" if getattr(self.texto_desc, "_ph_activo", False)                       else self.texto_desc.get("1.0", "end").strip()
        exig_val    = "" if getattr(self.texto_exig, "_ph_activo", False)                       else self.texto_exig.get("1.0", "end").strip()
        evid_val    = "" if getattr(self.texto_evid, "_ph_activo", False)                       else self.texto_evid.get("1.0", "end").strip()

        # ── Validar todos los campos ──────────────────────────────────────────
        errores = validar_guardar([
            (numero_val,  "numero",  "Número de norma",   True),
            (anio_val,    "anio",    "Año",               True),
            (entidad_val, "texto",   "Entidad emisora",   False),
            (respon_val,  "texto",   "Responsable",       False),
            (desc_val,    "desc",    "Título de la norma", False),
            (exig_val,    "desc",    "Objeto",            False),
            (evid_val,    "desc",    "Registros de evidencia", False),
        ], accion=accion)

        if errores:
            mostrar_error(self, "\n\n".join(errores),
                          "Datos inválidos — no se pudo " + accion)
            return

        # Validar CampoValidado (borde rojo en Número y Año)
        if not all(cv.es_valido() for cv in self._campos_val):
            mostrar_error(self, "Corrija los campos marcados en rojo antes de continuar.",
                          "Campos inválidos")
            return

        if desc_val:
            ok, msg = validar_campo_al_guardar(desc_val, "desc", "Título de la norma")
            if not ok:
                mostrar_error(self, msg, "Campo inválido")
                return

        # ── Construir objeto Norma y guardar ──────────────────────────────────
        try:
            id_tipo = self._tipos[self.combo_tipo.current()][0]
            numero  = self.entrada_numero.get().strip()
            anio    = int(self.entrada_anio.get().strip())
            idx_f   = self.combo_frec.current()
            id_frec = self._frecs[idx_f][0] if self._frecs and idx_f >= 0 else None
            _entidad = entidad_val or "Sin especificar"
            id_ent   = self._catalogo.crear_entidad_emisora_si_no_existe(_entidad)
            titulo   = f"{self._tipos[self.combo_tipo.current()][1]} {numero} de {anio}"
            id_est   = (self._norma.id_estado_vigencia if self._norma
                         else self._catalogo.estados_vigencia()[0][0])
            evid = None if getattr(self.texto_evid, "_ph_activo", False) \
                   else (self.texto_evid.get("1.0", "end").strip() or None)
            if self._ruta_evidencia:
                nb   = os.path.basename(self._ruta_evidencia)
                evid = (f"{evid} | Archivo: {nb}" if evid else f"Archivo adjunto: {nb}")
            datos = dict(
                id_tipo_norma=id_tipo, numero=numero, anio=anio,
                id_entidad_emisora=id_ent, titulo=titulo,
                id_estado_vigencia=id_est,
                fecha_vigencia=(self._norma.fecha_vigencia if self._norma else None),
                articulos_que_aplican=None,
                descripcion=desc_val or None,
                exigencia_legal=exig_val or None,
                registros_evidencia_tipo=evid,
                id_frecuencia_seguimiento=id_frec,
                responsable_cargo=respon_val or None,
            )
        except (ValueError, IndexError) as exc:
            mostrar_error(self, f"Revise los datos ingresados.\n{exc}", "Error")
            return

        try:
            if self._norma:
                self._normas.editar(Norma(id_norma=self._norma.id_norma, **datos))
            else:
                self._normas.registrar(Norma(id_norma=None, **datos))
        except (ValidacionError, AccesoNoAutorizadoError) as exc:
            mostrar_error(self, str(exc), "Error")
            return
        except Exception as exc:
            mostrar_error(self, str(exc), "Error inesperado")
            return

        self._on_done()


# ── Ventana detalle ───────────────────────────────────────────────────────────
class VentanaDetalleNorma(tk.Toplevel):

    def __init__(self, master, norma: Norma):
        super().__init__(master)
        self.title(f"Detalle — {norma.nombre_tipo_norma} {norma.numero} de {norma.anio}")
        self.configure(bg=BLANCO)
        self.geometry("860x600")
        self.lift()
        self.focus_force()
        self._norma = norma
        self._construir()

    def _construir(self):
        cab = tk.Frame(self, bg=PRIMARIO, padx=18, pady=12)
        cab.pack(fill="x")
        tk.Label(cab,
                  text=f"{self._norma.nombre_tipo_norma} {self._norma.numero} de {self._norma.anio}",
                  bg=PRIMARIO, fg=BLANCO, font=(FUENTE, 12, "bold")).pack(side="left")
        if self._norma.nombre_entidad_emisora:
            tk.Label(cab, text=self._norma.nombre_entidad_emisora,
                      bg=PRIMARIO, fg="#B8D4EF", font=(FUENTE, 9)).pack(side="left", padx=(14, 0))
        lienzo = tk.Canvas(self, bg=BLANCO, highlightthickness=0)
        barra  = tk.Scrollbar(self, orient="vertical", command=lienzo.yview)
        marco  = tk.Frame(lienzo, bg=BLANCO, padx=18, pady=14)
        lienzo.create_window((0, 0), window=marco, anchor="nw")
        lienzo.configure(yscrollcommand=barra.set)
        lienzo.pack(side="left", fill="both", expand=True)
        barra.pack(side="right", fill="y")
        marco.bind("<Configure>", lambda _e: lienzo.configure(scrollregion=lienzo.bbox("all")))
        for etiqueta, valor in (("Título de la norma:", self._norma.descripcion),
                                 ("Objeto:", self._norma.exigencia_legal),
                                 ("Responsable:", self._norma.responsable_cargo)):
            if valor:
                tk.Label(marco, text=etiqueta, bg=BLANCO, fg=NEGRO_TEXTO,
                          font=(FUENTE, 9, "bold")).pack(anchor="w")
                tk.Label(marco, text=valor, bg=BLANCO, fg=GRIS_TEXTO,
                          font=(FUENTE, 9), wraplength=800, justify="left").pack(anchor="w", pady=(0, 12))
        seguimientos, acciones = self._cargar_datos(marco)
        self._seccion(marco, "✅  Últimos seguimientos", seguimientos, self._card_seg)
        self._seccion(marco, "⚠  Acciones correctivas", acciones, self._card_acc)

    def _cargar_datos(self, marco_error):
        from db.connection import get_cursor
        try:
            with get_cursor() as cur:
                cur.execute("""
                    SELECT sc.fecha_evaluacion, ec.nombre_estado,
                           sc.nombre_responsable, sc.acciones_realizadas,
                           sc.acciones_mejora
                    FROM seguimiento_cumplimiento sc
                    JOIN estado_cumplimiento ec
                         ON ec.id_estado_cumplimiento=sc.id_estado_cumplimiento
                    WHERE sc.id_norma=%s ORDER BY sc.fecha_evaluacion DESC LIMIT 10
                """, (self._norma.id_norma,))
                segs = cur.fetchall()
                cur.execute("""
                    SELECT ac.codigo, ac.descripcion, eac.nombre_estado,
                           ac.nombre_responsable, ac.fecha_compromiso,
                           sc.fecha_evaluacion AS fecha_seguimiento
                    FROM accion_correctiva ac
                    JOIN estado_accion_correctiva eac
                         ON eac.id_estado_accion=ac.id_estado_accion
                    LEFT JOIN seguimiento_cumplimiento sc
                         ON sc.id_seguimiento=ac.id_seguimiento
                    WHERE ac.id_norma=%s ORDER BY ac.fecha_apertura DESC
                """, (self._norma.id_norma,))
                accs = cur.fetchall()
            return segs, accs
        except Exception as e:
            err = tk.Frame(marco_error, bg="#FEF3F2",
                            highlightbackground="#F5C2C7", highlightthickness=1)
            err.pack(fill="x", pady=8)
            tk.Label(err, text=f"⚠ Error: {e}", bg="#FEF3F2", fg="#842029",
                      font=(FUENTE, 9), padx=12, pady=10, wraplength=800).pack(anchor="w")
            return [], []

    def _seccion(self, padre, titulo, items, fn_card):
        tk.Frame(padre, bg=GRIS_BORDE, height=1).pack(fill="x", pady=(14, 0))
        tk.Label(padre, text=titulo, bg=BLANCO, fg=PRIMARIO,
                  font=(FUENTE, 10, "bold")).pack(anchor="w", pady=(8, 4))
        if not items:
            tk.Label(padre, text="  Sin registros.", bg=BLANCO, fg=GRIS_TEXTO,
                      font=(FUENTE, 9, "italic")).pack(anchor="w", padx=8)
            return
        for item in items:
            fn_card(padre, item)

    def _card_seg(self, padre, s):
        outer = tk.Frame(padre, bg=GRIS_BORDE)
        outer.pack(fill="x", pady=3)
        inner = tk.Frame(outer, bg="#F8F8F5", padx=12, pady=8)
        inner.pack(fill="x", padx=1, pady=1)
        cab = tk.Frame(inner, bg="#F8F8F5")
        cab.pack(fill="x")
        tk.Label(cab, text=str(s["fecha_evaluacion"]), bg="#F8F8F5",
                  fg=NEGRO_TEXTO, font=(FUENTE, 9, "bold")).pack(side="left")
        crear_badge(cab, s["nombre_estado"]).pack(side="right")
        if s["nombre_responsable"]:
            tk.Label(inner, text=f"Responsable: {s['nombre_responsable']}",
                      bg="#F8F8F5", fg=GRIS_TEXTO, font=(FUENTE, 8)).pack(anchor="w")
        for etiqueta, clave in (("Acciones ejecutadas", "acciones_realizadas"),
                                 ("Acciones de mejora", "acciones_mejora")):
            if s.get(clave):
                tk.Label(inner, text=f"{etiqueta}: {s[clave]}", bg="#F8F8F5",
                          fg=NEGRO_TEXTO, font=(FUENTE, 8), wraplength=790,
                          justify="left").pack(anchor="w")

    def _card_acc(self, padre, a):
        outer = tk.Frame(padre, bg=GRIS_BORDE)
        outer.pack(fill="x", pady=3)
        inner = tk.Frame(outer, bg="#FFF8F0", padx=12, pady=8)
        inner.pack(fill="x", padx=1, pady=1)
        cab = tk.Frame(inner, bg="#FFF8F0")
        cab.pack(fill="x")
        tk.Label(cab, text=a["codigo"], bg="#FFF8F0", fg=NEGRO_TEXTO,
                  font=(FUENTE, 9, "bold")).pack(side="left")
        if a.get("fecha_seguimiento"):
            tk.Label(cab, text=f"  ·  Seguimiento del {a['fecha_seguimiento']}",
                      bg="#FFF8F0", fg=GRIS_TEXTO, font=(FUENTE, 8)).pack(side="left")
        crear_badge(cab, a["nombre_estado"]).pack(side="right")
        tk.Label(inner, text=a["descripcion"], bg="#FFF8F0", fg=NEGRO_TEXTO,
                  font=(FUENTE, 9), wraplength=790).pack(anchor="w", pady=(2, 0))
        pie = tk.Frame(inner, bg="#FFF8F0")
        pie.pack(fill="x", pady=(6, 0))
        tk.Label(pie, text=f"Responsable: {a['nombre_responsable'] or '—'}",
                  bg="#FFF8F0", fg=GRIS_TEXTO, font=(FUENTE, 8)).pack(side="left")
        tk.Label(pie, text=f"Fecha límite: {a['fecha_compromiso']}",
                  bg="#FFF8F0", fg=GRIS_TEXTO, font=(FUENTE, 8)).pack(side="right")
