"""Medición local de latencia y rendimiento contra el ESB.
Uso: python scripts/benchmark.py [URL_BASE] [repeticiones]   (escribe evidencias/benchmark_local.json)
Cada operación se repite N veces en serie (tras 5 de calentamiento) y luego se lanza una ráfaga concurrente."""
import json, sys, time, statistics as st, pathlib, datetime, concurrent.futures as cf
import httpx
BASE = (sys.argv[1] if len(sys.argv) > 1 else "http://127.0.0.1:8000").rstrip("/") + "/esb/v1"
N = int(sys.argv[2]) if len(sys.argv) > 2 else 50
def acceso(usuario, clave, key):
    r = httpx.post(BASE + "/auth/login", json={"usuario": usuario, "clave": clave}, headers={"X-Api-Key": key}, timeout=30); r.raise_for_status()
    return {"X-Api-Key": key, "Authorization": "Bearer " + r.json()["data"]["token"]}
H1 = acceso("asesor1", "Asesor#2026", "con01-demo-key")        # autenticacion real: API key + JWT de usuario
H2 = acceso("41000002", "Socio#0002", "con02-demo-key")
sim = {"codigo": "CRE-PYME", "monto": 8000, "plazoMeses": 24}
sol = {"clienteId": "CLI-0001", "producto": "CRE-PYME", "monto": 8000, "plazoMeses": 24}
sol2 = {"dniSocio": "41000002", "tipoCredito": "CRE-PYME", "importe": 5000, "cuotas": 12}
OPS = [("Listar productos (SRV04)", "GET", "/productos", None, H1),
       ("Simular crédito (SRV04)", "POST", "/productos/simulaciones", sim, H1),
       ("Consultar cliente (SRV02)", "GET", "/clientes/CLI-0001", None, H1),
       ("Registrar solicitud CON01 (SRV01→02,04,03,06)", "POST", "/solicitudes", sol, H1),
       ("Registrar solicitud CON02 (con transformación)", "POST", "/solicitudes", sol2, H2),
       ("Mis solicitudes CON02 (filtro ESB)", "GET", "/solicitudes", None, H2),
       ("Rechazo 403 por permiso", "POST", "/riesgo/evaluaciones", {"clienteId": "CLI-0001", "monto": 1000, "cuota": 100}, H2)]
cli = httpx.Client(timeout=30)
def one(m, p, b, h):
    t = time.perf_counter(); r = cli.request(m, BASE + p, json=b, headers=h); return (time.perf_counter() - t) * 1000, r.status_code
def pct(v, q): v = sorted(v); return v[min(len(v) - 1, int(round(q * (len(v) - 1))))]
res = []
for nombre, m, p, b, h in OPS:
    for _ in range(5): one(m, p, b, h)
    ms, codes = [], {}
    for _ in range(N):
        t, c = one(m, p, b, h); ms.append(t); codes[c] = codes.get(c, 0) + 1
    res.append({"operacion": nombre, "n": N, "min": round(min(ms), 1), "p50": round(pct(ms, .5), 1), "media": round(st.mean(ms), 1),
                "p95": round(pct(ms, .95), 1), "max": round(max(ms), 1), "codigos": codes, "muestras": [round(x, 2) for x in ms]})
    print(f"{nombre:52} p50={res[-1]['p50']:6} p95={res[-1]['p95']:6} max={res[-1]['max']:6} {codes}")
# ráfaga concurrente: 200 simulaciones con 10 hilos
def burst(workers, total):
    t0 = time.perf_counter(); lat = []
    with cf.ThreadPoolExecutor(workers) as ex:
        for t, c in ex.map(lambda _: one("POST", "/productos/simulaciones", sim, H2), range(total)): lat.append((t, c))
    dur = time.perf_counter() - t0
    return {"hilos": workers, "peticiones": total, "segundos": round(dur, 2), "rps": round(total / dur, 1),
            "p50": round(pct([x for x, _ in lat], .5), 1), "p95": round(pct([x for x, _ in lat], .95), 1),
            "errores": sum(1 for _, c in lat if c != 200)}
cli2 = cli
conc = [burst(w, 200) for w in (1, 5, 10, 20)]
for c in conc: print(c)
out = {"fecha": datetime.datetime.now().isoformat(timespec="seconds"), "base": BASE, "repeticiones": N, "operaciones": res, "concurrencia": conc,
       "nota": "Medición local con API key + JWT en cada petición, ESB y servicios en un mismo proceso, SQLite, cliente en la misma máquina. No representa un entorno en la nube."}
d = pathlib.Path(__file__).resolve().parents[1] / "evidencias"; d.mkdir(exist_ok=True)
(d / "benchmark_local.json").write_text(json.dumps(out, indent=1, ensure_ascii=False), encoding="utf-8")
