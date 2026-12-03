@echo off
rem Windows: crea el entorno virtual, instala, corre las pruebas y levanta el servidor en http://127.0.0.1:8000
rem Para cargar 150 solicitudes de demo (con el servidor ya corriendo en otra ventana):  iniciar_windows.bat carga
cd /d "%~dp0"
if not exist .venv ( python -m venv .venv )
call .venv\Scripts\activate.bat
pip install -q -r requirements.txt pytest
if "%1"=="carga" ( python scripts\cargar_datos_demo.py http://127.0.0.1:8000 150 & goto :eof )
python -m pytest tests -q
uvicorn main:app --host 0.0.0.0 --port 8000
