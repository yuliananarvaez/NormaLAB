"""
Punto de entrada de NormaLAB.
"""
import logging
import os
import sys
import threading

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

from config.settings import APP_CONFIG  # noqa: E402
from db.connection import init_pool, close_pool  # noqa: E402
from db.servidor_local import ServidorLocal, ServidorLocalError  # noqa: E402
from utils.instancia_unica import InstanciaUnica  # noqa: E402
from utils import paths  # noqa: E402


def configurar_logging():
    os.makedirs(APP_CONFIG.log_dir, exist_ok=True)
    handlers = [logging.FileHandler(os.path.join(APP_CONFIG.log_dir, "normalab.log"),
                                    encoding="utf-8")]
    if sys.stderr is not None:          # en el .exe sin consola no hay stderr
        handlers.append(logging.StreamHandler())
    logging.basicConfig(level=logging.INFO,
                        format="%(asctime)s [%(levelname)s] %(name)s: %(message)s",
                        handlers=handlers)


def mostrar_error_fatal(mensaje: str) -> None:
    """En el .exe (sin consola) el error debe verse en una ventana."""
    try:
        import tkinter as tk
        from tkinter import messagebox
        raiz = tk.Tk()
        raiz.withdraw()
        messagebox.showerror("NormaLAB", mensaje)
        raiz.destroy()
    except Exception:
        print(f"Error: {mensaje}")


def iniciar_servidor_con_aviso(servidor: ServidorLocal) -> None:
    """Enciende la base de datos mostrando una ventanita de 'preparando'.

    La primera vez puede tardar más de un minuto; sin aviso parecería colgada.
    El trabajo pesado corre en un hilo y la ventana se mantiene viva.
    """
    import tkinter as tk
    from tkinter import ttk

    resultado = {}

    def tarea():
        try:
            servidor.iniciar()
        except Exception as exc:  # se reporta en el hilo principal
            resultado["error"] = exc

    hilo = threading.Thread(target=tarea, daemon=True)

    raiz = tk.Tk()
    raiz.title("NormaLAB")
    raiz.resizable(False, False)
    ancho, alto = 420, 130
    raiz.geometry(f"{ancho}x{alto}+{(raiz.winfo_screenwidth()-ancho)//2}"
                  f"+{(raiz.winfo_screenheight()-alto)//2}")
    tk.Label(raiz, text="Preparando NormaLAB…", font=("Segoe UI", 13, "bold")).pack(pady=(18, 4))
    tk.Label(raiz, text="La primera vez puede tardar un par de minutos.\nNo cierre esta ventana.",
             font=("Segoe UI", 9)).pack()
    barra = ttk.Progressbar(raiz, mode="indeterminate", length=340)
    barra.pack(pady=12)
    barra.start(12)
    raiz.protocol("WM_DELETE_WINDOW", lambda: None)   # no se puede cerrar a mitad

    def revisar():
        if hilo.is_alive():
            raiz.after(150, revisar)
        else:
            barra.stop()
            raiz.destroy()

    hilo.start()
    raiz.after(150, revisar)
    raiz.mainloop()

    if "error" in resultado:
        raise resultado["error"]


def main():
    configurar_logging()
    logger = logging.getLogger("normalab.main")

    instancia = InstanciaUnica()
    if not instancia.adquirir():
        mostrar_error_fatal("NormaLAB ya está abierto en este equipo.\n"
                            "Búsquelo en la barra de tareas.")
        sys.exit(0)

    servidor = None
    try:
        # En el .exe la base de datos SIEMPRE es el PostgreSQL portable que va
        # en la carpeta pgsql. Si falta, no se intenta usar otro PostgreSQL
        # del equipo (eso producía errores confusos en el PC del cliente).
        if paths.esta_empaquetado() and not ServidorLocal.disponible():
            ruta_pg = paths.carpeta_pg_bin()
            logger.error("Falta el PostgreSQL portable: no existe %s",
                         os.path.join(ruta_pg, "pg_ctl.exe"))
            mostrar_error_fatal(
                "No se encontró la base de datos de NormaLAB.\n\n"
                "Falta la carpeta 'pgsql' (o su contenido) junto a NormaLAB.exe:\n"
                f"{ruta_pg}\n\n"
                "Copie de nuevo la carpeta NormaLAB COMPLETA (NormaLAB.exe, "
                "_internal y pgsql). Si la carpeta pgsql está pero incompleta, "
                "revise que el antivirus no haya puesto en cuarentena pg_ctl.exe.")
            sys.exit(1)

        if ServidorLocal.disponible():
            servidor = ServidorLocal()
            try:
                iniciar_servidor_con_aviso(servidor)
            except Exception as exc:
                logger.error("No se pudo iniciar la base de datos local: %s", exc)
                mostrar_error_fatal(
                    "No fue posible iniciar la base de datos de NormaLAB.\n\n"
                    "Si el problema continúa, envíe la carpeta 'logs' a soporte.")
                servidor.detener()
                sys.exit(1)

        try:
            init_pool()
        except ConnectionError as exc:
            logger.error(str(exc))
            mostrar_error_fatal(str(exc))
            sys.exit(1)

        try:
            from ui.main_window import VentanaPrincipal
            app = VentanaPrincipal()
            app.mainloop()
        finally:
            close_pool()
    finally:
        if servidor:
            servidor.detener()
        instancia.liberar()


if __name__ == "__main__":
    try:
        main()
    except SystemExit:
        raise
    except Exception:
        logging.getLogger("normalab.main").exception("Error inesperado al iniciar NormaLAB")
        mostrar_error_fatal(
            "Ocurrió un error inesperado en NormaLAB.\n\n"
            "Si el problema continúa, envíe la carpeta 'logs' a soporte.")
        sys.exit(1)
