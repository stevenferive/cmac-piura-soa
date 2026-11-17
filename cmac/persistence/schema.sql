-- Esquemas lógicos por dominio (prefijos): usr_ cli_ prd_ sol_ rsk_ des_ ntf_ aud_ sys_
CREATE TABLE IF NOT EXISTS usr_usuarios(
  id INTEGER PRIMARY KEY AUTOINCREMENT, usuario TEXT UNIQUE NOT NULL, rol TEXT NOT NULL,
  pass_hash TEXT NOT NULL, cliente_id TEXT, nombre TEXT, totp_secret_enc TEXT, rostro_enc TEXT,
  intentos INTEGER DEFAULT 0, bloqueado_hasta REAL DEFAULT 0, creado TEXT DEFAULT CURRENT_TIMESTAMP);
CREATE TABLE IF NOT EXISTS usr_refresh(jti TEXT PRIMARY KEY, usuario_id INTEGER, exp REAL, revocado INTEGER DEFAULT 0);
CREATE TABLE IF NOT EXISTS cli_clientes(
  id TEXT PRIMARY KEY, dni_enc TEXT NOT NULL, dni_idx TEXT UNIQUE NOT NULL, nombres TEXT, apellidos TEXT,
  telefono_enc TEXT, email_enc TEXT, ingreso_mensual REAL, estado TEXT DEFAULT 'ACTIVO',
  mora_dias INTEGER DEFAULT 0, score_base INTEGER DEFAULT 650, creado TEXT DEFAULT CURRENT_TIMESTAMP);
CREATE TABLE IF NOT EXISTS cli_cuentas(nro_cuenta TEXT PRIMARY KEY, cliente_id TEXT, tipo TEXT, moneda TEXT DEFAULT 'PEN');
CREATE TABLE IF NOT EXISTS prd_productos(
  codigo TEXT PRIMARY KEY, nombre TEXT, tipo TEXT, tea REAL, plazo_min INTEGER, plazo_max INTEGER,
  monto_min REAL, monto_max REAL, vigente INTEGER DEFAULT 1);
CREATE TABLE IF NOT EXISTS sol_solicitudes(
  id TEXT PRIMARY KEY, cliente_id TEXT, producto TEXT, monto REAL, plazo INTEGER, cuota REAL,
  estado TEXT, score INTEGER, ratio REAL, motivo TEXT, canal TEXT, idem_key TEXT UNIQUE,
  asesor TEXT, creado TEXT DEFAULT CURRENT_TIMESTAMP, actualizado TEXT DEFAULT CURRENT_TIMESTAMP);
CREATE TABLE IF NOT EXISTS rsk_evaluaciones(
  id INTEGER PRIMARY KEY AUTOINCREMENT, solicitud_id TEXT, score INTEGER, ratio REAL,
  recomendacion TEXT, detalle TEXT, creado TEXT DEFAULT CURRENT_TIMESTAMP);
CREATE TABLE IF NOT EXISTS des_desembolsos(
  id TEXT PRIMARY KEY, solicitud_id TEXT UNIQUE, monto REAL, nro_operacion_core TEXT,
  estado TEXT, usuario TEXT, creado TEXT DEFAULT CURRENT_TIMESTAMP);
CREATE TABLE IF NOT EXISTS ntf_notificaciones(
  id INTEGER PRIMARY KEY AUTOINCREMENT, cliente_id TEXT, canal TEXT, asunto TEXT, mensaje TEXT,
  estado TEXT, ref TEXT, creado TEXT DEFAULT CURRENT_TIMESTAMP);
CREATE TABLE IF NOT EXISTS aud_operaciones(
  id INTEGER PRIMARY KEY AUTOINCREMENT, ts TEXT, usuario TEXT, rol TEXT, accion TEXT, recurso TEXT,
  resultado TEXT, corr TEXT, prev_hash TEXT, hash TEXT);
CREATE TABLE IF NOT EXISTS aud_trazas(
  id INTEGER PRIMARY KEY AUTOINCREMENT, ts TEXT, corr TEXT, consumidor TEXT, usuario TEXT, metodo TEXT,
  ruta TEXT, ruta_id TEXT, servicio TEXT, status INTEGER, latencia_ms INTEGER, transformaciones TEXT);
CREATE TABLE IF NOT EXISTS sys_outbox(
  id INTEGER PRIMARY KEY AUTOINCREMENT, tipo TEXT, payload TEXT, estado TEXT DEFAULT 'PENDIENTE',
  intentos INTEGER DEFAULT 0, creado TEXT DEFAULT CURRENT_TIMESTAMP);
