from datetime import datetime
from fastapi import APIRouter, HTTPException
from pydantic import BaseModel, Field
from shared.persistence import db
from shared.domain import reglas
router = APIRouter(prefix="/riesgo", tags=["SRV03 Evaluación de Riesgo"])
class EvalIn(BaseModel):
    clienteId: str; monto: float = Field(gt=0); cuota: float = Field(gt=0); solicitudRef: str | None = None
@router.post("/evaluaciones", status_code=201)
def evaluar(b: EvalIn):
    c = db.run("SELECT * FROM cli_clientes WHERE cliente_id=?", (b.clienteId,), one=True)
    if not c: raise HTTPException(404, "Cliente no existe")
    score, ratio, nivel, rec = reglas.evaluar(c["score_buro"], c["mora_dias"], c["ingreso_mensual"], c["deuda_mensual"], b.cuota, b.monto)
    eid = db.next_id("EVA", "rsk_evaluaciones")
    db.run("INSERT INTO rsk_evaluaciones VALUES(?,?,?,?,?,?,?,?)",
           (eid, b.solicitudRef, b.clienteId, score, ratio, nivel, rec, datetime.now().isoformat(timespec="seconds")), commit=True)
    return {"evaluacionId": eid, "clienteId": b.clienteId, "score": score, "ratioCuotaIngreso": ratio, "nivelRiesgo": nivel, "recomendacion": rec}
@router.get("/evaluaciones")
def listar(clienteId: str | None = None, solicitudRef: str | None = None):
    rows = db.run("SELECT * FROM rsk_evaluaciones ORDER BY evaluacion_id DESC")
    return [r for r in rows if (not clienteId or r["cliente_id"] == clienteId) and (not solicitudRef or r["solicitud_ref"] == solicitudRef)]
