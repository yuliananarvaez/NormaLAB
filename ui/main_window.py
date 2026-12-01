"""
Ventana principal de NormaLAB — rediseño v4.
Layout: topbar (azul) sobre [sidebar cream | contenido blanco].
Sin líneas divisorias, sin separadores: la diferencia de color
entre #F5F4ED (sidebar) y #FFFFFF (contenido) es suficiente.
"""
import os
import tkinter as tk
from tkinter import messagebox

from config.settings import APP_CONFIG
from services.accion_service import AccionCorrectivaService
from services.auth_service import AuthService, CredencialesInvalidasError
from services.cumplimiento_service import CumplimientoService
from services.norma_service import NormaService
from services.reporte_service import ReporteService
from ui.components.sidebar import BarraLateral
from ui.components.topbar import BarraSuperior
from ui.screens.acciones_screen import PantallaAcciones
from ui.screens.auditoria_screen import PantallaAuditoria
from ui.screens.login_screen import PantallaLogin
from ui.screens.configuracion_screen import PantallaConfiguracion
from ui.screens.cumplimiento_screen import PantallaCumplimiento
from ui.screens.dashboard_screen import PantallaDashboard
from ui.screens.normas_screen import PantallaNormas
from ui.screens.reportes_screen import PantallaReportes
from ui.theme import FONDO_APP, GRIS_FONDO, PRIMARIO, SIDEBAR_BG, aplicar_tema

try:
    from PIL import Image, ImageTk
    _PIL = True
except ImportError:
    _PIL = False


class VentanaPrincipal(tk.Tk):

    def __init__(self):
        super().__init__()
        self.title("NormaLAB – Gestión de Cumplimiento SG-SST")
        self.geometry("1280x760")
        self.minsize(1100, 680)
        aplicar_tema(self)
        self.configure(bg=GRIS_FONDO)
        self._establecer_icono()

        self._auth     = AuthService()
        self._normas   = NormaService(self._auth)
        self._cumplim  = CumplimientoService(self._auth)
        self._acciones = AccionCorrectivaService(self._auth)
        self._reportes = ReporteService(self._auth)

        self._contenedor = tk.Frame(self, bg=GRIS_FONDO)
        self._contenedor.pack(fill="both", expand=True)

        self._iniciar()

    def _establecer_icono(self):
        if not _PIL or not os.path.exists(APP_CONFIG.logo_path):
            return
        try:
            img = Image.open(APP_CONFIG.logo_path)
            self._icono = ImageTk.PhotoImage(img)
            self.iconphoto(True, self._icono)
        except Exception:
            pass

    # ── arranque ─────────────────────────────────────────────────────────────
    def _iniciar(self):
        # Siempre mostrar login con usuario y contraseña
        for w in self._contenedor.winfo_children():
            w.destroy()
        login = PantallaLogin(self._contenedor, self._auth, self._montar_interfaz)
        login.pack(fill="both", expand=True)

    def _limpiar(self):
        for w in self._contenedor.winfo_children():
            w.destroy()

    # ── interfaz principal ───────────────────────────────────────────────────
    def _montar_interfaz(self, usuario):
        self._limpiar()
        self._usuario = usuario

        # 1. Topbar (azul, ancho completo)
        topbar = BarraSuperior(self._contenedor, usuario.nombre_rol,
                                on_cerrar_sesion=self._cerrar_sesion)
        topbar.pack(fill="x", side="top")

        # 2. Cuerpo: sidebar + panel de contenido
        cuerpo = tk.Frame(self._contenedor, bg=GRIS_FONDO)
        cuerpo.pack(fill="both", expand=True)

        self._sidebar = BarraLateral(cuerpo, on_navegar=self._navegar)
        self._sidebar.pack(side="left", fill="y")

        # Divisor muy sutil entre sidebar y contenido
        tk.Frame(cuerpo, bg="#DDD9D0", width=1).pack(side="left", fill="y")

        self._panel = tk.Frame(cuerpo, bg=FONDO_APP)
        self._panel.pack(side="left", fill="both", expand=True)

        # Permisos según rol
        if self._auth.es_auditoria():
            # Auditor: acceso a todos los módulos EXCEPTO Auditoría y Configuración
            self._sidebar.ocultar_items(["auditoria", "configuracion"])

        self._navegar("dashboard")

    def _limpiar_panel(self):
        for w in self._panel.winfo_children():
            w.destroy()

    def _cerrar_sesion(self):
        """Cierra la sesión y vuelve a la pantalla de login."""
        self._auth.cerrar_sesion()
        self._limpiar()
        self._iniciar()

    def _navegar(self, clave: str):
        self._sidebar.marcar_activo(clave)
        self._limpiar_panel()

        solo_lectura = self._auth.es_auditoria()

        if clave == "dashboard":
            p = PantallaDashboard(self._panel, self._normas, self._usuario)
        elif clave == "normas":
            p = PantallaNormas(self._panel, self._normas,
                               solo_lectura=solo_lectura)
        elif clave == "cumplimiento":
            p = PantallaCumplimiento(self._panel, self._normas, self._cumplim,
                                     solo_lectura=solo_lectura)
        elif clave == "acciones":
            p = PantallaAcciones(self._panel, self._normas, self._acciones,
                                 solo_lectura=solo_lectura)
        elif clave == "reportes":
            p = PantallaReportes(self._panel, self._reportes)
        elif clave == "auditoria":
            p = PantallaAuditoria(self._panel)
        elif clave == "configuracion":
            p = PantallaConfiguracion(self._panel, self._usuario)
        else:
            return

        p.pack(fill="both", expand=True)
