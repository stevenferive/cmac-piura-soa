# Proyecto 2 · Canal Digital del Cliente (CON02) — «Mi Caja»
App móvil para el socio. Es una **PWA instalable** (carpeta `public/`) empaquetada para **Android con Capacitor**.
Solo habla con el ESB (`/esb/v1`) usando *API key de aplicación + JWT de usuario*.

| Pantalla | Servicios que consume (vía ESB) |
|---|---|
| Entrada | `POST /auth/login` |
| Inicio | `GET /legado/posicion/{dni}` (core legado SOAP→JSON), `GET /solicitudes` |
| Solicitar | `GET /productos`, `POST /productos/simulaciones`, `POST /solicitudes` (formato app → canónico) |
| Mis créditos / detalle | `GET /solicitudes`, `/notificaciones`, `/desembolsos` (filtrados al socio) |
| Bitácora | muestra cada llamada: correlationId, servicio, transformaciones, latencia, curl equivalente |

## Probar sin Android (verificado)
Con el backend corriendo: abrir `http://127.0.0.1:8000/app/` (en Chrome: F12 → modo móvil). Instalable como PWA desde el menú del navegador.

## Generar el APK (NO verificado en el entorno de desarrollo)
**Opción A, sin instalar nada (recomendada):** en GitHub, pestaña **Actions → "Compilar APK (Mi Caja)" → Run workflow**. Al terminar, descargue el artefacto `mi-caja-debug-apk` (contiene `app-debug.apk`) y cópielo al celular.
**Opción B, en su PC con Android Studio:**
```bash
cd CanalDigitalCliente
npm install
npx cap add android
npx cap sync android
npx cap open android         # Android Studio: Build > Build APK(s)
```
* La app instalada usa por defecto el servidor publicado (constante `SERVIDOR_APK` en `public/js/api.js`) y se cambia en *Ajustes → Servidor*.
* Contra su PC (emulador): *Ajustes → Servidor* = `http://10.0.2.2:8000`; para HTTP en claro cambie `androidScheme` a `http` y agregue `"cleartext": true` en `server`.
* El origen de la app Android (`https://localhost`) ya está permitido en CORS.
