# Guía para correr y demostrar todo en su PC (sin enlaces, sin nube)

## 0. Qué arquitectura es (en una página)
Es una **arquitectura orientada a servicios (SOA) con un bus de servicios ligero (ESB) e integración híbrida**:

* **Orientada a servicios:** la lógica de negocio está en 6 servicios independientes con contrato (SRV01 Solicitudes, SRV02 Clientes, SRV03 Riesgo, SRV04 Productos, SRV05 Desembolsos, SRV06 Notificaciones). Se llaman entre sí **solo por su API**, nunca por la base de datos de otro.
* **Bus de servicios (ESB-CMAC):** todo consumidor pasa por `/esb/v1`. El bus autentica (API key de aplicación + JWT de usuario), autoriza por rol, enruta según `esb-config/routes.yaml`, **transforma** mensajes (formato de la app → modelo canónico), correlaciona (`correlationId`), audita y limita la tasa. Es un ESB **ligero y académico** escrito en FastAPI, no un producto comercial (MuleSoft, WSO2); dígalo así en la sustentación.
* **Integración híbrida:** convive lo moderno (REST/JSON) con un **core legado simulado en SOAP/XML** (`/legacy/wsdl`). El bus traduce JSON ⇄ SOAP/XML, reintenta con espera creciente y, si el legado cae, responde con el último dato bueno marcado como "degradado".
* **Orquestación:** SRV01 coordina el proceso «registrar solicitud» (SRV02 → SRV04 → registro → SRV03 → SRV06). Es la parte de BPM↔SOA del curso. Las notificaciones son un efecto lateral desacoplado.
* **Tres proyectos:** Proyecto 1 = canal de asesores (web), Proyecto 2 = canal digital del socio (app móvil/PWA), Proyecto 3 = ESB + servicios + core legado + base de datos.

### Sobre «las bases de datos» (para no declarar de más)
Hay **una sola base física** (SQLite en su PC, PostgreSQL en la nube) separada en **tres dominios lógicos por prefijo de tabla**: *Core de negocio simulado* (`cli_ prd_ sol_ rsk_ des_ ntf_`), *Identidad y acceso* (`seg_`) y *Administración y auditoría* (`aud_`). La pantalla **Base de datos** del portal lo muestra. No diga que son tres servidores distintos: no lo son.

## 1. Instalar y arrancar en su PC
Requisitos: Python 3.11 o superior (python.org; en Windows marque «Add Python to PATH»).
1. Descomprima el zip. Abra una terminal en la carpeta `ServiciosSOA`.
2. **Windows:** doble clic en `iniciar_windows.bat` (o ejecútelo desde la terminal). **Linux/Mac:** `./iniciar.sh`.
   Hace: crea el entorno virtual, instala dependencias, **corre las 44 pruebas** y levanta el servidor.
3. Cuando vea `Uvicorn running on http://127.0.0.1:8000`, abra:
   * Página de inicio: http://127.0.0.1:8000
   * Portal de asesores: http://127.0.0.1:8000/asesores/
   * App móvil: http://127.0.0.1:8000/app/ (en Chrome, F12 → icono de celular para verla como móvil)
4. **Cargar datos de demostración** (otra terminal, con el servidor corriendo): `iniciar_windows.bat carga` (o `./iniciar.sh carga`). Crea 24 socios y 150 solicitudes con comité y desembolsos, usando solo la API (≈6 peticiones por segundo; no satura). Tarda cerca de 1 minuto.
5. La base queda en `ServiciosSOA/cmac_soa.db`. Para empezar de cero, detenga el servidor y borre ese archivo (o use `SOA_RESET=1`).

## 2. Respaldo (backup) y restauración
```bash
cd ServiciosSOA
python scripts/backup.py respaldar            # copia consistente de la base -> carpeta backups/
python scripts/backup.py exportar             # JSON con todas las tablas (claves enmascaradas) para adjuntar como evidencia
python scripts/backup.py restaurar backups/cmac_soa_AAAAmmdd_HHMMSS.db     # con el servidor detenido
```
Además guarde: el zip del proyecto, la carpeta `ServiciosSOA/evidencias/` y capturas de pantalla. Con PostgreSQL el script usa `pg_dump`/`psql` (deben estar instalados).

