"""
Pantalla "Generación de reportes".

Flujo:
  1. El usuario configura filtros (tipo, formato, fechas).
  2. Al pulsar "Generar y descargar":
     a. Valida que fecha_desde ≤ fecha_hasta.
     b. Consulta cuántos registros hay con esos filtros (SIN crear archivo).
     c. Si hay 0 resultados → muestra mensaje, se detiene. No se crea archivo,
        no se abre el diálogo para guardar.
     d. Si hay resultados → genera el archivo temporal, abre el diálogo
        "Guardar como" para que el usuario elija la ubicación.
  3. El usuario puede cambiar los filtros y volver a intentarlo.
"""
import os
import tkinter as tk
from datetime import date

from ui.components.dialogs import (mostrar_error, mostrar_ok, mostrar_alerta)
from services.auth_service import AccesoNoAutorizadoError
from services.reporte_service import TIPOS_REPORTE, ReporteService
from ui.components.inputs import combobox_redondeado, date_entry_redondeado
from ui.theme import (BLANCO, FONDO_APP, FUENTE, GRIS_BORDE, GRIS_TEXTO,
                       NEGRO_TEXTO, PRIMARIO, crear_boton_outline)

_VERDE  = "#1B6B3A"
_ROJO   = "#C0392B"
_NARANJA = "#B45309"


