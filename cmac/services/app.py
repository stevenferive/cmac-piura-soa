"""PROYECTO 3 – Servicios SOA (SRV01–SRV06). Se expone SOLO detrás del gateway/ESB."""
import time
from fastapi import FastAPI, Request
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse
from starlette.exceptions import HTTPException as SHTTP
from cmac.persistence import seed
from cmac.integration import legacy_core
from . import srv01_solicitudes, srv02_clientes, srv03_riesgo, srv04_productos, srv05_desembolsos, srv06_notificaciones

seed.run()
app = FastAPI(title="Proyecto 3 – Servicios SOA CMAC Piura (SRV01–SRV06)", version="1.0.0",
              description="Contratos REST/JSON (OpenAPI 3.1). Cada operación valida el JWT y aplica RBAC; los datos sensibles se cifran y enmascaran.")
for m in (srv01_solicitudes, srv02_clientes, srv03_riesgo, srv04_productos, srv05_desembolsos, srv06_notificaciones):
    app.include_router(m.router, prefix="/api/v1")

def _openapi():
    """Declara en el contrato el esquema Bearer JWT (los servicios solo aceptan identidad de sistema o de usuario del ESB)."""
    if app.openapi_schema: return app.openapi_schema
    from fastapi.openapi.utils import get_openapi
    sch = get_openapi(title=app.title, version=app.version, description=app.description, routes=app.routes)
    sch.setdefault("components", {})["securitySchemes"] = {"BearerJWT": {"type": "http", "scheme": "bearer", "bearerFormat": "JWT"}}
    for ruta, ops in sch["paths"].items():
        for op in ops.values(): op["security"] = [{"BearerJWT": []}]
        pass
    sch["paths"].get("/health", {}).get("get", {}).pop("security", None)
    sch["paths"]["/health"]["get"]["security"] = []
    for ops in sch["paths"].values():
        for op in ops.values():
            op.setdefault("responses", {}).update({"401": {"description": "Token ausente, inválido o expirado"}, "403": {"description": "Rol no autorizado"}}) if op.get("security") else None
    app.openapi_schema = sch
    return sch
app.openapi = _openapi

@app.exception_handler(SHTTP)
async def _h(request: Request, exc: SHTTP):
    d = exc.detail if isinstance(exc.detail, dict) else {"mensaje": str(exc.detail), "motivos": []}
    return JSONResponse(d, status_code=exc.status_code, headers=getattr(exc, "headers", None))

@app.exception_handler(RequestValidationError)
async def _v(request: Request, exc: RequestValidationError):
    mot = [f"{'.'.join(str(x) for x in e['loc'][1:])}: {e['msg']}" for e in exc.errors()]
    return JSONResponse({"mensaje": "Datos de entrada inválidos", "motivos": mot}, status_code=422)

@app.get("/health")
def health():
    return {"servicio": "SERVICIOS-SOA", "estado": "UP", "ts": time.time(), "core": legacy_core.salud()}