## 3. Guion de demostración local (15 minutos), paso a paso
Abra el portal y, a la derecha de cada paso, tenga a mano la **bitácora de integración** (barra inferior).
1. **Arquitectura:** muestre http://127.0.0.1:8000/inicio/ y explique los 3 proyectos con la sección 0 de esta guía.
2. **Inicio de sesión y base de datos:** entre como `admin1` (clave `Admin#2026`). Vaya a **Seguridad y accesos**: cuentas, algoritmo (PBKDF2-SHA256), último acceso, accesos fallidos, y la **matriz de permisos por rol**. Luego **Base de datos** → abra `seg_usuarios` (la clave aparece enmascarada) y `aud_eventos` (cada `LOGIN_OK` con IP y navegador).
3. **Registro de una persona nueva:** abra la app móvil → «¿Primera vez? Crear cuenta». Escriba DNI `41000003`, y una clave débil (`abc`): el contador muestra los caracteres y las reglas incumplidas. Luego `Chira#Agro2026`. Al entrar, vuelva a **Seguridad y accesos** → «Accesos y cambios recientes»: aparecen `REGISTRO_RECHAZADO` (con solo la longitud, nunca la clave), `USUARIO_REGISTRADO` y `LOGIN_OK`. En **Base de datos → seg_usuarios** aparece la fila nueva con el hash.
4. **Permisos:** con la app, el socio no puede evaluar riesgo. Muestre en el portal (auditor) el evento `ACCESO_DENEGADO` con método, ruta y motivo.
5. **Flujo de negocio:** como `asesor1`, **Nueva solicitud** → Simular → Registrar. Explique los 5 pasos de la orquestación y abra la fila de la bitácora (correlationId, servicio, transformaciones, `curl`). Pida un crédito desde la app: se ve `solicitud_digital_a_canonico`.
6. **Legado y resiliencia:** ficha de un socio (SOAP→JSON). Como `admin1`, **Auditoría y KPI** → «Inyectar 1 falla»: el reintento aparece (`intentos: 2`); con 6 fallas, la respuesta degradada.
7. **Volumen:** tras cargar los 150 casos, muestre **Auditoría y KPI** (p50/p95, peticiones por servicio, solicitudes por estado) y **Base de datos** (cientos de filas en `aud_operaciones` y `aud_eventos`).
8. **Calidad:** ejecute `python -m pytest tests -q` en vivo (44 pruebas) y `python scripts/evidencia_flujo.py http://127.0.0.1:8000 local` (23/23).

Usuarios: `asesor1 / Asesor#2026`, `comite1 / Comite#2026`, `auditor1 / Auditor#2026`, `admin1 / Admin#2026`; socios `41000001 / Socio#0001`, `41000002 / Socio#0002`, `41000004 / Socio#0004`.

## 4. Local, nube y celular: tres formas de demostrar lo mismo
| Forma | Cómo | Cuándo |
|---|---|---|
| Local | Sección 1 | Siempre disponible, sin internet. Es su plan A |
| Nube | Render (guía de despliegue), base PostgreSQL | Para mostrar HTTPS y PostgreSQL. Plan B |
| Celular | PWA instalada desde Chrome, o APK | Para mostrar la app en un teléfono real |

APK: en GitHub, pestaña **Actions → «Compilar APK (Mi Caja)» → Run workflow**; descargue `app-debug.apk` y cópielo al teléfono (permita «instalar apps desconocidas»). *Este flujo está escrito pero no pude ejecutarlo; si falla, envíe el log.*
**Play Store público:** no lo recomiendo para este proyecto. Exige cuenta de desarrollador (pago único), paquete firmado (AAB), política de privacidad, y para apps de préstamos Google pide acreditar autorización financiera; una app bancaria simulada probablemente sería rechazada. Alternativas válidas: la **prueba interna** de Play Console (hasta 100 testers por correo) o instalar el APK directamente. En la sustentación diga «distribuible como APK/PWA; publicación en Play Store fuera de alcance académico».

## 5. En qué está fallando hoy (lo que debe corregir antes de entregar)
1. **El informe y la PPT están atrasados respecto del sistema.** Todavía dicen «sin JWT», «trazas sin autenticar», «sin portales» y «solo SQLite». Eso ya no es cierto y **un docente que compare informe y demo lo notará**. Hay que actualizar los capítulos 5.2, 5.9, 6.6, 6.7, 6.8 y 6.12 y agregar capturas.
2. **No declare como probado lo que no ejecutó:** PostgreSQL, Docker y Render solo valen como evidencia si usted los corre y captura `/health` con `"bd":"postgresql"`; el APK solo si lo instala.
3. **Una sola versión en GitHub:** `main` tiene la versión anterior (APF3) y `final-soa-v2` la final. Decida cuál se evalúa para que informe, repositorio y demo coincidan.
4. **No exagere «bases de datos»:** una base física con tres dominios lógicos (sección 0).
5. **El ESB es ligero y académico;** el core legado es **simulado**; las notificaciones son **simuladas**; los datos son **ficticios**. Dígalo usted antes de que lo pregunten.
6. **Rúbrica:** no encuentro el texto de la rúbrica del proyecto final en los archivos de esta sesión (solo los pesos: 20 % + 20 % + 20 % de las APF y 40 % del proyecto). Envíemela y hago la tabla punto por punto contra evidencia concreta.

## 6. Qué tema del curso demuestra cada pieza
| Tema del curso | Dónde se demuestra |
|---|---|
| Servicios, contratos, versionado | `/srv/docs` (OpenAPI), `/legacy/wsdl`, catálogo con versiones |
| Registro de servicios (tipo UDDI) | Portal → Catálogo de servicios |
| ESB y mediación | `esb/gateway.py`, `routes.yaml`, bitácora de integración |
| BPM ↔ SOA, orquestación | Nueva solicitud: los 5 pasos de SRV01 |
| XML, SOAP, WSDL, JSON, transformación | Core legado + adaptador; `solicitud_digital_a_canonico` |
| Excepciones y compensación | Reintento y respuesta degradada del legado; estado 409/422 |
| Seguridad (authN/authZ, trazabilidad) | JWT, roles, política de clave, `ACCESO_DENEGADO`, auditoría |
| Calidad y KPI | 44 pruebas, benchmark, tablero de auditoría |
