# CMAC Piura · Solución SOA (versión final)
Curso Arquitectura Orientada al Servicio · UTP 2026 · Steven Febre Rivera (U20311300). **Prototipo académico con datos ficticios** (no es un sistema de CMAC Piura ni de ninguna entidad).

| Proyecto | Carpeta | Rol | URL local |
|---|---|---|---|
| 1 | `CanalAsesoresNegocios/` | CON01 · portal «Mesa de Créditos» | http://127.0.0.1:8000/asesores/ |
| 2 | `CanalDigitalCliente/` | CON02 · app móvil «Mi Caja» (PWA + Android/Capacitor) | http://127.0.0.1:8000/app/ |
| 3 | `ServiciosSOA/` | ESB-CMAC + SRV01–SRV06 + core legado SOAP simulado + BD | http://127.0.0.1:8000 (`/docs`, `/srv/docs`, `/legacy/wsdl`) |

> **Profesor/a:** lea primero `LEEME_PROFESOR.md` (3 pasos para ejecutar, sin instalar bases de datos).

## Arranque rápido (3 comandos)
```bash
cd ServiciosSOA
pip install -r requirements.txt
uvicorn main:app --port 8000        # crea la BD SQLite con datos ficticios si no existe
```
Abra `/asesores/` y `/app/`, entre con un usuario de demostración (botones en la pantalla de acceso) y abra la **bitácora de integración**.

## Novedades v4
* **Monitor en vivo** (portal, rol admin): servicios SRV01–SRV06, estado del core legado, % de éxito y trazas recientes con enlaces.
* **Afiliaciones:** una persona nueva solicita ser socio desde la app «Mi Caja»; queda PENDIENTE hasta que un asesor/admin la aprueba; luego crea su cuenta.
* **Asistente virtual** (chat) en el portal y en la app.
* El servidor escucha en `0.0.0.0:8000` para abrir la app desde el celular en la misma Wi-Fi (`http://IP-DE-LA-PC:8000/app/`).
* Demo: `admin1/Admin#2026`, `asesor1/Asesor#2026`, `auditor1/Auditor#2026`, socio `41000001/Socio#0001`.
* Pendiente de verificar: PostgreSQL en Render, build de Docker, instalación del APK en un teléfono real.

## Qué hay de nuevo en esta versión (todo verificado)
* Autenticación en dos capas: API key de aplicación + JWT de usuario (HS256, claves PBKDF2); roles asesor / auditor / admin / socio.
* El `clienteId` del socio sale **del token**, no de un header; aislamiento por socio en solicitudes, desembolsos y notificaciones.
* Auditoría: trazas técnicas (incluye 401/403/429) + eventos de negocio con usuario y correlationId; endpoints protegidos por rol; KPI p50/p95.
* Catálogo de servicios (registro tipo UDDI) y **core legado SOAP/XML** con WSDL, adaptador JSON↔XML, reintento con espera creciente, degradación controlada y bloqueo XXE.
* Límite de tasa, bloqueo de intentos de login, CORS por lista blanca, cabeceras de seguridad, CSP en los portales.
* Base de datos con dos motores: SQLite (por defecto) y PostgreSQL (`DATABASE_URL`; requiere `pip install -r requirements-postgres.txt`).
* Dockerfile, `docker-compose.yml` (con PostgreSQL) y `render.yaml`.
* Registro de cuenta con política de contraseña, pantallas de Seguridad y de Base de datos (solo lectura, claves enmascaradas), eventos de acceso (`LOGIN_*`, `ACCESO_DENEGADO`, `USUARIO_REGISTRADO`).
* Paleta azul/celeste propia, página de inicio en `/`, carga de 150 solicitudes (`scripts/cargar_datos_demo.py`), respaldo (`scripts/backup.py`) y workflow para compilar el APK en GitHub.
* 47 pruebas automáticas (`pytest`), evidencia de flujo 23/23 y benchmark regenerados.

## Verificado y no verificado (honestidad ante todo)
| Elemento | Estado |
|---|---|
| ESB, servicios, auth, auditoría, legado, portales, PWA | **Verificado**: pytest 44/44, flujo 23/23, Playwright (escritorio y Pixel 7 emulado) sin errores de consola |
| PostgreSQL (`DATABASE_URL`) | Código escrito; **no probado** (no había servidor PostgreSQL en el entorno de desarrollo) |
| Docker / docker-compose / Render | Archivos escritos; **no construidos ni desplegados** aquí |
| APK Android (Capacitor) | Proyecto configurado; **no compilado** (sin Android SDK). La PWA sí está verificada |
| Informe y PPT (`docs/`) | **Actualizados** a esta versión (23 casos, 44 pruebas, JWT, auditoría, legado, capturas); marcan igualmente lo no verificado |

**Para correr y demostrar en su PC: `docs/GUIA_LOCAL_PC.md`** · Despliegue: `docs/GUIA_Implementacion_Despliegue_Integracion.md` · Alineación a normas: `docs/ALINEACION_ISO.md`.
