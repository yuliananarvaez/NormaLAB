"""
Pantalla "Log de auditoría": tabla con Fecha/Hora, Usuario, Rol,
Operación y Registro afectado, fiel al mockup. Solo lectura para el
rol Auditor (RNF-006). RF-020, RF-021, HU-003, HU-017.
"""
import tkinter as tk
from tkinter import ttk

from repositories.auditoria_repository import AuditoriaRepository
from ui.components.inputs import combobox_redondeado
from ui.theme import BLANCO, FONDO_APP, GRIS_TEXTO, NEGRO_TEXTO, crear_boton_outline

_NOMBRE_OPERACION = {
    "CREACION": "Creación", "EDICION": "Edición", "ELIMINACION": "Eliminación",
    "CONSULTA": "Consulta",
}


class PantallaAuditoria(tk.Frame):

    def __init__(self, master):
        super().__init__(master, bg=FONDO_APP, padx=28, pady=22)
        self._repo = AuditoriaRepository()
        self._construir_widgets()
        self._cargar()

    def _construir_widgets(self):
        tk.Label(self, text="Log de auditoría", font=("Georgia", 16, "bold"),
                  bg=FONDO_APP, fg=NEGRO_TEXTO).pack(anchor="w")
        tk.Label(self, text="Registro automático de todas las operaciones realizadas en el sistema.",
                  bg=FONDO_APP, fg=GRIS_TEXTO, font=("Georgia", 9)).pack(anchor="w", pady=(2, 14))

        barra = tk.Frame(self, bg=FONDO_APP)
        barra.pack(fill="x", pady=(0, 12))
        tk.Label(barra, text="Operación:", bg=FONDO_APP, fg=NEGRO_TEXTO,
                  font=("Georgia", 9)).pack(side="left", padx=(0, 8))
        marco_combo, self.combo_operacion = combobox_redondeado(
            barra, ["Todas"] + list(_NOMBRE_OPERACION.values()), ancho_caracteres=20)
        marco_combo.pack(side="left", padx=(0, 8))
        boton_filtrar = crear_boton_outline(barra, "Filtrar", comando=self._cargar)
        boton_filtrar.pack(side="left")

        marco_tabla = ttk.Frame(self, style="Tarjeta.TFrame")
        marco_tabla.pack(fill="both", expand=True)
        columnas = ("fecha", "operacion", "registro")
        self.tabla = ttk.Treeview(marco_tabla, columns=columnas, show="headings", height=16)
        encabezados = {"fecha": "Fecha/Hora", "operacion": "Operación",
                        "registro": "Registro"}
        anchos = {"fecha": 160, "operacion": 140, "registro": 520}
        for col in columnas:
            self.tabla.heading(col, text=encabezados[col])
            self.tabla.column(col, width=anchos[col])
        self.tabla.pack(fill="both", expand=True, padx=1, pady=1)

        tk.Label(self, text="Registro inmutable · Solo lectura para Auditor · Trazabilidad completa",
                  bg=FONDO_APP, fg=GRIS_TEXTO, font=("Georgia", 9)).pack(anchor="w", pady=(8, 0))

    def _cargar(self):
        self.tabla.delete(*self.tabla.get_children())
        seleccion = self.combo_operacion.get()
        tipo_operacion = None
        if seleccion != "Todas":
            tipo_operacion = next(
                (clave for clave, nombre in _NOMBRE_OPERACION.items() if nombre == seleccion), None)

        for registro in self._repo.listar(tipo_operacion=tipo_operacion):
            # Construir descripción amigable sin IDs internos
            desc_raw = registro["descripcion_registro"] or ""
            entidad  = registro["entidad_afectada"] or ""
            # Limpiar patrones "id=NNN" o solo un número como descripción
            import re as _re
            desc_limpia = _re.sub(r'id\s*=\s*\d+', '', desc_raw).strip(" ,.-")
            # Si la descripción quedó vacía o solo tiene el nombre de entidad, usar entidad legible
            if not desc_limpia or desc_limpia.isdigit():
                mapa_entidad = {
                    "norma": "Norma legal",
                    "accion_correctiva": "Acción correctiva",
                    "seguimiento_cumplimiento": "Seguimiento de cumplimiento",
                    "usuario": "Usuario del sistema",
                    "articulo_aplicable": "Artículo aplicable",
                }
                desc_limpia = mapa_entidad.get(entidad, entidad.replace("_", " ").capitalize())
            self.tabla.insert("", "end", values=(
                registro["fecha_hora"].strftime("%Y-%m-%d %H:%M"),
                _NOMBRE_OPERACION.get(registro["tipo_operacion"], registro["tipo_operacion"]),
                desc_limpia,
            ))
