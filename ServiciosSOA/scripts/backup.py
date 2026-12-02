"""Respaldo y restauracion de la base de datos.
  python scripts/backup.py respaldar            -> backups/cmac_soa_AAAAmmdd_HHMMSS.db (SQLite) o .sql (PostgreSQL, requiere pg_dump)
  python scripts/backup.py restaurar ARCHIVO    -> reemplaza la base actual por el respaldo (SQLite) o psql < ARCHIVO (PostgreSQL)
  python scripts/backup.py exportar             -> backups/export_AAAAmmdd_HHMMSS.json con todas las tablas (claves enmascaradas)
Detenga el servidor antes de restaurar."""
import sys, os, json, shutil, sqlite3, subprocess, pathlib, datetime
raiz = pathlib.Path(__file__).resolve().parents[1]; sys.path.insert(0, str(raiz))
from shared.persistence import db
destino = raiz / "backups"; destino.mkdir(exist_ok=True); sello = datetime.datetime.now().strftime("%Y%m%d_%H%M%S")
cmd = sys.argv[1] if len(sys.argv) > 1 else "respaldar"
if cmd == "respaldar":
    if db.PG:
        out = destino / f"cmac_soa_{sello}.sql"
        with open(out, "w") as f: subprocess.run(["pg_dump", "--no-owner", db.DATABASE_URL], stdout=f, check=True)
    else:
        out = destino / f"cmac_soa_{sello}.db"; o = sqlite3.connect(db.DB_PATH); d = sqlite3.connect(out); o.backup(d); d.close(); o.close()
    print("Respaldo creado:", out)
elif cmd == "restaurar":
    arch = pathlib.Path(sys.argv[2])
    if db.PG: subprocess.run(["psql", db.DATABASE_URL, "-f", str(arch)], check=True)
    else: shutil.copy(arch, db.DB_PATH)
    print("Base restaurada desde", arch)
elif cmd == "exportar":
    out = destino / f"export_{sello}.json"; datos = {}
    for t in db.TABLAS:
        filas = db.run(f"SELECT * FROM {t}")
        for f in filas:
            if "clave_hash" in f: f["clave_hash"] = "••••••"
        datos[t] = filas
    out.write_text(json.dumps(datos, indent=1, ensure_ascii=False), encoding="utf-8"); print("Exportado:", out, {k: len(v) for k, v in datos.items()})
