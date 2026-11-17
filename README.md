# CMAC Piura · SOA híbrida · APF3 (demo académico)

Demo ejecutable de una **Arquitectura Orientada a Servicios híbrida** para la gestión de solicitudes de crédito y atención omnicanal:
**core financiero legado (SOAP/XML)** + **API Gateway/ESB** + **servicios SOA REST/JSON (SRV01–SRV06)** + **dos canales consumidores** (Fénix y Caja Piura App) + asistente **RICHI**.

> Proyecto académico (UTP · Arquitectura Orientada al Servicio). Datos 100 % ficticios. Sin afiliación oficial a CMAC Piura S.A.C.
> El core legado es una **simulación** basada en declaraciones públicas de la institución; no se accedió ni se analizó ningún sistema real.

## Arquitectura

```
 CON01 Fénix ─┐                      ┌── SRV01 Solicitudes (orquesta) ─┐
 CON02 App  ──┼─► API Gateway + ESB ─┼── SRV02 Clientes (AES-256-GCM)  ├─► BD empresarial (SQLite/WAL)
 CON03 RICHI ─┘   :8000              ├── SRV03 Riesgo                  │
   (REST/JSON · JWT · RBAC)         ├── SRV04 Productos/Cuentas ──ACL─┼─► Core legado SOAP :9000
                                     ├── SRV05 Desembolsos ────ACL────┘
                                     └── SRV06 Notificaciones
```

| Proceso | Puerto | Carpeta |
|---|---|---|
| API Gateway + ESB + canales web | 8000 | `cmac/gateway`, `cmac/esb`, `channels/` |
| Servicios SOA SRV01–SRV06 | 8001 (interno) | `cmac/services` |
| Core financiero legado (SOAP/XML) | 9000 (interno) | `legacy_core/` |

## Ejecutar (Windows / macOS / Linux)

Requisitos: **Python 3.10+** (probado en 3.12).

```bash
python -m venv .venv
.venv\Scripts\activate          # Windows   |   source .venv/bin/activate  (macOS/Linux)
pip install -r requirements.txt
python run_demo.py --reset      # --reset recrea la BD con datos de ejemplo
```

Abrir <http://127.0.0.1:8000/>

| Canal | URL | Usuario / clave |
|---|---|---|
| CON01 Fénix | /fenix/ | `asesor1 / Asesor#2026` · `analista1 / Analista#2026` · `comite1 / Comite#2026` |
| CON02 Caja Piura App | /app/ | `cliente1 / Cliente#2026` (o «Regístrate») |
| Observatorio | /consola/ | `admin / Admin#2026` |
| Swagger de servicios | http://127.0.0.1:8001/docs | — |

Con Docker: `docker compose up --build`.

## Guion de demostración (≈ 7 min)

1. **Observatorio → Arquitectura**: mostrar capas y estado en vivo (gateway, servicios, core, breaker).
2. **App → Regístrate** (con rostro): el cliente queda en BD. **Observatorio → Base de datos → `cli_clientes`**: DNI/teléfono/correo cifrados (`_enc`).
3. **App → Ver saldo**: REST/JSON hacia la app, **SOAP/XML hacia el core legado** (ACL). **Panel técnico** ⚙ muestra correlación, ruta ESB y servicio.
4. **App → Solicitar** (formato propio `{tipo, importe, cuotas}`): el ESB lo transforma al modelo canónico. Mostrar en **Trazas** que CON01 y CON02 reutilizan SRV01/SRV04.
5. **Fénix → Nueva solicitud** (DNI `70000003`): se ejecuta la orquestación SRV02→SRV04→SRV01→SRV03→SRV06 → `APROBADA`.
6. **Fénix → Desembolsar**: exige **token digital (TOTP)** → registra la operación en el core (`OP…`).
7. **Observatorio → «Simular caída del core»** → desembolsar otra solicitud ⇒ `PENDIENTE_CORE` (outbox) → restablecer → «Reintentar cola» ⇒ se desembolsa **sin duplicar**.
8. **Observatorio → Pruebas E2E → Ejecutar** (16 pruebas) y **Seguridad** (cadena de auditoría íntegra).

## Pruebas

```bash
# con el demo corriendo
PYTHONPATH=. pytest tests/test_e2e.py -q        # 27 pruebas
```
Postman: importar `docs/CMAC_Piura_SOA.postman_collection.json` (21 requests con tests). Contratos: `docs/openapi_servicios_SRV01-06.json`.

## Seguridad implementada

JWT HS256 (iss/aud/exp/jti) + refresh rotativo con detección de reutilización · RBAC en gateway **y** servicios · identidad por canal (API key de aplicación + perfil permitido) · AES-256-GCM por campo + índice ciego HMAC · enmascarado · step-up (TOTP RFC 6238 o rostro) · bloqueo por intentos y rate-limit · cabeceras CSP/XFO/nosniff · validación estricta (Pydantic) · idempotencia · circuit breaker/reintentos/outbox · auditoría con cadena de hashes.

## Limitaciones conocidas (honestas)

- **Biometría facial = demo** (OpenCV Haar + plantilla LBP + prueba de vida por 2 fotogramas). En producción usar proveedor certificado (ISO 30107-3) detrás de la misma interfaz (`cmac/security/face.py`).
- **SQLite** y secretos autogenerados en `data/`: en producción PostgreSQL + gestor de secretos (Vault/KMS) + HTTPS/mTLS.
- BD compartida con esquemas lógicos (como en APF2): válido en SOA; la evolución natural es *database-per-service*.
- Tokens en `sessionStorage` por simplicidad; en producción cookies `HttpOnly` + `SameSite`.
- No es un ESB comercial: ESB ligero propio, suficiente para demostrar los patrones.

## Subir a GitHub

```bash
git init && git add . && git commit -m "APF3: SOA híbrida CMAC Piura"
git branch -M main
git remote add origin https://github.com/<usuario>/cajapiura-soa-apf3.git
git push -u origin main
```
`.github/workflows/ci.yml` ejecuta las pruebas en cada *push*. **Vercel** sirve sitios estáticos/serverless; este demo necesita procesos Python persistentes → desplegar con Docker en Render/Railway/Fly.io o una VM.


## Verificación del APF3 (evidencias reproducibles)

```bash
python run_demo.py --reset                  # core :9000, servicios :8001, gateway :8000
python scripts/verificar_vivo.py            # 38 casos en vivo -> docs/evidencias/resultados_vivo.json
newman run docs/CMAC_Piura_SOA.postman_collection.json --reporters cli,json --reporter-json-export docs/newman_resultado.json
python -m pytest tests -q                   # 27 pruebas
```
Swagger UI de los servicios: http://127.0.0.1:8001/docs (botón *Authorize* con un JWT; el esquema Bearer está declarado en el contrato).
Las figuras de `docs/evidencias/apf3/` (BPMN TO-BE, trazabilidad, Newman, errores, trazas) se generaron con los datos de esa ejecución.
