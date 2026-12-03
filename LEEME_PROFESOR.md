# Cómo ejecutar el proyecto (3 pasos)

Requisitos: **Python 3.10 o superior** e internet solo para `pip install`. No hace falta instalar ninguna base de datos (usa SQLite y se crea sola con datos ficticios).

## Windows
1. Descomprima el zip y entre a la carpeta `ServiciosSOA`.
2. Haga doble clic en **`iniciar_windows.bat`** (crea el entorno, instala dependencias, ejecuta las 44 pruebas y levanta el servidor).
3. Abra el navegador en:
   * Portada: http://127.0.0.1:8000/
   * Portal de asesores (CON01): http://127.0.0.1:8000/asesores/
   * App móvil del socio (CON02): http://127.0.0.1:8000/app/
   * Salud: http://127.0.0.1:8000/health

## Linux / macOS
```bash
cd ServiciosSOA
./iniciar.sh            # o: python3 -m venv .venv && . .venv/bin/activate && pip install -r requirements.txt && uvicorn main:app --port 8000
```

## Usuarios de demostración (ficticios)
| Rol | Usuario | Clave | Canal |
|---|---|---|---|
| Asesor | `asesor1` | `Asesor#2026` | portal /asesores |
| Comité | `comite1` | `Comite#2026` | portal /asesores |
| Auditor (solo lectura) | `auditor1` | `Auditor#2026` | portal /asesores |
| Administrador | `admin1` | `Admin#2026` | portal /asesores |
| Socio | `41000001` | `Socio#0001` | app /app |

Para ver el sistema con volumen: con el servidor corriendo, en otra ventana `python scripts/cargar_datos_demo.py http://127.0.0.1:8000 150` (en Windows: `iniciar_windows.bat carga`).

## Dónde está cada cosa
* `docs/Proyecto_Final_CMACPiura_SOA.docx` (informe) y `docs/Sustentacion_Final_CMACPiura_SOA.pptx` (presentación).
* `docs/GUIA_LOCAL_PC.md`: guion de demostración y explicación de la arquitectura.
* Pruebas: `cd ServiciosSOA && pytest` (44). Evidencias: `ServiciosSOA/evidencias/`.
* Para reiniciar los datos: variable de entorno `SOA_RESET=1` o borrar `ServiciosSOA/*.db`.

Nota de honestidad: PostgreSQL, Docker y el APK están escritos pero no se verificaron en el entorno de desarrollo; todo lo demás se ejecuta como se describe arriba.

## Novedades v4
- Portal (admin1): **Monitor en vivo** (servicios, legado, % de éxito, trazas con enlaces), **Afiliaciones** (aprobar/rechazar), asistente virtual.
- App "Mi Caja": botón *Aún no soy socio: solicitar afiliación* → queda PENDIENTE → un asesor/admin la aprueba en el portal → la persona crea su cuenta.
- El servidor escucha en 0.0.0.0:8000: desde el celular (misma Wi-Fi) use http://IP-DE-LA-PC:8000/app/ (la IP sale de `ipconfig`).
