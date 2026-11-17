#!/usr/bin/env python3
"""Levanta el demo completo: Core legado (SOAP) + Servicios SOA (SRV01-06) + API Gateway/ESB + canales web."""
import os, signal, subprocess, sys, time, urllib.request
from pathlib import Path
ROOT = Path(__file__).parent
sys.path.insert(0, str(ROOT))
from cmac import config

if "--reset" in sys.argv and Path(config.DB_PATH).exists():
    for suf in ("", "-wal", "-shm"):
        Path(config.DB_PATH + suf).unlink(missing_ok=True)
    print("Base de datos reiniciada.")
from cmac.persistence import seed; seed.run()   # la BD se crea ANTES de levantar procesos

PY, env = sys.executable, {**os.environ, "PYTHONPATH": str(ROOT)}
cmds = {
    "CORE-LEGADO (SOAP)": [PY, "legacy_core/core_server.py", str(config.CORE_PORT)],
    "SERVICIOS SRV01-06": [PY, "-m", "uvicorn", "cmac.services.app:app", "--port", str(config.SERVICES_PORT), "--log-level", "warning"],
    "GATEWAY / ESB": [PY, "-m", "uvicorn", "cmac.gateway.app:app", "--host", config.GATEWAY_HOST, "--port", str(config.GATEWAY_PORT), "--log-level", "warning"],
}
procs = [subprocess.Popen(c, cwd=ROOT, env=env) for c in cmds.values()]

def esperar(url, n=40):
    for _ in range(n):
        try:
            urllib.request.urlopen(url, timeout=1); return True
        except Exception: time.sleep(0.5)
    return False

ok = all(esperar(u) for u in (f"http://127.0.0.1:{config.CORE_PORT}/health", f"{config.SERVICES_URL}/health", f"http://127.0.0.1:{config.GATEWAY_PORT}/esb/v1/health"))
print("\n" + ("=" * 66))
print(" CMAC PIURA · SOA HÍBRIDA · APF3 (demo académico)" if ok else " ERROR: algún componente no arrancó")
print("=" * 66)
g = f"http://127.0.0.1:{config.GATEWAY_PORT}"
print(f" Portada ................ {g}/")
print(f" CON01 Fénix (asesores) . {g}/fenix/        asesor1 / Asesor#2026")
print(f" CON02 Caja Piura App ... {g}/app/          cliente1 / Cliente#2026")
print(f" Observatorio (admin) ... {g}/consola/      admin / Admin#2026")
print(f" Swagger servicios ...... {config.SERVICES_URL}/docs")
print(" Ctrl+C para detener todo.\n")
def parar(*_):
    for p in procs: p.terminate()
    sys.exit(0)
signal.signal(signal.SIGINT, parar); signal.signal(signal.SIGTERM, parar)
while True:
    time.sleep(1)
    if any(p.poll() is not None for p in procs): parar()