class PantallaReportes(tk.Frame):

    def __init__(self, master, reporte_service: ReporteService):
        super().__init__(master, bg=FONDO_APP, padx=28, pady=22)
        self._reportes = reporte_service
        self._construir_widgets()

    # ── Construcción de la interfaz ──────────────────────────────────────────
    def _construir_widgets(self):
        # Título
        tk.Label(self, text="Generación de reportes",
                 font=(FUENTE, 16, "bold"), bg=FONDO_APP, fg=NEGRO_TEXTO).pack(anchor="w")
        tk.Label(self,
                 text="Exporte la información del sistema para auditorías internas "
                      "y externas del SG-SST.",
                 bg=FONDO_APP, fg=GRIS_TEXTO, font=(FUENTE, 9)).pack(anchor="w", pady=(2, 20))

        # Tarjeta de configuración
        card = tk.Frame(self, bg=BLANCO,
                        highlightbackground=GRIS_BORDE, highlightthickness=1)
        card.pack(fill="x")
        c = tk.Frame(card, bg=BLANCO, padx=24, pady=20)
        c.pack(fill="x")

        tk.Label(c, text="CONFIGURAR REPORTE", font=(FUENTE, 9, "bold"),
                 fg=GRIS_TEXTO, bg=BLANCO).grid(
            row=0, column=0, columnspan=2, sticky="w", pady=(0, 14))

        # Tipo de reporte
        self._campo_combo(c, 1, 0, "Tipo de reporte",
                          list(TIPOS_REPORTE), "combo_tipo", ancho=28)
        # Formato
        self._campo_combo(c, 1, 1, "Formato de exportación",
                          ["Excel (.xlsx)", "PDF (.pdf)"], "combo_formato", ancho=28)
        # Fecha desde
        self._campo_fecha(c, 3, 0, "Desde", "entrada_desde",
                          date.today().replace(month=1, day=1))
        # Fecha hasta
        self._campo_fecha(c, 3, 1, "Hasta", "entrada_hasta", date.today())

        # Botón
        pie = tk.Frame(c, bg=BLANCO)
        pie.grid(row=5, column=0, columnspan=2, sticky="we", pady=(18, 0))

        self._btn = tk.Label(
            pie, text="📥  Generar y descargar",
            bg=PRIMARIO, fg=BLANCO, font=(FUENTE, 10, "bold"),
            padx=20, pady=10, cursor="hand2")
        self._btn.pack(side="right")
        self._btn.bind("<Button-1>", lambda _e: self._generar())
        self._btn.bind("<Enter>",    lambda _e: self._btn.configure(bg="#1A3A6A"))
        self._btn.bind("<Leave>",    lambda _e: self._btn.configure(bg=PRIMARIO))

        # Área de resultado / estado
        self._lbl_estado = tk.Label(
            self, text="", bg=FONDO_APP, font=(FUENTE, 9), fg=GRIS_TEXTO,
            wraplength=700, justify="left")
        self._lbl_estado.pack(anchor="w", pady=(16, 0))

    def _campo_combo(self, padre, fila, col, etiq, valores, attr, ancho=24):
        tk.Label(padre, text=etiq, bg=BLANCO, fg=NEGRO_TEXTO,
                 font=(FUENTE, 9)).grid(row=fila, column=col, sticky="w",
                                        padx=(0, 16) if col == 0 else 0)
        mc, combo = combobox_redondeado(padre, valores, ancho_caracteres=ancho)
        mc.grid(row=fila+1, column=col, sticky="w", pady=(4, 14),
                padx=(0, 16) if col == 0 else 0)
        setattr(self, attr, combo)

    def _campo_fecha(self, padre, fila, col, etiq, attr, valor_inicial):
        tk.Label(padre, text=etiq, bg=BLANCO, fg=NEGRO_TEXTO,
                 font=(FUENTE, 9)).grid(row=fila, column=col, sticky="w",
                                        padx=(0, 16) if col == 0 else 0)
        mc, selector = date_entry_redondeado(padre, ancho_caracteres=22)
        selector.set_date(valor_inicial)
        mc.grid(row=fila+1, column=col, sticky="w", pady=(4, 14),
                padx=(0, 16) if col == 0 else 0)
        setattr(self, attr, selector)

    # ── Lógica de generación ─────────────────────────────────────────────────
    def _generar(self):
        fecha_desde  = self.entrada_desde.get_date()
        fecha_hasta  = self.entrada_hasta.get_date()
        tipo_reporte = self.combo_tipo.get()
        formato      = "XLSX" if "xlsx" in self.combo_formato.get() else "PDF"

        # ── PASO 1: Validar rango de fechas ──────────────────────────────────
        if fecha_desde > fecha_hasta:
            self._set_estado(
                f"⚠  La fecha inicial ({fecha_desde}) no puede ser mayor "
                f"que la fecha final ({fecha_hasta}).",
                _ROJO)
            mostrar_error(
                self,
                f"La fecha inicial ({fecha_desde}) no puede ser mayor "
                f"que la fecha final ({fecha_hasta}).\n"
                "Corrija las fechas antes de continuar.",
                "Fechas inválidas")
            return

        # ── PASO 2: Verificar si existen datos CON los filtros ───────────────
        #    (SIN crear ningún archivo)
        self._set_estado("🔍  Verificando disponibilidad de datos…", _NARANJA)
        self.update_idletasks()

        try:
            tiene_datos, cantidad = self._reportes.verificar_datos(
                tipo_reporte, fecha_desde, fecha_hasta)
        except Exception as exc:
            self._set_estado(f"Error al verificar datos: {exc}", _ROJO)
            mostrar_error(self, f"Error al verificar datos:\n{exc}", "Error")
            return

        if not tiene_datos:
            # Sin datos → informar al usuario y detener TODO
            self._set_estado(
                "⚠  No se encontraron datos para los filtros seleccionados.\n"
                "Modifique el tipo de reporte o el rango de fechas e intente nuevamente.",
                _ROJO)
            mostrar_alerta(
                self,
                "No se encontraron datos para los filtros seleccionados.\n\n"
                "• Verifique que el rango de fechas sea correcto.\n"
                "• Compruebe que el tipo de reporte seleccionado tiene registros.\n\n"
                "El archivo NO fue creado.",
                "Sin resultados")
            return

        # ── PASO 3: Hay datos → abrir diálogo para elegir dónde guardar ──────
        from tkinter import filedialog
        ext   = ".xlsx" if formato == "XLSX" else ".pdf"
        tipos = [("Excel (.xlsx)", "*.xlsx")] if formato == "XLSX" \
                else [("PDF (.pdf)", "*.pdf")]
        nombre_base = tipo_reporte.lower().replace(" ", "_")

        ruta_destino = filedialog.asksaveasfilename(
            title="Guardar reporte como",
            defaultextension=ext,
            filetypes=tipos,
            initialfile=f"{nombre_base}{ext}")

        if not ruta_destino:
            # Usuario canceló el diálogo — no hacer nada
            self._set_estado("", _VERDE)
            return

        # ── PASO 4: Generar el archivo en la ubicación elegida ───────────────
        self._set_estado(f"⏳  Generando reporte con {cantidad} registro(s)…", _NARANJA)
        self.update_idletasks()

        try:
            ruta_temp = self._reportes.generar_reporte(
                tipo_reporte, formato, fecha_desde, fecha_hasta)
        except AccesoNoAutorizadoError as exc:
            self._set_estado("Error de acceso.", _ROJO)
            mostrar_error(self, str(exc), "Acceso denegado")
            return
        except Exception as exc:
            self._set_estado("Error al generar el reporte.", _ROJO)
            mostrar_error(self, str(exc), "Error al generar el reporte")
            return

        # ── PASO 5: Copiar al destino elegido ────────────────────────────────
        try:
            import shutil
            shutil.copy2(ruta_temp, ruta_destino)
        except Exception as exc:
            self._set_estado("Error al guardar el archivo.", _ROJO)
            mostrar_error(self, f"No se pudo guardar el archivo:\n{exc}", "Error")
            return

        self._set_estado(
            f"✓  Reporte guardado correctamente — {cantidad} registro(s) exportado(s).\n"
            f"Ubicación: {ruta_destino}",
            _VERDE)
        mostrar_ok(
            self,
            f"El reporte se generó y guardó correctamente.\n\n"
            f"Registros exportados: {cantidad}\n"
            f"Archivo: {os.path.basename(ruta_destino)}\n"
            f"Ubicación: {ruta_destino}",
            "Reporte guardado")

    def _set_estado(self, texto: str, color: str):
        self._lbl_estado.config(text=texto, fg=color)
