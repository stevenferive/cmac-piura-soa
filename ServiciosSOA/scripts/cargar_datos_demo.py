"""Carga datos de demostracion usando SOLO la API publica del ESB (como lo haria un canal real).
Uso:  python scripts/cargar_datos_demo.py [URL_BASE] [N_SOLICITUDES]      (por defecto http://127.0.0.1:8000 y 150)
Crea ~24 socios ficticios, registra N solicitudes (80% por el canal de asesores, 20% por el digital), decide las que
quedan en comite, desembolsa parte de las aprobadas y deja trazas, eventos y notificaciones reales en la BD.
Va con ritmo controlado (≈6 peticiones/s y 3 hilos) para no saturar un plan gratuito; respeta el limite de 600/min por usuario."""
import sys, time, random, threading, concurrent.futures as cf, collections
import httpx
BASE = (sys.argv[1] if len(sys.argv) > 1 else "http://127.0.0.1:8000").rstrip("/") + "/esb/v1"
N = int(sys.argv[2]) if len(sys.argv) > 2 else 150
random.seed(2026)
K1, K2 = "con01-demo-key", "con02-demo-key"
cli = httpx.Client(timeout=60)
_lock = threading.Lock(); _ultimo = [0.0]; cuenta = collections.Counter()
def ritmo(intervalo=0.16):
    with _lock:
        esp = _ultimo[0] + intervalo - time.time()
        if esp > 0: time.sleep(esp)
        _ultimo[0] = time.time()
def llamar(m, p, h, body=None):
    ritmo()
    for intento in range(4):
        r = cli.request(m, BASE + p, json=body, headers=h)
        if r.status_code not in (429, 502, 503): break
        time.sleep(1.5 * (intento + 1))
    cuenta[r.status_code] += 1
    return r
def entrar(u, c, k):
    r = llamar("POST", "/auth/login", {"X-Api-Key": k}, {"usuario": u, "clave": c}); r.raise_for_status()
    return {"X-Api-Key": k, "Authorization": "Bearer " + r.json()["data"]["token"]}
t0 = time.time()
asesor, comite = entrar("asesor1", "Asesor#2026", K1), entrar("comite1", "Comite#2026", K1)
socios = {u: entrar(u, c, K2) for u, c in (("41000001", "Socio#0001"), ("41000002", "Socio#0002"), ("41000004", "Socio#0004"))}
# ---- socios ficticios adicionales (idempotente: si ya existen responde 409 y se ignora)
ciudades = ["Piura", "Sullana", "Paita", "Talara", "Chulucanas", "Catacaos", "Sechura"]
nombres = ["Marisol Chunga", "Ricardo Alama", "Luz Elena Ipanaqué", "Jorge Seminario", "Carlos Saavedra", "Doris Calle", "Pedro Neyra", "Yolanda Timaná", "Ferretería Vegas", "Agrícola Los Algarrobos",
           "Transportes Tallán", "Panadería La Espiga", "Bodega El Chilalo", "Textiles Catacaos", "Pesquera Sechura", "Mototaxis Unidos", "Minimarket Paita", "Cevichería Mar Azul", "Artesanías Chulucanas",
           "Cooperativa Limón Piura", "Bazar Santa Rosa", "Taller Mecánico Nuñez", "Hospedaje Las Palmeras", "Librería Tallán"]
ids = [f"CLI-{i:04d}" for i in range(101, 101 + len(nombres))]
def crear_socio(i):
    n = nombres[i]; mype = any(w in n for w in ("Ferretería", "Agrícola", "Transportes", "Panadería", "Bodega", "Textiles", "Pesquera", "Mototaxis", "Minimarket", "Cevichería", "Artesanías", "Cooperativa", "Bazar", "Taller", "Hospedaje", "Librería"))
    ing = random.choice([2200, 3200, 4500, 6500, 9000, 14000]) if mype else random.choice([1500, 2200, 3000, 4200])
    llamar("POST", "/clientes", asesor, {"clienteId": ids[i], "dni": f"4100{101 + i:04d}", "nombre": n + " (ficticio)", "tipo": "MYPE" if mype else "PERSONA", "ciudad": random.choice(ciudades),
                                          "email": f"socio{101 + i}@demo.test", "telefono": f"9990{101 + i:05d}", "ingresoMensual": ing})
