"""Pruebas E2E contra el sistema en ejecución (run_demo.py). Cubre la rúbrica: servicios, API, consumo, reutilización, proceso, seguridad."""
import base64, time, uuid, os
import httpx, pytest
from cmac import config
from cmac.persistence import db
from cmac.security import crypto, tokens

G = f"http://127.0.0.1:{config.GATEWAY_PORT}/esb/v1"
K1, K2 = {"X-Api-Key": "fenix-key-demo"}, {"X-Api-Key": "app-key-demo"}
KC = {"X-Api-Key": "consola-key-demo"}

_CACHE = {}
def login(u, p, k, fresh=False):
    if not fresh and (u, p, k["X-Api-Key"]) in _CACHE: return _CACHE[(u, p, k["X-Api-Key"])]
    r = httpx.post(f"{G}/auth/login", json={"usuario": u, "password": p}, headers=k); assert r.status_code == 200, r.text
    _CACHE[(u, p, k["X-Api-Key"])] = r.json()["data"]; return r.json()["data"]
def H(tok, k): return {**k, "Authorization": f"Bearer {tok}"}
def totp_para(usuario):
    u = db.q1("SELECT * FROM usr_usuarios WHERE usuario=?", (usuario,)); return tokens.totp(crypto.dec(u["totp_secret_enc"], usuario))
def stepup(tok, usuario, k):
    r = httpx.post(f"{G}/auth/stepup/totp", json={"codigo": totp_para(usuario)}, headers=H(tok, k)); assert r.status_code == 200, r.text
    return r.json()["data"]["accessToken"]

@pytest.fixture(scope="module", autouse=True)
def core_ok():
    httpx.post(f"http://127.0.0.1:{config.CORE_PORT}/_admin/falla", json={"activo": False}); yield
    httpx.post(f"http://127.0.0.1:{config.CORE_PORT}/_admin/falla", json={"activo": False})

# ---------- Seguridad: autenticación / canal / RBAC
def test_01_login_ok_y_envelope():
    d = login("asesor1", "Asesor#2026", K1); assert d["rol"] == "ASESOR" and d["accessToken"]
def test_02_login_invalido_mensaje_generico():
    r = httpx.post(f"{G}/auth/login", json={"usuario": "asesor1", "password": "mala"}, headers=K1); assert r.status_code == 401
    r2 = httpx.post(f"{G}/auth/login", json={"usuario": "noexiste", "password": "x"}, headers=K1); assert r.json()["error"] == r2.json()["error"]
def test_03_cliente_no_entra_a_fenix_ni_asesor_a_app():
    assert httpx.post(f"{G}/auth/login", json={"usuario": "cliente1", "password": "Cliente#2026"}, headers=K1).status_code == 403
    assert httpx.post(f"{G}/auth/login", json={"usuario": "asesor1", "password": "Asesor#2026"}, headers=K2).status_code == 403
def test_04_sin_token_401_y_sin_apikey_401():
    assert httpx.get(f"{G}/solicitudes", headers=K1).status_code == 401
    assert httpx.get(f"{G}/solicitudes").status_code == 401
def test_05_rbac_gateway_cliente_no_ve_riesgo():
    t = login("cliente1", "Cliente#2026", K2)["accessToken"]
    assert httpx.get(f"{G}/riesgo/evaluaciones", headers=H(t, K2)).status_code == 403
def test_06_jwt_manipulado_rechazado():
    t = login("cliente1", "Cliente#2026", K2)["accessToken"]; mal = t[:-4] + "AAAA"
    assert httpx.get(f"{G}/solicitudes", headers=H(mal, K2)).status_code == 401

# ---------- Proceso de negocio completo (orquestación SRV01) + reutilización por 2 canales
def test_07_producto_publico_reutilizado_por_ambos_canales():
    a = httpx.get(f"{G}/productos", headers=K1).json(); b = httpx.get(f"{G}/productos", headers=K2).json()
    assert a["data"] == b["data"] and a["meta"]["consumidor"] != b["meta"]["consumidor"] and len(a["data"]) == 6
def test_08_simulador_cuota():
    r = httpx.post(f"{G}/productos/simular", json={"producto": "CRE-PYME", "monto": 8000, "plazoMeses": 24}, headers=K2).json()
    assert r["ok"] and abs(r["data"]["cuota"] - 458.26) < 0.01
def test_09_con01_registra_solicitud_aprobada_automatica():
    t = login("asesor1", "Asesor#2026", K1)["accessToken"]
    r = httpx.post(f"{G}/solicitudes", json={"clienteId": "CLI-0003", "producto": "CRE-PYME", "monto": 8000, "plazoMeses": 24}, headers={**H(t, K1), "Idempotency-Key": uuid.uuid4().hex})
    assert r.status_code == 201, r.text; d = r.json()["data"]; assert d["estado"] == "APROBADA" and d["canal"] == "CON01-FENIX" and d["score"] >= 700
