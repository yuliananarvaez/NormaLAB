"""
Panel de control (Dashboard) — rediseño moderno. RF-001 Visualizar
indicadores, RF-002 Total de normas, RF-003 Incumplimientos, RF-004
Próximas revisiones. Tarjetas grandes y coloridas por indicador, y un
gráfico de dona embebido con matplotlib para una lectura visual más
atractiva, además de una lista de próximas revisiones.
"""
import tkinter as tk

import matplotlib
matplotlib.use("Agg")
from matplotlib.backends.backend_tkagg import FigureCanvasTkAgg
MESES = [
    ("", "— Mes —"),
    (1, "Enero"), (2, "Febrero"), (3, "Marzo"), (4, "Abril"),
    (5, "Mayo"), (6, "Junio"), (7, "Julio"), (8, "Agosto"),
    (9, "Septiembre"), (10, "Octubre"), (11, "Noviembre"), (12, "Diciembre"),
]

from matplotlib.figure import Figure

from services.norma_service import NormaService
from ui.components.tooltip import agregar_tooltip
from ui.theme import (BLANCO, COLORES_GRAFICO, FONDO_APP, GRIS_BORDE, GRIS_TEXTO, NEGRO_TEXTO, PRIMARIO,
                        TARJETA_AZUL, TARJETA_NARANJA, TARJETA_ROJO, TARJETA_VERDE,
                        crear_boton_outline, vincular_hover)


