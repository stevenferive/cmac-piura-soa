"""Ejecuta el flujo integrado contra el ESB y guarda la evidencia en evidencias/flujo_<etiqueta>.json.
Uso: python scripts/evidencia_flujo.py [URL_BASE] [etiqueta]      (por defecto http://127.0.0.1:8000 local)
Cada peticion lleva su propia X-Api-Key (CON01 o CON02), igual que lo haran los canales."""
import json, sys, time, pathlib, datetime, sqlite3, os
import httpx
BASE = (sys.argv[1] if len(sys.argv) > 1 else "http://127.0.0.1:8000").rstrip("/")
TAG = sys.argv[2] if len(sys.argv) > 2 else "local"
K = {"CON01": "con01-demo-key", "CON02": "con02-demo-key"}
OUT = pathlib.Path(__file__).resolve().parents[1] / "evidencias"; OUT.mkdir(exist_ok=True)
rows = []
_tok = {}
def acceso(usuario, clave, con):
    if usuario not in _tok:
        r = httpx.post(BASE + "/esb/v1/auth/login", json={"usuario": usuario, "clave": clave}, headers={"X-Api-Key": K[con]}, timeout=30); r.raise_for_status()
        _tok[usuario] = r.json()["data"]["token"]
    return {"X-Api-Key": K[con], "Authorization": "Bearer " + _tok[usuario]}
SOCIOS = {"CLI-0001": ("41000001", "Socio#0001"), "CLI-0002": ("41000002", "Socio#0002")}
def call(n, con, desc, method, path, body=None, cliente=None, usuario=None, esperado=None, key=None, quien=None):
    if key is not None: h = {"X-Api-Key": key}                       # caso sin credenciales
    elif quien: h = acceso(*quien, con)
    elif con == "CON02": h = acceso(*SOCIOS[cliente or "CLI-0002"], con)
    else: h = acceso("asesor1", "Asesor#2026", con)
    t0 = time.perf_counter()
    r = httpx.request(method, BASE + "/esb/v1" + path, json=body, headers=h, timeout=30)
    ms = round((time.perf_counter() - t0) * 1000)
    try: j = r.json()
    except Exception: j = {"raw": r.text[:200]}
    rows.append({"n": n, "consumidor": con, "operacion": desc, "peticion": f"{method} /esb/v1{path}", "http": r.status_code,
                 "ms": ms, "esperado": esperado, "ok_esperado": esperado == r.status_code if esperado else None,
                 "correlationId": (j.get("meta") or {}).get("correlationId"), "servicio": (j.get("meta") or {}).get("servicio"),
                 "transformaciones": (j.get("meta") or {}).get("transformaciones"), "respuesta": j.get("data", j)})
    return j.get("data") if isinstance(j, dict) else None
sim = {"codigo": "CRE-PYME", "monto": 8000, "plazoMeses": 24}
call(1, "CON01", "Simular crédito (SRV04), canal asesor", "POST", "/productos/simulaciones", sim, esperado=200)
call(2, "CON02", "Simular el mismo crédito (SRV04), canal digital", "POST", "/productos/simulaciones", sim, esperado=200)
s1 = call(3, "CON01", "Registrar solicitud (SRV01 orquesta SRV02, SRV04, SRV03, SRV06)", "POST", "/solicitudes",
          {"clienteId": "CLI-0001", "producto": "CRE-PYME", "monto": 8000, "plazoMeses": 24}, usuario="ASE-014", esperado=201)
s2 = call(4, "CON02", "Registrar solicitud en formato de la app (ESB → canónico)", "POST", "/solicitudes",
          {"dniSocio": "41000002", "tipoCredito": "CRE-PYME", "importe": 30000, "cuotas": 36}, cliente="CLI-0002", esperado=201)
