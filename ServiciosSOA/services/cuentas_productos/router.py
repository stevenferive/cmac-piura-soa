from fastapi import APIRouter, HTTPException
from pydantic import BaseModel, Field
from shared.persistence import db
from shared.domain.reglas import cuota_francesa
router = APIRouter(prefix="/productos", tags=["SRV04 Cuentas y Productos"])
class SimIn(BaseModel):
    codigo: str; monto: float = Field(gt=0); plazoMeses: int = Field(gt=0)
def _p(r): return {"codigo": r["codigo"], "nombre": r["nombre"], "tipo": r["tipo"], "tea": r["tea"], "montoMin": r["monto_min"],
                   "montoMax": r["monto_max"], "plazoMin": r["plazo_min"], "plazoMax": r["plazo_max"]}
@router.get("")
def listar(tipo: str | None = None):
    return [_p(r) for r in db.run("SELECT * FROM prd_productos WHERE vigente=1 ORDER BY codigo") if not tipo or r["tipo"] == tipo]
@router.get("/{codigo}")
def obtener(codigo: str):
    r = db.run("SELECT * FROM prd_productos WHERE codigo=?", (codigo,), one=True)
    if not r: raise HTTPException(404, "Producto no existe")
    return _p(r)
@router.post("/simulaciones")
def simular(b: SimIn):
    r = db.run("SELECT * FROM prd_productos WHERE codigo=? AND tipo='CREDITO'", (b.codigo,), one=True)
    if not r: raise HTTPException(422, "Producto de crédito no disponible")
    if not (r["monto_min"] <= b.monto <= r["monto_max"] and r["plazo_min"] <= b.plazoMeses <= r["plazo_max"]):
        raise HTTPException(422, f"Fuera de condiciones: monto {r['monto_min']}-{r['monto_max']}, plazo {r['plazo_min']}-{r['plazo_max']} meses")
    cuota = cuota_francesa(b.monto, r["tea"], b.plazoMeses)
    return {"codigo": b.codigo, "monto": b.monto, "plazoMeses": b.plazoMeses, "tea": r["tea"], "cuota": cuota,
            "totalPagar": round(cuota * b.plazoMeses, 2), "moneda": "PEN"}
