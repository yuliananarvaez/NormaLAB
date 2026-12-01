# NormaLAB 

Esta versión rediseña la interfaz de NormaLAB para una apariencia
moderna, limpia y profesional, **sin modificar la lógica de negocio**
(servicios, repositorios y reglas de validación se mantienen iguales).

## Dependencias

```
matplotlib   # gráficos del dashboard
tkcalendar   # selector de fecha (DateEntry)
Pillow       # carga y escalado del logo institucional
```

## Puesta en marcha

```bash
createdb normalab
psql -d normalab -f db/schema.sql      
export NORMALAB_DB_HOST=localhost
export NORMALAB_DB_NAME=normalab
export NORMALAB_DB_USER=normalab_app
export NORMALAB_DB_PASSWORD=tu_clave
pip install -r requirements.txt
python main.py    
```