sid2 = s2["solicitudId"]
call(5, "CON01", "Comité aprueba la solicitud en comité", "PATCH", f"/solicitudes/{sid2}/estado", {"estado": "APROBADA", "motivo": "Aprobado por comité"}, esperado=200)
call(6, "CON01", "Desembolsar (SRV05 → SRV01 → SRV06)", "POST", "/desembolsos", {"solicitudId": sid2, "cuentaDestino": "AHO-0012345"}, esperado=201)
call(7, "CON01", "Consultar solicitud final", "GET", f"/solicitudes/{sid2}", esperado=200)
call(8, "CON02", "Mis solicitudes (filtro del ESB por cliente)", "GET", "/solicitudes", cliente="CLI-0002", esperado=200)
call(9, "CON02", "Consultar la solicitud de OTRO cliente por id", "GET", f"/solicitudes/{s1['solicitudId']}", cliente="CLI-0002", esperado=404)
call(10, "CON01", "Cliente suspendido y con mora (regla SRV02)", "POST", "/solicitudes", {"clienteId": "CLI-0005", "producto": "CRE-CONS", "monto": 2000, "plazoMeses": 12}, esperado=422)
s3 = call(11, "CON01", "Riesgo alto: ingreso bajo frente a la cuota (regla SRV03)", "POST", "/solicitudes", {"clienteId": "CLI-0004", "producto": "CRE-CONS", "monto": 12000, "plazoMeses": 24}, esperado=201)
call(12, "CON01", "Aprobar una solicitud RECHAZADA (transición inválida)", "PATCH", f"/solicitudes/{s3['solicitudId']}/estado", {"estado": "APROBADA"}, esperado=409)
call(13, "CON02", "CON02 intenta evaluar riesgo (sin permiso)", "POST", "/riesgo/evaluaciones", {"clienteId": "CLI-0001", "monto": 1000, "cuota": 100}, esperado=403)
call(14, "CON02", "CON02 intenta crear un cliente (sin permiso)", "POST", "/clientes", {"clienteId": "CLI-9", "dni": "12345678", "nombre": "x", "ingresoMensual": 1000}, esperado=403)
call(15, "—", "Petición sin API key", "GET", "/solicitudes", key="", esperado=401)
call(16, "CON01", "API key válida pero sin token de usuario", "GET", "/solicitudes", key=K["CON01"], esperado=401)
call(17, "CON01", "Asesor intenta leer la auditoría (requiere rol auditor)", "GET", "/auditoria/trazas", esperado=403)
call(18, "CON01", "Auditor intenta registrar una solicitud (solo lectura)", "POST", "/solicitudes", {"clienteId": "CLI-0001", "producto": "CRE-PYME", "monto": 1000, "plazoMeses": 12}, quien=("auditor1", "Auditor#2026"), esperado=403)
call(19, "CON01", "Posición del socio en el core LEGADO (JSON→SOAP/XML→JSON)", "GET", "/legado/posicion/41000001", esperado=200)
call(20, "CON02", "Socio consulta el legado de OTRO DNI", "GET", "/legado/posicion/41000001", cliente="CLI-0002", esperado=404)
call(21, "CON01", "Admin inyecta 1 falla en el legado", "POST", "/admin/legado/falla", {"fallos": 1}, quien=("admin1", "Admin#2026"), esperado=200)
call(22, "CON01", "Consulta al legado con falla: reintento automático", "GET", "/legado/posicion/41000002", esperado=200)
call(23, "CON01", "Catálogo/registro de servicios", "GET", "/catalogo", esperado=200)
trz = httpx.get(BASE + "/esb/v1/auditoria/trazas?limit=80", headers=acceso("auditor1", "Auditor#2026", "CON01"), timeout=30).json()["data"]
evs = httpx.get(BASE + "/esb/v1/auditoria/eventos?limit=80", headers=acceso("auditor1", "Auditor#2026", "CON01"), timeout=30).json()["data"]
out = {"base": BASE, "etiqueta": TAG, "fecha": datetime.datetime.now().isoformat(timespec="seconds"), "pasos": rows, "trazas_esb": trz, "eventos_negocio": evs}
dbp = os.environ.get("SOA_DB_PATH")
if dbp and pathlib.Path(dbp).exists():
    c = sqlite3.connect(dbp); c.row_factory = sqlite3.Row
    for t in ("sol_solicitudes", "des_desembolsos", "ntf_notificaciones", "rsk_evaluaciones"):
        out[t] = [dict(r) for r in c.execute(f"SELECT * FROM {t}")]
(OUT / f"flujo_{TAG}.json").write_text(json.dumps(out, indent=2, ensure_ascii=False), encoding="utf-8")
bien = sum(1 for r in rows if r["ok_esperado"]); print(f"{bien}/{len(rows)} respuestas con el código esperado")
for r in rows: print(f"{r['n']:>2} {r['consumidor']:5} {r['peticion']:55} {r['http']} esperado {r['esperado']} {'OK' if r['ok_esperado'] else 'DIFIERE'}  {r['ms']} ms")
