# NormaLAB portable — guía 

## Cómo funciona
`NormaLAB.exe` trae su propio PostgreSQL (carpeta `pgsql/`). Al abrir la aplicación se enciende solo (mostrando "Preparando NormaLAB…" la primera vez),
escucha únicamente en 127.0.0.1 y al cerrar la aplicación se apaga.

    NormaLAB/
      NormaLAB.exe
      config.ini      <- se crea solo (puerto y clave generada)
      pgsql/          <- binarios de PostgreSQL (no se tocan)
      datos/pgdata/   <- la base de datos
      reportes/       <- reportes PDF/Excel generados
      logs/           <- normalab.log y postgres.log

Para llevarse todo a otro computador: cerrar NormaLAB y copiar la carpeta
completa (incluido config.ini). Solo Windows x64. Solo una copia abierta a la vez.

## Probar desde el código fuente
1. Poner la carpeta `pgsql` (binarios PostgreSQL 16, EnterpriseDB) junto a main.py.
2. `pip install -r requirements.txt` y `python main.py`.

## Generar el .exe
Doble clic en `build.bat` (o `.\build.bat` en la terminal). Resultado: `dist\NormaLAB`.
Esa carpeta es la que se comprime y se entrega.
