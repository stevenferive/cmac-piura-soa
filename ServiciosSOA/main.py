"""Proyecto 3 - Servicios SOA + ESB. Arranque: uvicorn main:app --port 8000"""
import os
import pathlib
from fastapi import FastAPI, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.staticfiles import StaticFiles
from fastapi.responses import RedirectResponse
from shared import bus, audit, security
from legacy.core_bancario import app as legacy_app
from esb import adaptador_legado
from shared.persistence import db, seed
from esb import gateway, extras
from services.solicitudes_credito.router import router as r1
from services.clientes_socios.router import router as r2
from services.evaluacion_riesgo.router import router as r3
from services.cuentas_productos.router import router as r4
from services.desembolsos_operaciones.router import router as r5
from services.notificaciones.router import router as r6
services = FastAPI(title="Servicios SOA CMAC Piura (SRV01-SRV06)", version="1.0")
for r in (r1, r2, r3, r4, r5, r6): services.include_router(r, prefix="/api/v1")
class ContextoAuditoria:
    """Middleware ASGI puro: copia X-Correlation-Id y X-Usuario a variables de contexto para la auditoria de negocio."""
    def __init__(self, app): self.app = app
    async def __call__(self, scope, receive, send):
        if scope["type"] == "http":
            h = {k.decode().lower(): v.decode() for k, v in scope["headers"]}
            # las llamadas internas (bus.call) corren en la misma tarea: solo se pisa el contexto si llega cabecera y se restaura al salir
            t1 = audit.ctx_cor.set(h["x-correlation-id"]) if "x-correlation-id" in h else None
            t2 = audit.ctx_usr.set(h["x-usuario"]) if "x-usuario" in h else None
            try: await self.app(scope, receive, send)
            finally:
                if t1: audit.ctx_cor.reset(t1)
                if t2: audit.ctx_usr.reset(t2)
            return
        await self.app(scope, receive, send)
services.add_middleware(ContextoAuditoria)
@services.get("/health")
def health(): return {"estado": "UP", "servicios": ["SRV01","SRV02","SRV03","SRV04","SRV05","SRV06"], "bd": db.MOTOR}
app = FastAPI(title="ESB-CMAC + Servicios SOA", version="1.0")
app.include_router(extras.router)      # antes del gateway: las rutas fijas deben ir antes del comodin /{prefijo}
app.include_router(gateway.router)
CORS = [o for o in os.environ.get("SOA_CORS_ORIGINS", "http://localhost:8000,http://127.0.0.1:8000,http://localhost,https://localhost,capacitor://localhost").split(",") if o]
app.add_middleware(CORSMiddleware, allow_origins=CORS, allow_methods=["GET", "POST", "PATCH", "OPTIONS"],
                   allow_headers=["Authorization", "Content-Type", "X-Api-Key", "X-Correlation-Id"], expose_headers=["X-Correlation-Id"])
@app.middleware("http")
async def cabeceras(request: Request, call_next):
    r = await call_next(request)
    r.headers.update({"X-Content-Type-Options": "nosniff", "X-Frame-Options": "DENY", "Referrer-Policy": "no-referrer",
                      "Permissions-Policy": "geolocation=(), microphone=(), camera=()", "Cache-Control": "no-store" if request.url.path.startswith("/esb") else r.headers.get("cache-control", "no-cache")})
    if request.url.path.startswith(("/asesores", "/app")):
        r.headers["Content-Security-Policy"] = "default-src 'self'; img-src 'self' data:; style-src 'self'; script-src 'self'; connect-src 'self' https: http://localhost:* http://10.0.2.2:*; base-uri 'none'; frame-ancestors 'none'"
    return r
@app.get("/", include_in_schema=False)
def raiz(): return RedirectResponse("/inicio/")
app.mount("/inicio", StaticFiles(directory=pathlib.Path(__file__).resolve().parent / "static", html=True), name="inicio")
app.mount("/srv", services)
app.mount("/legacy", legacy_app)          # servicios publicados bajo /srv (docs en /srv/docs)
bus.set_app(services); gateway.set_services(services); adaptador_legado.set_app(legacy_app)
RAIZ = pathlib.Path(__file__).resolve().parents[1]
@app.get("/health")
def health_esb(): return {"estado": "UP", "esb": "ESB-CMAC", "bd": db.MOTOR}
@app.on_event("startup")
def _init():
    if security.secreto_por_defecto(): print("[AVISO] SOA_JWT_SECRET no definido: usando secreto de desarrollo. NO usar en produccion.")
    if os.environ.get("SOA_RESET", "0") == "1" or not db.existe(): seed.load()
    else: db.asegurar_esquema()

for ruta, carpeta in (("/asesores", "CanalAsesoresNegocios/public"), ("/app", "CanalDigitalCliente/public")):
    if (RAIZ / carpeta).exists(): app.mount(ruta, StaticFiles(directory=RAIZ / carpeta, html=True), name=ruta.strip("/"))