class PantallaDashboard(tk.Frame):

    def __init__(self, master, norma_service: NormaService, usuario):
        super().__init__(master, bg=FONDO_APP, padx=28, pady=24)
        self._normas = norma_service
        self._usuario = usuario
        self._construir_widgets()
        self._construir_filtros_proximas()   # una sola vez
        self.actualizar_indicadores()

    def _construir_widgets(self):
        encabezado = tk.Frame(self, bg=FONDO_APP)
        encabezado.pack(fill="x", pady=(0, 18))
        tk.Label(encabezado, text="Resumen general", font=("Georgia", 18, "bold"),
                  bg=FONDO_APP, fg=NEGRO_TEXTO).pack(side="left", anchor="w")
        boton_actualizar = crear_boton_outline(encabezado, "\u21BB  Actualizar",
                                                  comando=self.actualizar_indicadores)
        boton_actualizar.pack(side="right")
        agregar_tooltip(boton_actualizar, "Recalcular los indicadores con los datos más recientes")

        # ---- Fila de tarjetas grandes de indicadores ----------------------
        fila_indicadores = tk.Frame(self, bg=FONDO_APP)
        fila_indicadores.pack(fill="x", pady=(0, 20))
        for i in range(4):
            fila_indicadores.columnconfigure(i, weight=1, uniform="tarjeta")

        self.tarjeta_total = self._tarjeta_indicador(
            fila_indicadores, 0, "\U0001F4D8", "Normas registradas", TARJETA_AZUL,
            "Cantidad total de normas en la matriz legal")
        self.tarjeta_cumplimiento = self._tarjeta_indicador(
            fila_indicadores, 1, "\u2705", "% de cumplimiento", TARJETA_VERDE,
            "Porcentaje de normas evaluadas como 'Cumple'")
        self.tarjeta_en_proceso = self._tarjeta_indicador(
            fila_indicadores, 2, "\u23F3", "En proceso", TARJETA_NARANJA,
            "Normas con cumplimiento parcial o en gestión")
        self.tarjeta_incumplimientos = self._tarjeta_indicador(
            fila_indicadores, 3, "\u26A0", "Incumplimientos", TARJETA_ROJO,
            "Normas evaluadas como 'No cumple', requieren acción")

        # ---- Fila inferior: gráfico de dona + próximas revisiones --------
        fila_detalle = tk.Frame(self, bg=FONDO_APP)
        fila_detalle.pack(fill="both", expand=True)
        fila_detalle.columnconfigure(0, weight=3)
        fila_detalle.columnconfigure(1, weight=2)
        fila_detalle.rowconfigure(0, weight=1)

        tarjeta_grafico = self._tarjeta_base(fila_detalle, 0, "Distribución del estado de cumplimiento")
        self._marco_grafico = tk.Frame(tarjeta_grafico, bg=BLANCO)
        self._marco_grafico.pack(fill="both", expand=True, padx=4, pady=4)

        tarjeta_proximas = self._tarjeta_base(fila_detalle, 1, "Próximas revisiones (30 días)")
        self._marco_proximas = tk.Frame(tarjeta_proximas, bg=BLANCO)
        self._marco_proximas.pack(fill="both", expand=True)

    # ------------------------------------------------------------------
    def _tarjeta_indicador(self, padre, columna: int, icono: str, etiqueta: str,
                             colores: tuple[str, str], descripcion: str) -> dict:
        color_fuerte, color_suave = colores
        tarjeta = tk.Frame(padre, bg=BLANCO, highlightbackground="#E3E7F0",
                             highlightthickness=1)
        tarjeta.grid(row=0, column=columna, sticky="nsew", padx=8)
        agregar_tooltip(tarjeta, descripcion)
        vincular_hover(tarjeta, "#E3E7F0", color_fuerte, atributo="highlightbackground")
        tarjeta.bind("<Enter>", lambda _e: tarjeta.configure(highlightthickness=2), add="+")
        tarjeta.bind("<Leave>", lambda _e: tarjeta.configure(highlightthickness=1), add="+")

        barra_superior = tk.Frame(tarjeta, bg=color_fuerte, height=5)
        barra_superior.pack(fill="x", side="top")

        contenido = tk.Frame(tarjeta, bg=BLANCO, padx=18, pady=16)
        contenido.pack(fill="both", expand=True)

        circulo = tk.Frame(contenido, bg=color_suave, width=44, height=44)
        circulo.pack(anchor="w")
        circulo.pack_propagate(False)
        tk.Label(circulo, text=icono, bg=color_suave, fg=color_fuerte,
                  font=("Georgia", 16)).pack(expand=True)

        etiqueta_valor = tk.Label(contenido, text="0", font=("Georgia", 28, "bold"),
                                    fg=NEGRO_TEXTO, bg=BLANCO)
        etiqueta_valor.pack(anchor="w", pady=(10, 0))
        tk.Label(contenido, text=etiqueta, font=("Georgia", 9), fg=GRIS_TEXTO,
                  bg=BLANCO).pack(anchor="w")
        return {"valor": etiqueta_valor}

    def _tarjeta_base(self, padre, columna: int, titulo: str) -> tk.Frame:
        tarjeta = tk.Frame(padre, bg=BLANCO, highlightbackground="#E3E7F0", highlightthickness=1)
        tarjeta.grid(row=0, column=columna, sticky="nsew", padx=8)
        contenido = tk.Frame(tarjeta, bg=BLANCO, padx=18, pady=16)
        contenido.pack(fill="both", expand=True)
        tk.Label(contenido, text=titulo, font=("Georgia", 11, "bold"), bg=BLANCO,
                  fg=NEGRO_TEXTO).pack(anchor="w", pady=(0, 10))
        return contenido

    # ------------------------------------------------------------------
    def actualizar_indicadores(self):
        total = self._normas.contar_total()
        resumen = self._normas.resumen_cumplimiento()
        cumple = resumen.get("Cumple", 0)
        en_proceso = resumen.get("En Proceso", 0)
        no_cumple = resumen.get("No Cumple", 0)
        no_aplica = resumen.get("No Aplica", 0)
        evaluadas = cumple + en_proceso + no_cumple + no_aplica
        porcentaje = round((cumple / evaluadas) * 100) if evaluadas else 0

        self.tarjeta_total["valor"].config(text=str(total))
        self.tarjeta_cumplimiento["valor"].config(text=f"{porcentaje}%")
        self.tarjeta_en_proceso["valor"].config(text=str(en_proceso))
        self.tarjeta_incumplimientos["valor"].config(text=str(no_cumple))

        self._dibujar_grafico_dona(cumple, en_proceso, no_cumple, no_aplica)
        # Filtros ya construidos en __init__ — solo actualizar resultados
        self._actualizar_proximas_revisiones_simple()

    def _dibujar_grafico_dona(self, cumple: int, en_proceso: int, no_cumple: int, no_aplica: int):
        for widget in self._marco_grafico.winfo_children():
            widget.destroy()

        # Cerrar figura anterior para evitar fuga de memoria y warnings de matplotlib
        if hasattr(self, "_figura_dona") and self._figura_dona is not None:
            try:
                import matplotlib.pyplot as _plt
                _plt.close(self._figura_dona)
            except Exception:
                pass

        datos = [("Cumple", cumple), ("En Proceso", en_proceso),
                  ("No Cumple", no_cumple), ("No Aplica", no_aplica)]
        datos = [(etiqueta, valor) for etiqueta, valor in datos if valor > 0]

        figura = Figure(figsize=(4.6, 3.4), dpi=100)
        self._figura_dona = figura
        figura.patch.set_facecolor(BLANCO)
        eje = figura.add_subplot(111)
        eje.set_facecolor(BLANCO)

        if not datos:
            eje.text(0.5, 0.5, "Sin datos de cumplimiento aún", ha="center", va="center",
                       color=GRIS_TEXTO, fontsize=10)
            eje.axis("off")
        else:
            etiquetas = [d[0] for d in datos]
            valores = [d[1] for d in datos]
            colores = [COLORES_GRAFICO.get(e, "#9CA3AF") for e in etiquetas]
            cunas, _ = eje.pie(
                valores, colors=colores, startangle=90, wedgeprops={"width": 0.42, "edgecolor": BLANCO},
            )
            total = sum(valores)
            eje.text(0, 0, f"{total}\nnormas", ha="center", va="center",
                       fontsize=13, fontweight="bold", color=NEGRO_TEXTO)
            eje.legend(cunas, [f"{e} ({v})" for e, v in datos], loc="center left",
                        bbox_to_anchor=(1.02, 0.5), frameon=False, fontsize=8.5)
        figura.tight_layout()

        lienzo = FigureCanvasTkAgg(figura, master=self._marco_grafico)
        lienzo.draw()
        lienzo.get_tk_widget().pack(fill="both", expand=True)

    def _construir_filtros_proximas(self):
        """Construye la barra de filtros MES/AÑO una sola vez. NO llamar de nuevo al limpiar."""
        from datetime import date
        from tkinter import ttk

        barra = tk.Frame(self._marco_proximas, bg=BLANCO)
        barra.pack(fill="x", pady=(0, 4))

        # ── Periodo inicio ────────────────────────────────────────────────────
        tk.Label(barra, text="Desde:", bg=BLANCO, fg=GRIS_TEXTO,
                 font=("Georgia", 8)).pack(side="left", padx=(0, 4))

        self._fp_mes_desde = ttk.Combobox(
            barra, values=[m[1] for m in MESES], width=10,
            state="readonly", font=("Georgia", 8))
        self._fp_mes_desde.pack(side="left", padx=(0, 4))
        self._fp_mes_desde.current(date.today().month)  # mes actual

        self._fp_anio_desde = tk.Entry(
            barra, width=5, font=("Georgia", 8), relief="flat",
            highlightbackground=GRIS_BORDE, highlightthickness=1)
        self._fp_anio_desde.insert(0, str(date.today().year))
        self._fp_anio_desde.pack(side="left", padx=(0, 12))

        # ── Periodo fin ───────────────────────────────────────────────────────
        tk.Label(barra, text="Hasta:", bg=BLANCO, fg=GRIS_TEXTO,
                 font=("Georgia", 8)).pack(side="left", padx=(0, 4))

        self._fp_mes_hasta = ttk.Combobox(
            barra, values=[m[1] for m in MESES], width=10,
            state="readonly", font=("Georgia", 8))
        self._fp_mes_hasta.pack(side="left", padx=(0, 4))
        # Hasta: 3 meses adelante por defecto
        mes_hasta = ((date.today().month + 2) % 12) + 1
        self._fp_mes_hasta.current(mes_hasta)

        anio_hasta = date.today().year + (1 if date.today().month >= 10 else 0)
        self._fp_anio_hasta = tk.Entry(
            barra, width=5, font=("Georgia", 8), relief="flat",
            highlightbackground=GRIS_BORDE, highlightthickness=1)
        self._fp_anio_hasta.insert(0, str(anio_hasta))
        self._fp_anio_hasta.pack(side="left", padx=(0, 10))

        # ── Botones ───────────────────────────────────────────────────────────
        btn_f = tk.Label(barra, text="Filtrar", bg=PRIMARIO, fg=BLANCO,
                          font=("Georgia", 8, "bold"), padx=8, pady=3, cursor="hand2")
        btn_f.pack(side="left", padx=(0, 4))
        btn_f.bind("<Button-1>", lambda _e: self._actualizar_proximas_revisiones())
        btn_f.bind("<Enter>", lambda _e: btn_f.configure(bg="#1A3A6A"))
        btn_f.bind("<Leave>", lambda _e: btn_f.configure(bg=PRIMARIO))

        btn_l = tk.Label(barra, text="Limpiar", bg="#E5E7EB", fg=NEGRO_TEXTO,
                          font=("Georgia", 8), padx=8, pady=3, cursor="hand2")
        btn_l.pack(side="left")
        btn_l.bind("<Button-1>", lambda _e: self._limpiar_filtros_proximas())

        # Label de error — fijo, no se recrea
        self._lbl_err_fp = tk.Label(self._marco_proximas, text="",
                                     bg=BLANCO, fg="#C0392B", font=("Georgia", 8))
        self._lbl_err_fp.pack(anchor="w", pady=(0, 2))

        # Frame permanente donde van los resultados
        self._frame_resultados_prox = tk.Frame(self._marco_proximas, bg=BLANCO)
        self._frame_resultados_prox.pack(fill="both", expand=True)

    def _limpiar_filtros_proximas(self):
        """Limpia valores del filtro y muestra revisiones por defecto. NO recrea la barra."""
        from datetime import date
        self._fp_mes_desde.current(date.today().month)
        self._fp_anio_desde.delete(0, "end")
        self._fp_anio_desde.insert(0, str(date.today().year))
        mes_hasta = ((date.today().month + 2) % 12) + 1
        self._fp_mes_hasta.current(mes_hasta)
        anio_hasta = date.today().year + (1 if date.today().month >= 10 else 0)
        self._fp_anio_hasta.delete(0, "end")
        self._fp_anio_hasta.insert(0, str(anio_hasta))
        self._lbl_err_fp.config(text="")
        self._mostrar_resultados_proximas([])   # limpiar resultados
        self._actualizar_proximas_revisiones_simple()

    def _leer_periodo(self, combo_mes, entry_anio) -> tuple[int, int] | None:
        """Lee mes y año de los controles. Retorna (anio, mes) o None si inválido."""
        idx_mes = combo_mes.current()
        if idx_mes <= 0:
            return None  # "— Mes —" seleccionado = sin filtro de mes
        mes = MESES[idx_mes][0]
        anio_txt = entry_anio.get().strip()
        if not anio_txt:
            return None
        if not anio_txt.isdigit() or not (1900 <= int(anio_txt) <= 2100):
            return None
        return int(anio_txt), mes

    def _mostrar_resultados_proximas(self, resultado: list):
        """Actualiza SOLO el frame de resultados. La barra de filtros queda intacta."""
        for w in self._frame_resultados_prox.winfo_children():
            w.destroy()
        if not resultado:
            return
        from datetime import date
        hoy = date.today()
        for item in resultado[:10]:
            prox = item["_prox"]
            sin_evaluar = item["fecha_ultima_evaluacion"] is None
            vencida = (not sin_evaluar) and (prox < hoy)
            dias_rest = (prox - hoy).days
            color_bg    = "#FEF9EC" if sin_evaluar else ("#FEE8E8" if vencida else "#F8F9FC")
            color_fecha = "#9A3412" if (vencida or sin_evaluar) else "#B45309"

            fila = tk.Frame(self._frame_resultados_prox, bg=color_bg)
            fila.pack(fill="x", pady=2)
            c = tk.Frame(fila, bg=color_bg, padx=10, pady=6)
            c.pack(fill="x")
            tk.Label(c, text=f"📅 {item['titulo'][:26]}",
                     bg=color_bg, fg=NEGRO_TEXTO, font=("Georgia", 9)).pack(side="left")
            frecuencia = item.get("nombre_frecuencia", "")
            if frecuencia == "Permanente": etiq = "Permanente"
            elif sin_evaluar:              etiq = "Sin evaluar"
            elif vencida:                  etiq = f"Vencida ({abs(dias_rest)}d)"
            else:                          etiq = f"{prox}  ({dias_rest}d)"
            tk.Label(c, text=etiq, bg=color_bg,
                     fg=color_fecha, font=("Georgia", 8, "bold")).pack(side="right")
            num_txt = f"  {item.get('nombre_tipo', '')} {item.get('numero', '')}"
            tk.Label(fila, text=num_txt, bg=color_bg,
                     fg=GRIS_TEXTO, font=("Georgia", 7), padx=10, pady=2).pack(anchor="w")

    def _actualizar_proximas_revisiones(self):
        """Filtra por mes/año seleccionados. NO recrea la barra de filtros."""
        self._lbl_err_fp.config(text="")

        periodo_desde = self._leer_periodo(self._fp_mes_desde, self._fp_anio_desde)
        periodo_hasta = self._leer_periodo(self._fp_mes_hasta, self._fp_anio_hasta)

        # Validar rango: (año_desde, mes_desde) <= (año_hasta, mes_hasta)
        if periodo_desde and periodo_hasta:
            if periodo_desde > periodo_hasta:
                mes_d = MESES[self._fp_mes_desde.current()][1]
                mes_h = MESES[self._fp_mes_hasta.current()][1]
                a_d = self._fp_anio_desde.get().strip()
                a_h = self._fp_anio_hasta.get().strip()
                self._lbl_err_fp.config(
                    text=f"El período inicial ({mes_d} {a_d}) no puede ser "
                         f"posterior al período final ({mes_h} {a_h}).")
                return

        # Obtener todas las revisiones y filtrar
        proximas = self._normas.proximas_revisiones(dias=3650)
        resultado = []
        for item in proximas:
            prox = item.get("proxima_revision")
            if prox is None:
                continue
            if hasattr(prox, "date"):
                prox = prox.date()
            p = (prox.year, prox.month)
            # Filtrar por rango de periodo mes/año
            if periodo_desde and p < periodo_desde:
                continue
            if periodo_hasta and p > periodo_hasta:
                continue
            resultado.append({**item, "_prox": prox})

        if not resultado:
            for w in self._frame_resultados_prox.winfo_children():
                w.destroy()
            tk.Label(self._frame_resultados_prox,
                     text="No se encontraron próximas revisiones para el período seleccionado.",
                     bg=BLANCO, fg=GRIS_TEXTO, font=("Georgia", 9),
                     wraplength=260, justify="left").pack(anchor="w", pady=8)
            return

        self._mostrar_resultados_proximas(resultado)

    def _actualizar_proximas_revisiones_simple(self):
        """Carga las revisiones próximas por defecto (próximos 3 meses). Usa el frame de resultados."""
        from datetime import date
        proximas = self._normas.proximas_revisiones(dias=90)
        resultado = []
        for item in proximas:
            prox = item.get("proxima_revision")
            if prox is None:
                continue
            if hasattr(prox, "date"):
                prox = prox.date()
            resultado.append({**item, "_prox": prox})
        if not resultado:
            for w in self._frame_resultados_prox.winfo_children():
                w.destroy()
            tk.Label(self._frame_resultados_prox,
                     text="No hay revisiones próximas en los siguientes 3 meses.",
                     bg=BLANCO, fg=GRIS_TEXTO, font=("Georgia", 9),
                     wraplength=260, justify="left").pack(anchor="w", pady=12)
            return
        self._mostrar_resultados_proximas(resultado)