def test_10_con02_formato_app_transformado_por_esb():
    t = login("cliente2", "Cliente#2026", K2)["accessToken"]
    r = httpx.post(f"{G}/solicitudes", json={"tipo": "CRE-CONS", "importe": 9000, "cuotas": 24}, headers={**H(t, K2), "Idempotency-Key": uuid.uuid4().hex}).json()
    assert r["ok"] and "formato_app→canónico" in r["meta"]["transformaciones"] and r["data"]["clienteId"] == "CLI-0002"
def test_11_cliente_no_habilitado_422():
    t = login("asesor1", "Asesor#2026", K1)["accessToken"]
    r = httpx.post(f"{G}/solicitudes", json={"clienteId": "CLI-0005", "producto": "CRE-PYME", "monto": 5000, "plazoMeses": 12}, headers=H(t, K1))
    assert r.status_code == 422 and "Mora mayor a 30 días" in r.json()["error"]["motivos"]
def test_12_cliente_no_puede_pedir_a_nombre_de_otro():
    t = login("cliente1", "Cliente#2026", K2)["accessToken"]
    r = httpx.post(f"{G}/solicitudes", json={"clienteId": "CLI-0003", "producto": "CRE-PYME", "monto": 5000, "plazoMeses": 12}, headers=H(t, K2)); assert r.status_code == 403
def test_13_idempotencia_no_duplica():
    t = login("asesor1", "Asesor#2026", K1)["accessToken"]; k = uuid.uuid4().hex; body = {"clienteId": "CLI-0006", "producto": "CRE-PYME", "monto": 6000, "plazoMeses": 18}
    a = httpx.post(f"{G}/solicitudes", json=body, headers={**H(t, K1), "Idempotency-Key": k}).json()["data"]
    b = httpx.post(f"{G}/solicitudes", json=body, headers={**H(t, K1), "Idempotency-Key": k}).json()["data"]
    assert a["solicitudId"] == b["solicitudId"] and b.get("reutilizada")
def test_14_validacion_de_entrada():
    t = login("asesor1", "Asesor#2026", K1)["accessToken"]
    r = httpx.post(f"{G}/solicitudes", json={"clienteId": "x'; DROP TABLE--", "producto": "CRE-PYME", "monto": -5, "plazoMeses": 999}, headers=H(t, K1)); assert r.status_code == 422

# ---------- Datos sensibles
def test_15_dni_cifrado_en_bd_y_enmascarado_en_api():
    fila = db.q1("SELECT dni_enc FROM cli_clientes WHERE id='CLI-0001'"); assert "70000001" not in fila["dni_enc"] and fila["dni_enc"].startswith("v1:")
    t = login("asesor1", "Asesor#2026", K1)["accessToken"]
    c = httpx.get(f"{G}/clientes/CLI-0001", headers=H(t, K1)).json()["data"]; assert c["dni"] == "*****001" and c["datosProtegidos"]
def test_16_revelar_datos_exige_stepup_y_se_audita():
    t = login("asesor1", "Asesor#2026", K1)["accessToken"]
    assert httpx.get(f"{G}/clientes/CLI-0001?revelar=true", headers=H(t, K1)).status_code == 403
    t2 = stepup(t, "asesor1", K1); c = httpx.get(f"{G}/clientes/CLI-0001?revelar=true", headers=H(t2, K1)).json()["data"]; assert c["dni"] == "70000001"
    assert db.q1("SELECT 1 FROM aud_operaciones WHERE accion='REVELAR_DATOS_PERSONALES'")
def test_17_cliente_solo_ve_sus_datos():
    t = login("cliente1", "Cliente#2026", K2)["accessToken"]
    assert httpx.get(f"{G}/clientes/CLI-0002", headers=H(t, K2)).status_code == 403

# ---------- Híbrido: core legado SOAP + desembolso con step-up + resiliencia
def test_18_saldo_via_core_legado_soap():
    t = login("cliente1", "Cliente#2026", K2)["accessToken"]; ctas = httpx.get(f"{G}/cuentas", headers=H(t, K2)).json()["data"]
    r = httpx.get(f"{G}/cuentas/{ctas[0]['cuenta']}/saldo", headers=H(t, K2)).json(); assert r["ok"] and r["data"]["origen"] == "CORE-LEGADO" and r["data"]["saldo"] == 12450.75
def test_19_cliente_no_consulta_cuenta_ajena():
    t = login("cliente1", "Cliente#2026", K2)["accessToken"]; assert httpx.get(f"{G}/cuentas/0010-0000123457/saldo", headers=H(t, K2)).status_code == 403
