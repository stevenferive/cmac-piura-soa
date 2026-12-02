"""Datos FICTICIOS para la demostracion academica (no son datos de CMAC Piura)."""
from shared.persistence import db
from shared import security
CLIENTES = [
 ("CLI-0001","41000001","Rosa Maribel Cruz Ato (ficticio)","PERSONA","Piura","rcruz@demo.test","999000001","ACTIVO",3500,300,0,780),
 ("CLI-0002","41000002","Bodega Don Lucho E.I.R.L. (ficticio)","MYPE","Sullana","dlucho@demo.test","999000002","ACTIVO",6200,900,0,720),
 ("CLI-0003","41000003","Agroexport Chira S.A.C. (ficticio)","MYPE","Piura","achira@demo.test","999000003","ACTIVO",12000,2500,5,690),
 ("CLI-0004","41000004","Julio Cesar Mego Yarlequé (ficticio)","PERSONA","Paita","jmego@demo.test","999000004","ACTIVO",1800,700,0,610),
 ("CLI-0005","41000005","Carmen Elena Sosa Ruiz (ficticio)","PERSONA","Piura","csosa@demo.test","999000005","SUSPENDIDO",2500,200,45,420),
 ("CLI-0006","41000006","Pesquera Tallán S.R.L. (ficticio)","MYPE","Paita","ptallan@demo.test","999000006","ACTIVO",9000,1200,0,740),
]
PRODUCTOS = [
 ("CRE-PYME","Crédito Pyme capital de trabajo","CREDITO",32.0,1000,150000,6,48),
 ("CRE-AGRO","Crédito agropecuario","CREDITO",28.0,1000,100000,6,36),
 ("CRE-CONS","Crédito de consumo por planilla","CREDITO",30.0,500,30000,6,60),
 ("CRE-PREN","Crédito prendario","CREDITO",36.0,300,20000,3,24),
 ("AHO-PLUS","Ahorro Plus","AHORRO",3.5,None,None,None,None),
 ("DPF-360","Depósito a plazo fijo 360 días","AHORRO",6.0,1000,None,12,12),
]
USUARIOS = [  # (usuario, clave, nombre, rol, consumidor, cliente_id)  -- claves de DEMO, se cambian por variables en produccion
 ("asesor1", "Asesor#2026", "Ana Lucía Vargas (asesora, ficticia)", "asesor", "CON01", None),
 ("comite1", "Comite#2026", "Comité de Créditos (ficticio)", "asesor", "CON01", None),
 ("auditor1", "Auditor#2026", "Auditoría Interna (ficticia)", "auditor", "CON01", None),
 ("admin1", "Admin#2026", "Administrador de plataforma (ficticio)", "admin", "CON01", None),
 ("41000001", "Socio#0001", "Rosa Maribel Cruz Ato (ficticio)", "socio", "CON02", "CLI-0001"),
 ("41000002", "Socio#0002", "Bodega Don Lucho E.I.R.L. (ficticio)", "socio", "CON02", "CLI-0002"),
 ("41000004", "Socio#0004", "Julio Cesar Mego Yarlequé (ficticio)", "socio", "CON02", "CLI-0004"),
]
def load():
    db.init(reset=True)
    for r in CLIENTES: db.run("INSERT INTO cli_clientes VALUES(?,?,?,?,?,?,?,?,?,?,?,?)", r, commit=True)
    for u, k, n, rol, con, cli in USUARIOS:
        db.run("INSERT INTO seg_usuarios VALUES(?,?,?,?,?,?,1)", (u, security.hash_clave(k), n, rol, con, cli), commit=True)
    for r in PRODUCTOS: db.run("INSERT INTO prd_productos VALUES(?,?,?,?,?,?,?,?,1)", r, commit=True)
if __name__ == "__main__":
    load(); print("Datos de prueba cargados (6 clientes, 6 productos).")
