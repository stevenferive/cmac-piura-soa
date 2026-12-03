"""Acceso a datos con dos motores: SQLite (por defecto, desarrollo) y PostgreSQL (DATABASE_URL, produccion).
El SQL del proyecto usa marcadores '?'; para PostgreSQL se traducen a '%s'. Solo el Proyecto 3 toca la BD."""
import os, pathlib, sqlite3, threading
DATABASE_URL = os.environ.get("DATABASE_URL", "")
PG = DATABASE_URL.startswith(("postgres://", "postgresql://"))
DB_PATH = os.environ.get("SOA_DB_PATH", str(pathlib.Path(__file__).resolve().parents[2] / "cmac_soa.db"))
MOTOR = "postgresql" if PG else "sqlite"
_lock = threading.Lock()
def _pg():
    import psycopg
    from psycopg.rows import dict_row
    url = DATABASE_URL.replace("postgres://", "postgresql://", 1)
    return psycopg.connect(url, row_factory=dict_row)
def conn():
    c = sqlite3.connect(DB_PATH, check_same_thread=False); c.row_factory = sqlite3.Row; return c
def run(sql, args=(), one=False, commit=False):
    if PG:
        with _pg() as c:
            cur = c.execute(sql.replace("?", "%s"), args)
            rows = cur.fetchall() if cur.description else []
            c.commit()
        rows = [dict(r) for r in rows]
    else:
        with _lock:
            c = conn()
            try:
                cur = c.execute(sql, args)
                if commit: c.commit()
                rows = [dict(r) for r in cur.fetchall()]
            finally:
                c.close()
    return (rows[0] if rows else None) if one else rows
def next_id(prefix, table):
    """Correlativo por dominio. Se calcula sobre el mayor sufijo existente (no sobre COUNT) para no repetir ids."""
    col = {"sol_solicitudes": "solicitud_id", "des_desembolsos": "desembolso_id", "ntf_notificaciones": "notificacion_id",
           "rsk_evaluaciones": "evaluacion_id"}.get(table)
    if not col:
        n = run(f"SELECT COUNT(*) n FROM {table}", one=True)["n"] + 1
    else:
        ids = [r[col] for r in run(f"SELECT {col} FROM {table}")]
        n = max([int(i.rsplit("-", 1)[1]) for i in ids if i.startswith(prefix + "-")] or [0]) + 1
    return f"{prefix}-{n:06d}"
def _schema():
    s = pathlib.Path(__file__).with_name("schema.sql").read_text(encoding="utf-8")
    if PG: s = s.replace("INTEGER PRIMARY KEY AUTOINCREMENT", "SERIAL PRIMARY KEY").replace(" REAL", " DOUBLE PRECISION")
    return s
TABLAS = ["seg_afiliaciones", "aud_eventos", "aud_operaciones", "ntf_notificaciones", "des_desembolsos", "rsk_evaluaciones", "sol_solicitudes",
          "prd_productos", "seg_usuarios", "cli_clientes"]
def init(reset=False):
    if PG:
        with _pg() as c:
            if reset:
                for t in TABLAS: c.execute(f"DROP TABLE IF EXISTS {t} CASCADE")
            for stmt in [x.strip() for x in _schema().split(";") if x.strip()]: c.execute(stmt)
            c.commit()
        return
    if reset and os.path.exists(DB_PATH): os.remove(DB_PATH)
    c = conn(); c.executescript(_schema()); c.commit(); c.close()
def existe():
    if PG:
        try: return bool(run("SELECT 1 AS x FROM information_schema.tables WHERE table_name='cli_clientes'"))
        except Exception: return False
    return os.path.exists(DB_PATH)

def asegurar_esquema():
    """Crea las tablas que falten (CREATE IF NOT EXISTS) sin borrar datos: permite actualizar una BD ya existente."""
    if PG:
        with _pg() as c:
            for stmt in [x.strip() for x in _schema().split(";") if x.strip()]: c.execute(stmt)
            c.commit()
    else:
        c = conn(); c.executescript(_schema()); c.commit(); c.close()
