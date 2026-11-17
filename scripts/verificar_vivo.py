"""Verificación en vivo: recorre el BPMN TO-BE contra el sistema en ejecución y guarda cada petición/respuesta.
Uso: python scripts/verificar_vivo.py   (con run_demo.py activo)  ->  docs/evidencias/resultados_vivo.json"""
import json, sys, time, uuid, datetime as dt
from pathlib import Path
import httpx
ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
from cmac import config
from cmac.persistence import db
from cmac.security import crypto, tokens

G = f"http://127.0.0.1:{config.GATEWAY_PORT}/esb/v1"
K1, K2, KC = ({"X-Api-Key": k} for k in ("fenix-key-demo", "app-key-demo", "consola-key-demo"))
OUT = []

def call(cid, tipo, caso, metodo, ruta, esperado, headers=None, json_=None, params=None, nota=""):
    t0 = time.time()
    r = httpx.request(metodo, G + ruta, headers=headers, json=json_, params=params, timeout=20)
    ms = round((time.time() - t0) * 1000)
    try: cuerpo = r.json()
    except Exception: cuerpo = {"raw": r.text[:200]}
    OUT.append(dict(id=cid, tipo=tipo, caso=caso, peticion=f"{metodo} /esb/v1{ruta}", esperado=esperado, obtenido=r.status_code,
                    ok=(r.status_code == esperado), ms=ms, respuesta=cuerpo, nota=nota))
    print(f"{cid:5} {r.status_code} {'OK ' if r.status_code == esperado else 'FAIL'} {ms:4}ms {metodo} {ruta}  {caso}")
    return r

def login(u, p, k):
    return httpx.post(f"{G}/auth/login", json={"usuario": u, "password": p}, headers=k).json()["data"]
def H(t, k): return {**k, "Authorization": f"Bearer {t}"}
def stepup(tok, usuario, k):
    u = db.q1("SELECT * FROM usr_usuarios WHERE usuario=?", (usuario,))
    r = httpx.post(f"{G}/auth/stepup/totp", json={"codigo": tokens.totp(crypto.dec(u["totp_secret_enc"], usuario))}, headers=H(tok, k))
    return r.json()["data"]["accessToken"]

ase = login("asesor1", "Asesor#2026", K1)["accessToken"]
ana = login("analista1", "Analista#2026", K1)["accessToken"]
com = login("comite1", "Comite#2026", K1)["accessToken"]
cl2 = login("cliente2", "Cliente#2026", K2)["accessToken"]
cl1 = login("cliente1", "Cliente#2026", K2)["accessToken"]
adm = login("admin", "Admin#2026", KC)["accessToken"]

# A. Salud / registro
call("A1", "Salud", "Gateway /admin/salud", "GET", "/admin/salud", 200, H(adm, KC))
call("A2", "Salud", "Servicios SRV01–SRV06 (salud)", "GET", "/admin/salud", 200, H(adm, KC), nota="mismo endpoint; devuelve estado de servicios y core")
# B0. Una operación por servicio (evidencia de ejecución SRV01–SRV06)
for n_, (srv, ruta, hd) in enumerate([("SRV01", "/solicitudes", H(ase, K1)), ("SRV02", "/clientes/CLI-0003", H(ase, K1)), ("SRV03", "/riesgo/evaluaciones", H(ana, K1)),
                                     ("SRV04", "/productos", K1), ("SRV05", "/desembolsos", H(ase, K1)), ("SRV06", "/notificaciones", H(ase, K1))], 1):
    call(f"S{n_}", "Servicio", f"{srv} responde por el ESB", "GET", ruta, 200, hd)
# B. Servicios (reutilización: mismo SRV04 por los dos canales)
call("C1", "Reutilización", "CON01 consulta productos (SRV04) vía ESB", "GET", "/productos", 200, K1)
call("C2", "Reutilización", "CON02 consulta productos (SRV04) vía ESB", "GET", "/productos", 200, K2)
body = {"producto": "CRE-PYME", "monto": 8000, "plazoMeses": 24}
call("C3", "Reutilización", "CON01 simula cuota (SRV04)", "POST", "/productos/simular", 200, K1, body)
call("C4", "Reutilización", "CON02 simula la misma cuota (SRV04)", "POST", "/productos/simular", 200, K2, body)
# D. Proceso principal CON01
r = call("D1", "Integración / proceso", "CON01 registra solicitud (SRV01→SRV02→SRV03→SRV04)", "POST", "/solicitudes", 201, {**H(ase, K1), "Idempotency-Key": uuid.uuid4().hex},
         {"clienteId": "CLI-0003", "producto": "CRE-PYME", "monto": 8000, "plazoMeses": 24})
sid = r.json()["data"]["solicitudId"]
call("D2", "Integración / proceso", "CON01 consulta solicitud con evaluación de riesgo", "GET", f"/solicitudes/{sid}", 200, H(ase, K1))
r = call("D3", "Integración / proceso", "CON02 registra solicitud en formato propio → canónico", "POST", "/solicitudes", 201, {**H(cl2, K2), "Idempotency-Key": uuid.uuid4().hex},
         {"tipo": "CRE-CONS", "importe": 9000, "cuotas": 24})
