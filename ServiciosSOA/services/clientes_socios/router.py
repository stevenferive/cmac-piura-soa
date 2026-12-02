from fastapi import APIRouter, HTTPException, Query
from pydantic import BaseModel, Field
from shared.persistence import db
from shared import audit
router = APIRouter(prefix="/clientes", tags=["SRV02 Clientes/Socios"])
def _pub(c): return {k: c[k] for k in ("cliente_id","dni","nombre","tipo","ciudad","email","telefono","estado")} | {"clienteId": c["cliente_id"]}
class ClienteIn(BaseModel):
    clienteId: str; dni: str = Field(min_length=8, max_length=8); nombre: str; tipo: str = "PERSONA"
    ciudad: str = ""; email: str = ""; telefono: str = ""; ingresoMensual: float = Field(gt=0)
@router.get("")
def listar(tipo: str | None = None, ciudad: str | None = None, q: str | None = None):
    rows = db.run("SELECT * FROM cli_clientes ORDER BY cliente_id")
    rows = [r for r in rows if (not tipo or r["tipo"] == tipo) and (not ciudad or r["ciudad"] == ciudad)
            and (not q or q.lower() in (r["nombre"] + r["dni"]).lower())]
    return [_pub(r) for r in rows]
@router.get("/{cliente_id}")
def obtener(cliente_id: str):
    c = db.run("SELECT * FROM cli_clientes WHERE cliente_id=?", (cliente_id,), one=True)
    if not c: raise HTTPException(404, "Cliente no existe")
    return _pub(c) | {"ingresoMensual": c["ingreso_mensual"], "deudaMensual": c["deuda_mensual"], "moraDias": c["mora_dias"], "scoreBuro": c["score_buro"]}
@router.get("/{cliente_id}/validacion")
def validar(cliente_id: str):
    c = db.run("SELECT * FROM cli_clientes WHERE cliente_id=?", (cliente_id,), one=True)
    if not c: raise HTTPException(404, "Cliente no existe")
    motivos = []
    if c["estado"] != "ACTIVO": motivos.append("Cliente suspendido")
    if c["mora_dias"] > 30: motivos.append("Mora mayor a 30 días")
    return {"clienteId": cliente_id, "habilitado": not motivos, "motivos": motivos, "email": c["email"], "telefono": c["telefono"]}
@router.post("", status_code=201)
def crear(b: ClienteIn):
    if db.run("SELECT 1 FROM cli_clientes WHERE cliente_id=? OR dni=?", (b.clienteId, b.dni), one=True):
        raise HTTPException(409, "Cliente ya existe")
    db.run("INSERT INTO cli_clientes VALUES(?,?,?,?,?,?,?,?,?,?,?,?)",
           (b.clienteId, b.dni, b.nombre, b.tipo, b.ciudad, b.email, b.telefono, "ACTIVO", b.ingresoMensual, 0, 0, 600), commit=True)
    audit.evento("CLIENTE_CREADO", "cliente", b.clienteId, {"tipo": b.tipo})
    return obtener(b.clienteId)
