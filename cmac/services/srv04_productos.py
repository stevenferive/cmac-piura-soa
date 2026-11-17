from fastapi import APIRouter, Request, Query
from pydantic import BaseModel, Field
from cmac.persistence import db
from cmac.domain import reglas
from cmac.integration import legacy_core as core
from cmac.security import audit
from .common import err, requerir, corr

router = APIRouter(tags=["SRV04 Cuentas y Productos"])

class SimIn(BaseModel):
    producto: str = Field(pattern=r"^[A-Z\-]{6,12}$")
    monto: float = Field(gt=0, le=1_000_000)
    plazoMeses: int = Field(ge=1, le=60)

@router.get("/productos")  # público: igual que el simulador de la web
def productos(tipo: str | None = None):
    rows = db.q("SELECT * FROM prd_productos WHERE vigente=1 AND (? IS NULL OR tipo=?) ORDER BY codigo", (tipo, tipo))
    return [{"codigo": r["codigo"], "nombre": r["nombre"], "tipo": r["tipo"], "tea": r["tea"], "plazoMin": r["plazo_min"], "plazoMax": r["plazo_max"], "montoMin": r["monto_min"], "montoMax": r["monto_max"]} for r in rows]

@router.get("/productos/{codigo}")
def producto(codigo: str):
    p = db.q1("SELECT * FROM prd_productos WHERE codigo=?", (codigo,))
    if not p: err(404, "Producto no encontrado")
    return p

@router.post("/productos/simular")
def simular(b: SimIn):
    p = db.q1("SELECT * FROM prd_productos WHERE codigo=? AND vigente=1", (b.producto,))
    if not p: err(404, "Producto no encontrado")
    if p["tipo"] == "AHORRO":
        interes = round(b.monto * ((1 + p["tea"]) ** (b.plazoMeses / 12) - 1), 2)
        return {"producto": b.producto, "tipo": "AHORRO", "tea": p["tea"], "interesEstimado": interes, "montoFinal": round(b.monto + interes, 2)}
    if not (p["monto_min"] <= b.monto <= p["monto_max"]): err(422, "Monto fuera de rango", [f"Permitido {p['monto_min']:.0f}–{p['monto_max']:.0f}"])
    if not (p["plazo_min"] <= b.plazoMeses <= p["plazo_max"]): err(422, "Plazo fuera de rango", [f"Permitido {p['plazo_min']}–{p['plazo_max']} meses"])
    cuota = reglas.cuota_frances(b.monto, p["tea"], b.plazoMeses)
    return {"producto": b.producto, "tipo": "CREDITO", "tea": p["tea"], "cuota": cuota, "totalPagar": round(cuota * b.plazoMeses, 2),
            "cronograma": reglas.cronograma(b.monto, p["tea"], b.plazoMeses, 12)}

@router.get("/cuentas")
def cuentas(request: Request, clienteId: str | None = None):
    u = requerir(request, "CLIENTE", "ASESOR", "ADMIN")
    cid = u.get("cid") if u["rol"] == "CLIENTE" else clienteId
    if not cid: err(422, "Indique clienteId")
    return db.q("SELECT nro_cuenta AS cuenta, tipo, moneda FROM cli_cuentas WHERE cliente_id=?", (cid,))

@router.get("/cuentas/{nro}/saldo")
def saldo(nro: str, request: Request):
    """Consulta HÍBRIDA: REST/JSON hacia el canal, SOAP/XML hacia el core legado (capa anticorrupción)."""
    u = requerir(request, "CLIENTE", "ASESOR", "ADMIN")
    cta = db.q1("SELECT * FROM cli_cuentas WHERE nro_cuenta=?", (nro,))
    if not cta: err(404, "Cuenta no encontrada")
    if u["rol"] == "CLIENTE" and cta["cliente_id"] != u.get("cid"): err(403, "La cuenta no pertenece al usuario")
    try:
        r = core.consultar_saldo(nro)
    except core.CoreNoDisponible as e:
        err(503, "Core financiero no disponible; reintente en unos segundos", [str(e)], {"Retry-After": "10"})
    except core.CoreError as e:
        err(502, "El core rechazó la consulta", [str(e)])
    audit.registrar(u["sub"], u["rol"], "CONSULTAR_SALDO", nro, "OK", corr(request))
    return r