sid2 = r.json()["data"]["solicitudId"]
call("D4", "Integración / proceso", "CON02 consulta solo sus solicitudes", "GET", "/solicitudes", 200, H(cl2, K2))
call("D5", "Integración / proceso", "SRV06 notificaciones de la solicitud", "GET", "/notificaciones", 200, H(ase, K1))
call("D6", "Integración / proceso", "SRV03 evaluaciones de riesgo", "GET", "/riesgo/evaluaciones", 200, H(ana, K1))
# Desembolso con step-up (token digital) → core legado SOAP
cuentas = httpx.get(f"{G}/cuentas", headers=H(cl2, K2)).json()["data"]
nro = cuentas[0]["cuenta"]
call("D7", "Híbrido (core legado)", "Saldo vía ACL REST→SOAP", "GET", f"/cuentas/{nro}/saldo", 200, H(cl2, K2))
r = call("D7b", "Integración / proceso", "CON01 registra otra solicitud aprobada para desembolso", "POST", "/solicitudes", 201, {**H(ase, K1), "Idempotency-Key": uuid.uuid4().hex},
         {"clienteId": "CLI-0003", "producto": "CRE-PYME", "monto": 7000, "plazoMeses": 20})
sidd = r.json()["data"]["solicitudId"]
call("D8", "Híbrido (core legado)", "Desembolso sin token digital (step-up)", "POST", "/desembolsos", 403, H(ase, K1), {"solicitudId": sidd})
ases = stepup(ase, "asesor1", K1)
call("D9", "Híbrido (core legado)", "Desembolso con token digital (TOTP) → core SOAP", "POST", "/desembolsos", 200, H(ases, K1), {"solicitudId": sidd}, nota="SRV05 invoca al core legado vía ACL SOAP")
call("D10", "Integración / proceso", "Solicitud queda DESEMBOLSADA", "GET", f"/solicitudes/{sidd}", 200, H(ase, K1))
# E. Errores controlados
call("E1", "Error controlado", "Validación de contrato (monto negativo, plazo 999)", "POST", "/solicitudes", 422, H(ase, K1),
     {"clienteId": "CLI-0003", "producto": "CRE-PYME", "monto": -5, "plazoMeses": 999})
call("E2", "Error controlado", "Cliente no habilitado (mora > 30 días)", "POST", "/solicitudes", 422, H(ase, K1),
     {"clienteId": "CLI-0005", "producto": "CRE-PYME", "monto": 5000, "plazoMeses": 12})
call("E3", "Error controlado", "Sin API key", "GET", "/solicitudes", 401)
call("E4", "Error controlado", "Sin token de usuario", "GET", "/solicitudes", 401, K1)
call("E5", "Error controlado", "JWT manipulado", "GET", "/solicitudes", 401, H(cl1[:-4] + "AAAA", K2))
call("E6", "Error controlado", "Cliente intenta ver evaluaciones de riesgo (RBAC)", "GET", "/riesgo/evaluaciones", 403, H(cl1, K2))
call("E7", "Error controlado", "Cliente pide a nombre de otro cliente", "POST", "/solicitudes", 403, H(cl1, K2),
     {"clienteId": "CLI-0003", "producto": "CRE-PYME", "monto": 5000, "plazoMeses": 12})
call("E8", "Error controlado", "Revelar DNI sin step-up", "GET", "/clientes/CLI-0001", 403, H(ase, K1), params={"revelar": "true"})
call("E9", "Error controlado", "Solicitud inexistente", "GET", "/solicitudes/SOL-999999", 404, H(ase, K1))
call("E10", "Error controlado", "Producto inexistente", "GET", "/productos/XXX-0000", 404, K1)
# Transición de estado no permitida (409): aprobar una solicitud ya APROBADA
call("E11", "Error controlado", "Transición no permitida (APROBADA → OBSERVADA)", "POST", f"/solicitudes/{sid}/estado", 409, H(com, K1), {"estado": "OBSERVADA"})
call("H1", "Proceso (alterno)", "Asesor anula la solicitud APROBADA", "POST", f"/solicitudes/{sid}/estado", 200, H(ase, K1), {"estado": "ANULADA", "motivo": "Anulada por el cliente"})
call("H2", "Error controlado", "Transición no permitida (ANULADA → APROBADA)", "POST", f"/solicitudes/{sid}/estado", 409, H(com, K1), {"estado": "APROBADA"})
# Seguridad: servicio directo sin token de sistema
t0 = time.time(); rr = httpx.get(f"http://127.0.0.1:{config.SERVICES_PORT}/api/v1/solicitudes")
OUT.append(dict(id="E12", tipo="Error controlado", caso="Canal salta el ESB y llama al servicio sin identidad de sistema", peticion="GET :8001/api/v1/solicitudes",
                esperado=401, obtenido=rr.status_code, ok=rr.status_code in (401, 403), ms=round((time.time() - t0) * 1000), respuesta=rr.json(), nota=""))
print("E12", rr.status_code)
# Trazas ESB
call("F1", "Trazas", "ESB últimas mediaciones", "GET", "/admin/trazas", 200, H(adm, KC), params={"limite": 15})

res = dict(fecha=dt.datetime.now(dt.timezone(dt.timedelta(hours=-5))).strftime("%Y-%m-%d %H:%M:%S (hora de Perú)"), total=len(OUT), ok=sum(o["ok"] for o in OUT), casos=OUT)
(ROOT / "docs" / "evidencias").mkdir(parents=True, exist_ok=True)
(ROOT / "docs" / "evidencias" / "resultados_vivo.json").write_text(json.dumps(res, ensure_ascii=False, indent=1))
print(f"\n{res['ok']}/{res['total']} casos OK · {res['fecha']}")
