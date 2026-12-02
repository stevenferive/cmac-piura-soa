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

## Generar el APK (NO verificado en el entorno de desarrollo: requiere Android Studio)
```bash
cd CanalDigitalCliente
npm install
npx cap add android          # crea la carpeta android/ (una sola vez)
npx cap sync android
npx cap open android         # Android Studio: Build > Build APK(s)
```
* Emulador contra el backend local: URL del servidor `http://10.0.2.2:8000` (ya es el valor por defecto dentro de la app).
* Backend en Render (HTTPS): cambiar en `capacitor.config.json` `androidScheme` a `https`, quitar `cleartext`, y escribir la URL de Render en *Ajustes → Servidor*. Agregar `https://localhost` a `SOA_CORS_ORIGINS`.
