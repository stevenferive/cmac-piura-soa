# Guía paso a paso: implementar, desplegar, integrar y demostrar

## 1. Arquitectura en una vista
```
 Mesa de Créditos (CON01, web)      Mi Caja (CON02, móvil)
        │  API key + JWT                  │  API key + JWT
        └──────────────┬──────────────────┘
                 ESB-CMAC  /esb/v1  (autentica, autoriza por rol, transforma, correlaciona, audita, limita tasa)
        ┌──────┬───────┼───────┬───────┬───────┐        ┌──────────────────────────┐
      SRV01  SRV02   SRV03   SRV04   SRV05   SRV06       │ Adaptador JSON↔SOAP/XML  │→ Core legado (WSDL, simulado)
   (orquesta) clientes riesgo productos desembolsos notif.└──────────────────────────┘
                       └─────── BD compartida (SQLite / PostgreSQL), solo la toca el Proyecto 3 ───────┘
```
Los tres proyectos se conectan así: **los dos canales solo llaman al ESB por HTTP**; el ESB llama a los servicios y al adaptador legado; solo los servicios tocan la BD.

## 2. Implementar en local (Windows/Mac/Linux)
1. Instale Python 3.11+ (y Node 20+ solo si generará el APK).
2. `cd ServiciosSOA && pip install -r requirements.txt && pytest tests -q` → debe decir **44 passed**.
3. `uvicorn main:app --port 8000`.
4. `python scripts/evidencia_flujo.py http://127.0.0.1:8000 local` → **23/23**; `python scripts/benchmark.py http://127.0.0.1:8000 50` regenera `evidencias/benchmark_local.json`.
5. Variables útiles: `SOA_JWT_SECRET` (obligatoria en producción), `SOA_DB_PATH`, `DATABASE_URL`, `SOA_CORS_ORIGINS`, `SOA_RATE_LIMIT` (por minuto, 0 = sin límite), `SOA_RESET=1` (re-siembra).

## 3. Guion de demostración (10 minutos) — «cómo se llaman las APIs»
1. **Abra `/asesores/`** como `asesor1`. Observe la bitácora inferior: `POST /auth/login` y luego cada `GET`.
2. **Nueva solicitud** → Simular → Registrar. Una sola petición `POST /solicitudes`; la pantalla explica los 5 pasos de la orquestación (SRV02→SRV04→SRV01→SRV03→SRV06). Clic en la fila de la bitácora: correlationId, servicio, transformaciones, latencia y el `curl` equivalente.
3. **Abra `/app/`** (otra pestaña o el celular) como `41000002`. Pida un crédito: la app envía `{dniSocio, tipoCredito, importe, cuotas}`; en la bitácora se ve la transformación `solicitud_digital_a_canonico`. Vuelva al portal: la solicitud aparece con origen **CON02**.
4. En el portal, **Aprobar/Desembolsar** (si quedó en comité) → en la app, «Mis créditos» muestra el seguimiento y el aviso (SRV06) del mismo correlativo.
5. **Aislamiento**: en la bitácora de la app intente (consola del navegador) pedir una solicitud ajena → 404.
6. **Core legado**: ficha de un socio en el portal / Inicio de la app → viene de SOAP/XML (`/legacy/wsdl`). Entre como `admin1`, *Auditoría y KPI* → «Inyectar 1 falla»; consulte de nuevo: `intentos: 2`. «Inyectar 6 fallas»: respuesta degradada («dato de respaldo»). Todo queda en los eventos `LEGADO_*`.
7. **Auditoría** (`auditor1`): trazas con 401/403, eventos de negocio con usuario, KPI p50/p95. Un asesor que abra esa vista recibe 403.
8. **Catálogo de servicios**: qué servicios existen, versión, contrato y consumidores.
9. Swagger: `/docs` (ESB), `/srv/docs` (servicios), `/legacy/wsdl` (contrato SOAP).