with cf.ThreadPoolExecutor(3) as ex: list(ex.map(crear_socio, range(len(nombres))))
print(f"socios creados/verificados: {len(nombres)}")
base_ids = ["CLI-0001", "CLI-0002", "CLI-0003", "CLI-0004", "CLI-0006"] + ids
prods = {"CRE-PYME": (1000, 40000, 6, 48), "CRE-AGRO": (1000, 30000, 6, 36), "CRE-CONS": (500, 15000, 6, 36), "CRE-PREN": (300, 8000, 3, 24)}
resultados = collections.Counter(); creadas = []
def solicitud(i):
    digital = i % 5 == 0
    p = random.choice(list(prods)); lo, hi, pmin, pmax = prods[p]; monto = round(random.randint(lo, hi) / 100) * 100; plazo = random.randint(pmin, pmax)
    if digital:
        u = random.choice(list(socios)); body = {"dniSocio": u, "tipoCredito": p, "importe": monto, "cuotas": plazo}; h = socios[u]
    else:
        body = {"clienteId": random.choice(base_ids), "producto": p, "monto": monto, "plazoMeses": plazo}; h = asesor
    r = llamar("POST", "/solicitudes", h, body)
    resultados[r.status_code] += 1
    if r.status_code == 201: creadas.append(r.json()["data"])
with cf.ThreadPoolExecutor(3) as ex: list(ex.map(solicitud, range(N)))
print("solicitudes:", dict(resultados), "| creadas:", len(creadas))
# ---- comite decide las pendientes; se desembolsa ~60% de las aprobadas
pend = [s for s in creadas if s["estado"] == "EN_COMITE"]
def decidir(s):
    d = random.choices(["APROBADA", "RECHAZADA", "OBSERVADA"], [6, 2, 2])[0]
    llamar("PATCH", f"/solicitudes/{s['solicitudId']}/estado", comite, {"estado": d, "motivo": "Decisión del comité (carga de demostración)"}); s["estado"] = d
with cf.ThreadPoolExecutor(3) as ex: list(ex.map(decidir, pend))
aprob = [s for s in creadas if s["estado"] == "APROBADA"]; random.shuffle(aprob)
def desembolsar(s): llamar("POST", "/desembolsos", asesor, {"solicitudId": s["solicitudId"], "cuentaDestino": f"AHO-{random.randint(1000000, 9999999)}"})
with cf.ThreadPoolExecutor(3) as ex: list(ex.map(desembolsar, aprob[: int(len(aprob) * 0.6)]))
# ---- algo de actividad de lectura y de seguridad (accesos denegados / fallidos)
for _ in range(15):
    llamar("GET", "/solicitudes", asesor); llamar("GET", "/clientes", asesor)
for u in ("41000001", "41000002", "41000004"): llamar("GET", "/legado/posicion/" + u, asesor)
llamar("POST", "/auth/login", {"X-Api-Key": K1}, {"usuario": "asesor1", "clave": "clave-equivocada"})
llamar("POST", "/riesgo/evaluaciones", socios["41000001"], {"clienteId": "CLI-0001", "monto": 1, "cuota": 1})
llamar("GET", "/auditoria/trazas", asesor)
total = sum(cuenta.values()); dur = time.time() - t0
estados = collections.Counter(s["estado"] for s in creadas)
print(f"peticiones totales: {total} en {dur:.0f} s ({total / dur:.1f}/s) | códigos HTTP: {dict(cuenta)}")
print("solicitudes por estado final:", dict(estados))
