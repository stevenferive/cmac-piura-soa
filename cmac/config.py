"""Configuración central. Secretos autogenerados en data/.secrets.json (nunca en el repositorio)."""
import base64, json, os, secrets
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
DATA = ROOT / "data"
DATA.mkdir(exist_ok=True)

def _load_env():
    f = ROOT / ".env"
    if f.exists():
        for line in f.read_text().splitlines():
            line = line.strip()
            if line and not line.startswith("#") and "=" in line:
                k, v = line.split("=", 1)
                os.environ.setdefault(k.strip(), v.strip())
_load_env()

def _secrets():
    f = DATA / ".secrets.json"
    s = json.loads(f.read_text()) if f.exists() else {}
    changed = False
    for k, n in (("jwt", 48), ("data_key", 32), ("index_key", 32), ("internal", 32)):
        if k not in s:
            s[k] = base64.b64encode(secrets.token_bytes(n)).decode(); changed = True
    if changed:
        f.write_text(json.dumps(s))
    return s
_S = _secrets()

GATEWAY_PORT = int(os.getenv("GATEWAY_PORT") or os.getenv("PORT") or 8000)   # PORT: lo inyectan Render/Railway/Fly
GATEWAY_HOST = os.getenv("GATEWAY_HOST", "127.0.0.1")                          # en la nube: 0.0.0.0 (solo el gateway se expone)
SERVICES_PORT = int(os.getenv("SERVICES_PORT", 8001))
CORE_PORT = int(os.getenv("CORE_PORT", 9000))
DEMO_MODE = os.getenv("DEMO_MODE", "true").lower() == "true"
DB_PATH = os.getenv("DB_PATH", str(DATA / "cmac_soa.db"))
JWT_SECRET = os.getenv("JWT_SECRET", _S["jwt"])
JWT_ISS, JWT_AUD = "esb-cmac", "cmac-soa"
DATA_KEY = base64.b64decode(os.getenv("DATA_KEY_B64", _S["data_key"]))
INDEX_KEY = base64.b64decode(_S["index_key"])
ACCESS_TTL = 15 * 60
REFRESH_TTL = 8 * 3600
STEPUP_TTL = 5 * 60
SERVICES_URL = f"http://127.0.0.1:{SERVICES_PORT}"
CORE_URL = f"http://127.0.0.1:{CORE_PORT}"
