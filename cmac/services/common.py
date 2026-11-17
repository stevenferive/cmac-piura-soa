import time, uuid
import httpx, jwt
from fastapi import HTTPException, Request
from cmac import config
from cmac.security import tokens, audit

def err(status: int, mensaje: str, motivos: list | None = None, headers: dict | None = None):
    raise HTTPException(status, detail={"mensaje": mensaje, "motivos": motivos or []}, headers=headers)

def usuario(request: Request) -> dict:
    """Valida el JWT en el servicio también (confianza cero: no se confía solo en el gateway)."""
    a = request.headers.get("authorization", "")
    if not a.lower().startswith("bearer "): err(401, "Token requerido")
    try:
        c = tokens.validar(a[7:])
    except jwt.ExpiredSignatureError:
        err(401, "Token expirado")
    except jwt.PyJWTError:
        err(401, "Token inválido")
    request.state.user = c
    return c

def requerir(request: Request, *roles: str) -> dict:
    c = usuario(request)
    if roles and c["rol"] not in roles:
        audit.registrar(c["sub"], c["rol"], "ACCESO_DENEGADO", request.url.path, "403", corr(request))
        err(403, "Rol no autorizado para esta operación", [f"Requiere: {', '.join(roles)}"])
    return c

def corr(request: Request) -> str:
    return request.headers.get("x-correlation-id") or uuid.uuid4().hex[:12]

def stepup_ok(c: dict) -> bool:
    return bool(c.get("su")) and (time.time() - c["su"]) < config.STEPUP_TTL

def token_sistema(nombre: str) -> str:
    return tokens.emitir(nombre, "SISTEMA", ttl=60)[0]

def llamar(servicio: str, metodo: str, ruta: str, request: Request, origen: str, json=None, params=None):
    """Composición: un servicio invoca a otro por HTTP con identidad de sistema y correlación propagada."""
    h = {"Authorization": f"Bearer {token_sistema(origen)}", "X-Correlation-Id": corr(request)}
    r = httpx.request(metodo, f"{config.SERVICES_URL}/api/v1{ruta}", headers=h, json=json, params=params, timeout=10)
    if r.status_code >= 400:
        d = r.json().get("detail", r.json()) if r.headers.get("content-type", "").startswith("application/json") else {"mensaje": r.text}
        raise HTTPException(r.status_code, detail=d)
    return r.json()