## 4. Desplegar con Docker (local con PostgreSQL)
```bash
export SOA_JWT_SECRET="$(openssl rand -hex 32)"
docker compose up --build        # http://localhost:8000
```
*Estado: no construido en el entorno de desarrollo; si falla, copie el error y se corrige.*

## 5. Desplegar en Render (HTTPS + PostgreSQL)
1. Suba la carpeta del proyecto a un repositorio de GitHub (`git init`, `git add .`, `git commit`, `git push`).
2. En Render: **New + → Blueprint** → elija el repositorio; Render lee `render.yaml`, crea la BD PostgreSQL y el servicio web, y genera `SOA_JWT_SECRET`.
3. Cuando termine, abra `https://<su-servicio>.onrender.com/asesores/` y `/app/`. Verifique `/health` → `bd: postgresql`.
4. El plan gratuito «duerme» tras inactividad: la primera petición tarda; ábralo 1 minuto antes de exponer.
5. Tome capturas y **mida de nuevo** con `scripts/benchmark.py https://<su-servicio>.onrender.com` para reemplazar los «No medido» del informe por datos reales de la nube.

## 6. Generar la app Android
Ver `CanalDigitalCliente/README.md`. Resumen: `npm install` → `npx cap add android` → `npx cap sync android` → `npx cap open android` → *Build APK*. En el emulador la app usa `http://10.0.2.2:8000`; contra Render, configure la URL en *Ajustes → Servidor*. Sin instalar nada, la PWA se instala desde Chrome en el celular apuntando a la URL de Render.

## 7. Qué debe actualizar en el informe y el PPT antes de entregar
El informe y la sustentación actuales describen como **pendientes** cosas que esta versión ya cierra. Cámbielas solo después de reproducirlas en su equipo:
* Trazas sin autenticar → ahora protegidas por rol (pytest `test_auditoria_protegida`).
* Sin auditoría de negocio → `aud_eventos` (pytest `test_auditoria_registra_401_y_eventos_de_negocio`).
* Sin JWT / X-Cliente falsificable → JWT y cliente desde el token (`test_x_cliente_falsificado_no_tiene_efecto`).
* Sin portales/app → portal y app con capturas (agregue las suyas).
* Solo SQLite → PostgreSQL disponible, **pero declárelo «probado» solo si lo ejecuta**; igual para Docker, Render y APK.
* Hallazgo corregido durante esta versión: `GET /desembolsos` y `/notificaciones` del canal digital devolvían registros de otros socios; ahora se filtran de forma estricta (`test_socio_solo_ve_sus_notificaciones_y_desembolsos`). Es buen material para el capítulo de seguridad.
* Cifras nuevas del benchmark (autenticado): `evidencias/benchmark_local.json`.

## 8. Cómo evidencia cada tema del sílabo
| Tema del curso | Dónde se ve |
|---|---|
| Servicios, contratos y versionado | OpenAPI (`/srv/docs`), WSDL (`/legacy/wsdl`), catálogo con versión |
| Registro de servicios (UDDI) | `GET /esb/v1/catalogo` y vista «Catálogo» |
| Bus de servicios / mediación | `esb/gateway.py`, `routes.yaml`, bitácora |
| Orquestación vs coreografía | SRV01 orquesta; notificaciones son efecto lateral desacoplado |
| XML, SOAP, WSDL, JSON, transformación (XSLT-like) | `legacy/`, `esb/adaptador_legado.py`, `esb/transformaciones.py` |
| Integración hibrida con legado / B2B | Core legado simulado + adaptador |
| Excepciones y compensación | Reintento con espera creciente, degradación, `LEGADO_*` |
| Integridad de procesos | Máquina de estados (409), validaciones (422), `next_id` sin colisiones |
| Seguridad (authN/authZ, cifrado, trazabilidad) | JWT, roles, PBKDF2, CORS, CSP, rate limit, correlationId, auditoría |
| Gobierno / KPI | `/auditoria/resumen`, benchmark |
