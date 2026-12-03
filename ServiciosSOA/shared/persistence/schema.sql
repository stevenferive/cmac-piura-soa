-- BD empresarial compartida: esquemas logicos por prefijo de dominio (solo accede el Proyecto 3)
CREATE TABLE IF NOT EXISTS cli_clientes(
  cliente_id TEXT PRIMARY KEY, dni TEXT UNIQUE NOT NULL, nombre TEXT NOT NULL, tipo TEXT NOT NULL,
  ciudad TEXT, email TEXT, telefono TEXT, estado TEXT NOT NULL DEFAULT 'ACTIVO',
  ingreso_mensual REAL NOT NULL, deuda_mensual REAL NOT NULL DEFAULT 0, mora_dias INTEGER NOT NULL DEFAULT 0,
  score_buro INTEGER NOT NULL);
CREATE TABLE IF NOT EXISTS prd_productos(
  codigo TEXT PRIMARY KEY, nombre TEXT NOT NULL, tipo TEXT NOT NULL, tea REAL, monto_min REAL, monto_max REAL,
  plazo_min INTEGER, plazo_max INTEGER, vigente INTEGER NOT NULL DEFAULT 1);
CREATE TABLE IF NOT EXISTS sol_solicitudes(
  solicitud_id TEXT PRIMARY KEY, cliente_id TEXT NOT NULL, producto TEXT NOT NULL, monto REAL NOT NULL,
  plazo_meses INTEGER NOT NULL, tea REAL NOT NULL, cuota REAL NOT NULL, canal TEXT NOT NULL, origen TEXT NOT NULL,
  asesor_id TEXT, estado TEXT NOT NULL, motivo TEXT, score INTEGER, ratio REAL, creado TEXT NOT NULL);
CREATE TABLE IF NOT EXISTS rsk_evaluaciones(
  evaluacion_id TEXT PRIMARY KEY, solicitud_ref TEXT, cliente_id TEXT, score INTEGER, ratio REAL,
  nivel TEXT, recomendacion TEXT, creado TEXT);
CREATE TABLE IF NOT EXISTS des_desembolsos(
  desembolso_id TEXT PRIMARY KEY, solicitud_id TEXT NOT NULL, monto REAL NOT NULL, cuenta_destino TEXT NOT NULL,
  estado TEXT NOT NULL, operacion TEXT NOT NULL, creado TEXT NOT NULL);
CREATE TABLE IF NOT EXISTS ntf_notificaciones(
  notificacion_id TEXT PRIMARY KEY, solicitud_id TEXT, destinatario TEXT, medio TEXT, evento TEXT, mensaje TEXT,
  estado TEXT, creado TEXT);
CREATE TABLE IF NOT EXISTS aud_operaciones(
  id INTEGER PRIMARY KEY AUTOINCREMENT, correlacion TEXT, consumidor TEXT, metodo TEXT, ruta TEXT,
  servicio TEXT, estado INTEGER, latencia_ms REAL, creado TEXT, usuario TEXT);

CREATE TABLE IF NOT EXISTS seg_usuarios(
  usuario TEXT PRIMARY KEY, clave_hash TEXT NOT NULL, nombre TEXT NOT NULL, rol TEXT NOT NULL,
  consumidor TEXT NOT NULL, cliente_id TEXT, activo INTEGER NOT NULL DEFAULT 1);
CREATE TABLE IF NOT EXISTS aud_eventos(
  id INTEGER PRIMARY KEY AUTOINCREMENT, correlacion TEXT, usuario TEXT, evento TEXT NOT NULL, entidad TEXT,
  entidad_id TEXT, detalle TEXT, creado TEXT NOT NULL);
CREATE TABLE IF NOT EXISTS seg_afiliaciones(
  afiliacion_id TEXT PRIMARY KEY, dni TEXT NOT NULL, nombre TEXT NOT NULL, ciudad TEXT, telefono TEXT, ingreso_mensual REAL NOT NULL,
  estado TEXT NOT NULL DEFAULT 'PENDIENTE', motivo TEXT, cliente_id TEXT, resuelto_por TEXT, creado TEXT NOT NULL, resuelto TEXT);