def _aprobada():
    t = login("asesor1", "Asesor#2026", K1)["accessToken"]
    return t, httpx.post(f"{G}/solicitudes", json={"clienteId": "CLI-0003", "producto": "CRE-PYME", "monto": 7000, "plazoMeses": 20}, headers={**H(t, K1), "Idempotency-Key": uuid.uuid4().hex}).json()["data"]["solicitudId"]
def test_20_desembolso_sin_stepup_403():
    t, sid = _aprobada(); assert httpx.post(f"{G}/desembolsos", json={"solicitudId": sid}, headers=H(t, K1)).status_code == 403
def test_21_desembolso_con_token_digital_registra_en_core():
    t, sid = _aprobada(); t2 = stepup(t, "asesor1", K1)
    r = httpx.post(f"{G}/desembolsos", json={"solicitudId": sid}, headers=H(t2, K1), timeout=20); assert r.status_code == 200, r.text
    d = r.json()["data"]; assert d["estado"] == "DESEMBOLSADO" and d["nroOperacionCore"].startswith("OP")
    assert httpx.get(f"{G}/solicitudes/{sid}", headers=H(t2, K1)).json()["data"]["estado"] == "DESEMBOLSADA"
def test_22_caida_del_core_cola_y_reintento_sin_duplicar():
    t, sid = _aprobada(); t2 = stepup(t, "asesor1", K1)
    httpx.post(f"http://127.0.0.1:{config.CORE_PORT}/_admin/falla", json={"activo": True})
    r = httpx.post(f"{G}/desembolsos", json={"solicitudId": sid}, headers=H(t2, K1), timeout=30)
    assert r.status_code == 202 and r.json()["data"]["estado"] == "PENDIENTE_CORE"
    httpx.post(f"http://127.0.0.1:{config.CORE_PORT}/_admin/falla", json={"activo": False}); time.sleep(13)   # el breaker se recupera
    r2 = httpx.post(f"{G}/desembolsos/reintentar", json={}, headers=H(t2, K1), timeout=30).json()["data"]["procesados"]
    assert any(x["solicitudId"] == sid and x["estado"] == "DESEMBOLSADO" for x in r2)
    assert httpx.post(f"{G}/desembolsos", json={"solicitudId": sid}, headers=H(t2, K1)).json()["data"].get("reutilizado")
    assert db.q1("SELECT COUNT(*) n FROM des_desembolsos WHERE solicitud_id=?", (sid,))["n"] == 1

# ---------- Registro, claves, auditoría, admin
def test_23_registro_cliente_guarda_en_bd_cifrado():
    u = "t" + uuid.uuid4().hex[:7]; dni = str(int(uuid.uuid4().int % 90000000) + 10000000)
    body = {"dni": dni, "nombres": "Ana", "apellidos": "Prueba Test", "telefono": "987654321", "email": "ana@example.pe", "ingresoMensual": 2500, "usuario": u, "password": "Clave#Segura1"}
    assert httpx.post(f"{G}/auth/registro", json={**body, "password": "debil"}, headers=K2).status_code == 422
    r = httpx.post(f"{G}/auth/registro", json=body, headers=K2); assert r.status_code == 201, r.text
    assert httpx.post(f"{G}/auth/registro", json=body, headers=K2).status_code in (409, 429)
    assert login(u, "Clave#Segura1", K2)["rol"] == "CLIENTE" and dni not in db.q1("SELECT dni_enc FROM cli_clientes ORDER BY creado DESC, id DESC LIMIT 1")["dni_enc"]
def test_24_refresh_rotativo():
    d = login("cliente1", "Cliente#2026", K2, fresh=True); r = httpx.post(f"{G}/auth/refresh", json={"refreshToken": d["refreshToken"]}, headers=K2); assert r.status_code == 200
    assert httpx.post(f"{G}/auth/refresh", json={"refreshToken": d["refreshToken"]}, headers=K2).status_code == 401
def test_25_auditoria_con_cadena_de_hashes_integra():
    t = login("admin", "Admin#2026", KC)["accessToken"]; r = httpx.get(f"{G}/admin/auditoria/verificar", headers=H(t, KC)).json()["data"]; assert r["integra"] and r["total"] > 5
def test_26_admin_solo_admin():
    t = login("cliente1", "Cliente#2026", K2)["accessToken"]; assert httpx.get(f"{G}/admin/db/tablas", headers=H(t, K2)).status_code == 403
def test_27_bloqueo_por_intentos_fallidos():
    for _ in range(5): httpx.post(f"{G}/auth/login", json={"usuario": "cliente2", "password": "x"}, headers=K2)
    assert httpx.post(f"{G}/auth/login", json={"usuario": "cliente2", "password": "Cliente#2026"}, headers=K2).status_code == 423
    db.ex("UPDATE usr_usuarios SET intentos=0,bloqueado_hasta=0 WHERE usuario='cliente2'")
