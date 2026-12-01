"""
Garantiza que solo haya una copia de NormaLAB abierta por equipo.

Se reserva un puerto local fijo mientras la aplicación vive. Si el puerto ya
está tomado, otra copia está abierta. Esto permite que la copia que arranca el
servidor de base de datos sea siempre la única responsable de apagarlo.
"""
import socket

PUERTO_BLOQUEO = 54399


class InstanciaUnica:

    def __init__(self):
        self._sock = None

    def adquirir(self) -> bool:
        s = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
        try:
            s.bind(("127.0.0.1", PUERTO_BLOQUEO))
            s.listen(1)
        except OSError:
            s.close()
            return False
        self._sock = s
        return True

    def liberar(self) -> None:
        if self._sock is not None:
            self._sock.close()
            self._sock = None
