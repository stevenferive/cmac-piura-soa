# Alineación (no certificación) con normas y buenas prácticas
Este proyecto **no está certificado**; este cuadro muestra qué práctica de cada norma se aplicó y dónde verificarla.
| Norma / práctica | Práctica aplicada | Evidencia |
|---|---|---|
| ISO/IEC 25010 (calidad del producto) | Seguridad, fiabilidad, eficiencia, usabilidad medidas | pytest 36/36, benchmark, UI revisada en escritorio y móvil |
| ISO/IEC 27001 / 27002 (seguridad de la información) | Control de acceso por rol, claves con hash, registro de eventos, separación de entornos por variables, mínimos privilegios (auditor solo lectura) | `shared/security`, `esb/gateway.py`, tests de autorización |
| OWASP ASVS / Top 10 | Autenticación robusta, control de acceso roto (IDOR) cerrado, XXE bloqueado, cabeceras, CORS, rate limit, sin `innerHTML` con datos | tests `test_token_*`, `test_xxe_rechazado`, `test_cors_*`, CSP |
| ISO/IEC/IEEE 12207 (ciclo de vida) | Requisitos trazables, ADRs, pruebas, versionado Git | informe (caps. 4–6), repositorio |
| ISO/IEC/IEEE 29148 (requisitos) | Requisitos con criterio de aceptación y trazabilidad | informe, matriz de requisitos |
| ISO/IEC/IEEE 42010 (descripción de arquitectura) | Vistas lógica, de despliegue y de integración | informe, `docs/` |
| ISO 22301 (continuidad) — práctica | Reintento, degradación controlada, datos de respaldo, healthcheck, restauración por seed | `adaptador_legado.py`, `/health`, `Dockerfile` |
| Buenas prácticas SOA (Erl) | Bajo acoplamiento, contrato primero, autonomía, abstracción, reutilización | catálogo, OpenAPI/WSDL |
| 12-Factor App | Config por entorno, logs/eventos, procesos sin estado (JWT) | variables `SOA_*`, `DATABASE_URL` |
| Ley 29733 (Perú, datos personales) — práctica | Datos ficticios, minimización, clave nunca en logs/bitácora | seed, `bitacora.js` (omite token y clave) |
**Limitaciones declaradas:** las claves de demo y las API keys viajan en el cliente (una API key de app no es secreto); JWT HS256 con secreto compartido; limitador en memoria (un solo proceso); sin cifrado en reposo ni TLS propio (lo da Render/proxy); sin pruebas de penetración independientes.
