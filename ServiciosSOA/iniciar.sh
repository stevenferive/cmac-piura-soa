#!/usr/bin/env bash
# Linux/Mac: entorno virtual + pruebas + servidor en http://127.0.0.1:8000     (cargar datos de demo: ./iniciar.sh carga)
cd "$(dirname "$0")"
[ -d .venv ] || python3 -m venv .venv
. .venv/bin/activate && pip install -q -r requirements.txt pytest
if [ "$1" = "carga" ]; then python scripts/cargar_datos_demo.py http://127.0.0.1:8000 150; exit; fi
python -m pytest tests -q && uvicorn main:app --host 0.0.0.0 --port 8000
