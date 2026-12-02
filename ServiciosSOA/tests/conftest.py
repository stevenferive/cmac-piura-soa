import os, sys, pathlib, tempfile, pytest
sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[1]))
os.environ["SOA_DB_PATH"] = os.path.join(tempfile.mkdtemp(), "t.db"); os.environ["SOA_RESET"] = "1"
os.environ["SOA_RATE_LIMIT"] = "0"; os.environ["SOA_JWT_SECRET"] = "secreto-de-pruebas"
os.environ.pop("DATABASE_URL", None)
from fastapi.testclient import TestClient
K1, K2 = "con01-demo-key", "con02-demo-key"
@pytest.fixture(scope="session")
def client():
    import main
    with TestClient(main.app) as c: yield c
@pytest.fixture(scope="session")
def tok(client):
    def login(usuario, clave, key):
        r = client.post("/esb/v1/auth/login", json={"usuario": usuario, "clave": clave}, headers={"X-Api-Key": key})
        assert r.status_code == 200, r.text
        return {"X-Api-Key": key, "Authorization": "Bearer " + r.json()["data"]["token"]}
    return {"asesor": login("asesor1", "Asesor#2026", K1), "auditor": login("auditor1", "Auditor#2026", K1), "admin": login("admin1", "Admin#2026", K1),
            "socio1": login("41000001", "Socio#0001", K2), "socio2": login("41000002", "Socio#0002", K2)}
