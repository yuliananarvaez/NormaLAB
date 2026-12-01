@echo off
REM ============================================================
REM  Empaqueta NormaLAB como carpeta portable (PyInstaller --onedir)
REM  Ejecutar en Windows x64 desde esta carpeta (la de main.py).
REM  Requisito: la carpeta "pgsql" (binarios de PostgreSQL) junto a este archivo.
REM
REM  Correcciones v5.1:
REM   - Ya no se excluyen los .txt al copiar pgsql (initdb necesita
REM     share\sql_features.txt).
REM   - Antes de borrar dist\NormaLAB se apaga el PostgreSQL de pruebas que
REM     haya quedado encendido, y se verifica que la carpeta se pudo borrar.
REM ============================================================
setlocal
cd /d "%~dp0"

if not exist pgsql\bin\pg_ctl.exe (
  echo [ERROR] Falta pgsql\bin\pg_ctl.exe. Coloque aqui la carpeta pgsql de PostgreSQL.
  pause & exit /b 1
)
if not exist pgsql\share\sql_features.txt (
  echo [ERROR] La carpeta pgsql esta incompleta: falta pgsql\share\sql_features.txt.
  echo         Descargue de nuevo los binarios zip de PostgreSQL para Windows x64.
  pause & exit /b 1
)

if not exist .venv ( python -m venv .venv || (pause & exit /b 1) )
call .venv\Scripts\activate.bat
python -m pip install -r requirements.txt pyinstaller || (pause & exit /b 1)

REM Apagar un PostgreSQL de pruebas anterior que haya quedado encendido en dist
if exist "dist\NormaLAB\datos\pgdata\postmaster.pid" (
  echo Apagando PostgreSQL de una prueba anterior...
  "dist\NormaLAB\pgsql\bin\pg_ctl.exe" stop -D "dist\NormaLAB\datos\pgdata" -m fast -w -t 30 >nul 2>&1
)
taskkill /IM NormaLAB.exe /F >nul 2>&1

REM Un 'python main.py' abierto bloquearia la compilacion
if exist dist\NormaLAB rmdir /s /q dist\NormaLAB
if exist dist\NormaLAB (
  echo [ERROR] No se pudo borrar dist\NormaLAB: algun programa la tiene abierta.
  echo         Cierre NormaLAB, ejecute "taskkill /IM postgres.exe /F" y reintente.
  pause & exit /b 1
)

pyinstaller --noconfirm --clean --windowed --name NormaLAB ^
  --icon assets\normalab.ico ^
  --add-data "assets;assets" ^
  --add-data "db\schema.sql;db" ^
  --collect-all tkcalendar ^
  --hidden-import babel.numbers ^
  --hidden-import matplotlib.backends.backend_tkagg ^
  main.py || (pause & exit /b 1)

echo.
echo Copiando PostgreSQL portable (sin pgAdmin, StackBuilder, docs ni headers)...
robocopy pgsql dist\NormaLAB\pgsql /E /XD "pgAdmin 4" StackBuilder doc include /XF pgAdmin*.txt StackBuilder*.txt /NFL /NDL /NJH /NJS /NP >nul
if errorlevel 8 ( echo [ERROR] Fallo la copia de pgsql. & pause & exit /b 1 )
if not exist "dist\NormaLAB\pgsql\bin\pg_ctl.exe" (
  echo [ERROR] dist\NormaLAB\pgsql quedo incompleto: falta pgsql\bin\pg_ctl.exe.
  echo         Revise que el antivirus no lo haya bloqueado.
  pause & exit /b 1
)

echo.
echo ================================================================
echo  Listo. Carpeta para entregar: dist\NormaLAB
echo  Pruebe dist\NormaLAB\NormaLAB.exe (doble clic, sin terminal).
echo ================================================================
pause
endlocal
