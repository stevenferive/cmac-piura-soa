from cmac.persistence import db
from cmac.security import crypto, tokens

CLIENTES = [  # DATOS FICTICIOS para demostración académica
    ("CLI-0001", "70000001", "Rosa", "Aguilar Ramos", "951000001", "rosa.aguilar@example.pe", 3200, "ACTIVO", 0, 720),
    ("CLI-0002", "70000002", "Luis", "Carrasco Vera", "951000002", "luis.carrasco@example.pe", 2400, "ACTIVO", 0, 640),
    ("CLI-0003", "70000003", "Marta", "Paucar Díaz", "951000003", "marta.paucar@example.pe", 5100, "ACTIVO", 0, 780),
    ("CLI-0004", "70000004", "Jorge", "Navarro Silva", "951000004", "jorge.navarro@example.pe", 1800, "ACTIVO", 12, 560),
    ("CLI-0005", "70000005", "Elena", "Ruiz Castro", "951000005", "elena.ruiz@example.pe", 2900, "SUSPENDIDO", 45, 480),
    ("CLI-0006", "70000006", "Pedro", "Zapata León", "951000006", "pedro.zapata@example.pe", 4200, "ACTIVO", 0, 700),
]
PRODUCTOS = [
    ("CRE-PYME", "Crédito Mype Capital de Trabajo", "CREDITO", 0.38, 6, 48, 1000, 60000),
    ("CRE-CONS", "Crédito Consumo", "CREDITO", 0.45, 6, 36, 500, 20000),
    ("CRE-AGRO", "Crédito Agropecuario", "CREDITO", 0.32, 6, 36, 1000, 50000),
    ("CRE-RITMO", "Crédito Revolvente Ritmo", "CREDITO", 0.42, 6, 24, 300, 10000),
    ("AHO-CTA", "Cuenta de Ahorro Digital", "AHORRO", 0.005, 0, 0, 10, 500000),
    ("AHO-PLAZO", "Depósito a Plazo Fijo", "AHORRO", 0.055, 3, 36, 500, 1000000),
]
USUARIOS = [  # usuario, rol, clave, cliente_id, nombre
    ("asesor1", "ASESOR", "Asesor#2026", None, "Carla Mendoza (Asesora de Negocios)"),
    ("analista1", "ANALISTA", "Analista#2026", None, "Diego Torres (Analista de Riesgos)"),
    ("comite1", "COMITE", "Comite#2026", None, "Patricia Gómez (Comité de Créditos)"),
    ("admin", "ADMIN", "Admin#2026", None, "Administrador de Plataforma"),
    ("cliente1", "CLIENTE", "Cliente#2026", "CLI-0001", "Rosa Aguilar Ramos"),
    ("cliente2", "CLIENTE", "Cliente#2026", "CLI-0002", "Luis Carrasco Vera"),
]
def run():
    db.init()
    if db.q1("SELECT 1 FROM cli_clientes LIMIT 1"): return False
    for i, (cid, dni, n, a, tel, em, ing, est, mora, sc) in enumerate(CLIENTES):
        db.ex("INSERT INTO cli_clientes(id,dni_enc,dni_idx,nombres,apellidos,telefono_enc,email_enc,ingreso_mensual,estado,mora_dias,score_base) VALUES(?,?,?,?,?,?,?,?,?,?,?)",
              (cid, crypto.enc(dni, cid), crypto.blind_index(dni), n, a, crypto.enc(tel, cid), crypto.enc(em, cid), ing, est, mora, sc))
        db.ex("INSERT INTO cli_cuentas VALUES(?,?,?,?)", (f"0010-00001234{56+i}", cid, "AHORRO", "PEN"))
    for p in PRODUCTOS: db.ex("INSERT INTO prd_productos(codigo,nombre,tipo,tea,plazo_min,plazo_max,monto_min,monto_max) VALUES(?,?,?,?,?,?,?,?)", p)
    for u, rol, pw, cid, nom in USUARIOS:
        db.ex("INSERT INTO usr_usuarios(usuario,rol,pass_hash,cliente_id,nombre,totp_secret_enc) VALUES(?,?,?,?,?,?)",
              (u, rol, crypto.hash_password(pw), cid, nom, crypto.enc(tokens.totp_nuevo_secreto(), u)))
    return True
