from fastapi import APIRouter, Request, Query
from pydantic import BaseModel, Field
from cmac.persistence import db
from cmac.security import crypto, audit
from cmac.domain import reglas
from .common import err, requerir, corr, stepup_ok

router = APIRouter(prefix="/clientes", tags=["SRV02 Clientes/Socios"])

class ClienteIn(BaseModel):
    dni: str = Field(pattern=r"^\d{8}$")
    nombres: str = Field(min_length=2, max_length=60)
    apellidos: str = Field(min_length=2, max_length=80)
    telefono: str = Field(pattern=r"^9\d{8}$")
    email: str = Field(pattern=r"^[^@\s]+@[^@\s]+\.[^@\s]+$", max_length=100)
    ingresoMensual: float = Field(gt=0, le=1_000_000)

def vista(c: dict, revelar=False):
    dni, tel, em = crypto.dec(c["dni_enc"], c["id"]), crypto.dec(c["telefono_enc"], c["id"]), crypto.dec(c["email_enc"], c["id"])
    return {"id": c["id"], "dni": dni if revelar else crypto.mask_dni(dni), "nombres": c["nombres"], "apellidos": c["apellidos"],
            "telefono": tel if revelar else crypto.mask_tel(tel), "email": em if revelar else crypto.mask_email(em),
            "ingresoMensual": c["ingreso_mensual"], "estado": c["estado"], "moraDias": c["mora_dias"], "datosProtegidos": not revelar}

def _propio(u, cid):
    if u["rol"] == "CLIENTE" and u.get("cid") != cid: err(403, "Solo puede consultar sus propios datos")

@router.get("")
def listar(request: Request, dni: str | None = Query(None, pattern=r"^\d{8}$")):
    u = requerir(request, "ASESOR", "ANALISTA", "COMITE", "ADMIN", "CLIENTE", "SISTEMA")
    if u["rol"] == "CLIENTE": rows = db.q("SELECT * FROM cli_clientes WHERE id=?", (u["cid"],))
    elif dni: rows = db.q("SELECT * FROM cli_clientes WHERE dni_idx=?", (crypto.blind_index(dni),))
    else: rows = db.q("SELECT * FROM cli_clientes ORDER BY id")
    return [vista(r) for r in rows]

@router.get("/{cid}")
def obtener(cid: str, request: Request, revelar: bool = False):
    u = requerir(request, "ASESOR", "ANALISTA", "COMITE", "ADMIN", "CLIENTE", "SISTEMA"); _propio(u, cid)
    c = db.q1("SELECT * FROM cli_clientes WHERE id=?", (cid,))
    if not c: err(404, "Cliente no encontrado")
    if revelar:
        if u["rol"] not in ("ASESOR", "ADMIN", "CLIENTE") or not stepup_ok(u):
            audit.registrar(u["sub"], u["rol"], "REVELAR_DATOS_DENEGADO", cid, "403", corr(request))
            err(403, "Para ver datos completos se requiere token digital o verificación facial vigente")
        audit.registrar(u["sub"], u["rol"], "REVELAR_DATOS_PERSONALES", cid, "OK", corr(request))
    return vista(c, revelar)

@router.get("/{cid}/validar")
def validar(cid: str, request: Request):
    requerir(request, "ASESOR", "ANALISTA", "COMITE", "ADMIN", "SISTEMA")
    c = db.q1("SELECT * FROM cli_clientes WHERE id=?", (cid,))
    if not c: err(404, "Cliente no encontrado")
    ok, motivos = reglas.cliente_habilitado(c)
    if not ok: err(422, "Cliente no habilitado", motivos)
    return {"clienteId": cid, "habilitado": True}

@router.get("/{cid}/perfil-riesgo")
def perfil(cid: str, request: Request):
    requerir(request, "SISTEMA")  # minimización: solo SRV03 recibe lo necesario, sin DNI en claro
    c = db.q1("SELECT * FROM cli_clientes WHERE id=?", (cid,))
    if not c: err(404, "Cliente no encontrado")
    return {"scoreBase": c["score_base"], "ingreso": c["ingreso_mensual"], "moraDias": c["mora_dias"], "idAnonimo": c["dni_idx"]}

@router.post("", status_code=201)
def crear(body: ClienteIn, request: Request):
    u = requerir(request, "SISTEMA", "ASESOR", "ADMIN")
    idx = crypto.blind_index(body.dni)
    if db.q1("SELECT 1 FROM cli_clientes WHERE dni_idx=?", (idx,)): err(409, "Ya existe un cliente con ese documento")
    n = db.q1("SELECT COUNT(*) n FROM cli_clientes")["n"] + 1; cid = f"CLI-{n:04d}"
    db.ex("INSERT INTO cli_clientes(id,dni_enc,dni_idx,nombres,apellidos,telefono_enc,email_enc,ingreso_mensual,score_base) VALUES(?,?,?,?,?,?,?,?,?)",
          (cid, crypto.enc(body.dni, cid), idx, body.nombres, body.apellidos, crypto.enc(body.telefono, cid), crypto.enc(body.email, cid), body.ingresoMensual, 650))
    db.ex("INSERT INTO cli_cuentas VALUES(?,?,?,?)", (f"0010-00001234{56 + n - 1}", cid, "AHORRO", "PEN"))
    audit.registrar(u["sub"], u["rol"], "CREAR_CLIENTE", cid, "OK", corr(request))
    return vista(db.q1("SELECT * FROM cli_clientes WHERE id=?", (cid,)))
