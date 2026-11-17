"""Auditoría con cadena de hashes (cada registro incluye el hash del anterior) -> evidencia de manipulación."""
import hashlib, datetime as dt
from cmac.persistence import db

def registrar(usuario, rol, accion, recurso, resultado, corr=""):
    ts = dt.datetime.now().isoformat(timespec="seconds")
    with db.tx() as c:
        prev = c.execute("SELECT hash FROM aud_operaciones ORDER BY id DESC LIMIT 1").fetchone()
        prev = prev["hash"] if prev else "GENESIS"
        h = hashlib.sha256("|".join([prev, ts, str(usuario), str(rol), accion, recurso, resultado, corr]).encode()).hexdigest()
        c.execute("INSERT INTO aud_operaciones(ts,usuario,rol,accion,recurso,resultado,corr,prev_hash,hash) VALUES(?,?,?,?,?,?,?,?,?)",
                  (ts, usuario, rol, accion, recurso, resultado, corr, prev, h))

def verificar():
    rows = db.q("SELECT * FROM aud_operaciones ORDER BY id")
    prev = "GENESIS"
    for r in rows:
        calc = hashlib.sha256("|".join([prev, r["ts"], str(r["usuario"]), str(r["rol"]), r["accion"], r["recurso"], r["resultado"], r["corr"]]).encode()).hexdigest()
        if r["prev_hash"] != prev or r["hash"] != calc:
            return {"integra": False, "primer_registro_alterado": r["id"], "total": len(rows)}
        prev = r["hash"]
    return {"integra": True, "total": len(rows)}
