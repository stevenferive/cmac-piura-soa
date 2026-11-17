"""SRV05: proceso «desembolsar». Exige token digital/rostro vigente (step-up) y registra la operación en el core legado."""
import json
from fastapi import APIRouter, Request
from pydantic import BaseModel
from cmac.persistence import db
from cmac.integration import legacy_core as core
from cmac.security import audit
from .common import err, requerir, corr, llamar, stepup_ok

router = APIRouter(prefix="/desembolsos", tags=["SRV05 Desembolsos y Operaciones"])

class DesIn(BaseModel):
    solicitudId: str

def _ejecutar(sol, request, usuario):
    tea = db.q1("SELECT tea FROM prd_productos WHERE codigo=?", (sol["producto"],))["tea"]
    op = core.abrir_operacion(sol["cliente_id"], sol["monto"], sol["plazo"], tea, sol["id"])  # idempotente por REF_EXT
    db.ex("UPDATE des_desembolsos SET estado='DESEMBOLSADO', nro_operacion_core=? WHERE solicitud_id=?", (op["nroOperacion"], sol["id"]))
    llamar("SRV01", "POST", f"/solicitudes/{sol['id']}/estado", request, "SRV05", json={"estado": "DESEMBOLSADA", "motivo": f"Operación core {op['nroOperacion']}"})
    llamar("SRV06", "POST", "/notificaciones", request, "SRV05", json={"clienteId": sol["cliente_id"], "asunto": "Desembolso realizado", "mensaje": f"Su crédito {sol['id']} fue desembolsado.", "ref": sol["id"]})
    audit.registrar(usuario, "SISTEMA" if usuario.startswith("SRV") else "ASESOR", "DESEMBOLSAR", sol["id"], op["nroOperacion"], corr(request))
    return op

@router.post("")
def desembolsar(b: DesIn, request: Request):
    u = requerir(request, "ASESOR", "ADMIN")
    if not stepup_ok(u):
        audit.registrar(u["sub"], u["rol"], "DESEMBOLSO_SIN_STEPUP", b.solicitudId, "403", corr(request))
        err(403, "Operación sensible: valide su token digital o rostro para continuar", ["step-up requerido"])
    sol = db.q1("SELECT * FROM sol_solicitudes WHERE id=?", (b.solicitudId,))
    if not sol: err(404, "Solicitud no encontrada")
    ya = db.q1("SELECT * FROM des_desembolsos WHERE solicitud_id=?", (b.solicitudId,))
    if ya: return {**ya, "reutilizado": True}
    if sol["estado"] != "APROBADA": err(409, f"Solo se desembolsan solicitudes APROBADAS (estado actual: {sol['estado']})")
    did = f"DES-{db.q1('SELECT COUNT(*) n FROM des_desembolsos')['n'] + 1:06d}"
    db.ex("INSERT INTO des_desembolsos(id,solicitud_id,monto,estado,usuario) VALUES(?,?,?,?,?)", (did, sol["id"], sol["monto"], "EN_PROCESO", u["sub"]))
    try:
        op = _ejecutar(sol, request, u["sub"])
        return {"id": did, "solicitudId": sol["id"], "estado": "DESEMBOLSADO", "nroOperacionCore": op["nroOperacion"], "monto": sol["monto"]}
    except core.CoreNoDisponible as e:
        db.ex("UPDATE des_desembolsos SET estado='PENDIENTE_CORE' WHERE id=?", (did,))
        db.ex("INSERT INTO sys_outbox(tipo,payload) VALUES('DESEMBOLSO',?)", (json.dumps({"solicitudId": sol["id"]}),))
        audit.registrar(u["sub"], u["rol"], "DESEMBOLSO_PENDIENTE_CORE", sol["id"], "202", corr(request))
        from fastapi.responses import JSONResponse
        return JSONResponse(status_code=202, content={"id": did, "solicitudId": sol["id"], "estado": "PENDIENTE_CORE",
                            "mensaje": "El core no respondió. La operación quedó en cola y se reintentará sin duplicarse.", "detalle": str(e)})

@router.post("/reintentar")
def reintentar(request: Request):
    u = requerir(request, "ASESOR", "ADMIN")
    res = []
    for o in db.q("SELECT * FROM sys_outbox WHERE estado='PENDIENTE' ORDER BY id"):
        sid = json.loads(o["payload"])["solicitudId"]
        sol = db.q1("SELECT * FROM sol_solicitudes WHERE id=?", (sid,))
        try:
            op = _ejecutar(sol, request, u["sub"])
            db.ex("UPDATE sys_outbox SET estado='PROCESADO', intentos=intentos+1 WHERE id=?", (o["id"],))
            res.append({"solicitudId": sid, "estado": "DESEMBOLSADO", "nroOperacionCore": op["nroOperacion"]})
        except core.CoreNoDisponible:
            db.ex("UPDATE sys_outbox SET intentos=intentos+1 WHERE id=?", (o["id"],))
            res.append({"solicitudId": sid, "estado": "SIGUE_PENDIENTE"})
    return {"procesados": res}

@router.get("")
def listar(request: Request):
    u = requerir(request, "ASESOR", "COMITE", "ADMIN", "CLIENTE")
    if u["rol"] == "CLIENTE":
        return db.q("SELECT d.* FROM des_desembolsos d JOIN sol_solicitudes s ON s.id=d.solicitud_id WHERE s.cliente_id=? ORDER BY d.id DESC", (u["cid"],))
    return db.q("SELECT * FROM des_desembolsos ORDER BY id DESC LIMIT 100")

@router.get("/{did}")
def obtener(did: str, request: Request):
    requerir(request, "ASESOR", "COMITE", "ADMIN")
    d = db.q1("SELECT * FROM des_desembolsos WHERE id=?", (did,))
    if not d: err(404, "Desembolso no encontrado")
    return d
