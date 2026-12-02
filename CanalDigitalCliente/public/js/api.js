/* Cliente del ESB. UNICO punto de salida de la aplicacion: toda peticion lleva X-Api-Key (identidad de la app)
   y Authorization: Bearer <JWT> (identidad del usuario). Cada llamada se publica en la bitacora de integracion. */
const SERVIDOR_APK = "https://cmac-soa-6h6e.onrender.com";
const KEYS = { CON01: "con01-demo-key", CON02: "con02-demo-key" };
export class ClienteESB {
  constructor(consumidor, almacen = sessionStorage) {
    this.con = consumidor; this.key = KEYS[consumidor]; this.alm = almacen; this.oyentes = []; this.alVencer = () => {};
    try { this.token = almacen.getItem("soa.token"); this.usuario = JSON.parse(almacen.getItem("soa.usuario") || "null"); } catch { this.token = null; this.usuario = null; }
  }
  get base() {
    let b = ""; try { b = localStorage.getItem("soa.base") || ""; } catch {}
    if (!b && window.Capacitor) b = SERVIDOR_APK;                    // la app instalada no tiene "mismo origen": usa el servidor publicado (cambiable en Ajustes)
    return b.replace(/\/$/, "");
  }
  set base(v) { try { localStorage.setItem("soa.base", v.trim()); } catch {} }
  alRegistrar(fn) { this.oyentes.push(fn); }
  async llamar(metodo, ruta, cuerpo, { auth = true } = {}) {
    const url = this.base + "/esb/v1" + ruta, h = { "X-Api-Key": this.key, "Accept": "application/json" };
    if (cuerpo !== undefined) h["Content-Type"] = "application/json";
    if (auth && this.token) h["Authorization"] = "Bearer " + this.token;
    const t0 = performance.now(); let r, j = null, red = null;
    try { r = await fetch(url, { method: metodo, headers: h, body: cuerpo !== undefined ? JSON.stringify(cuerpo) : undefined }); j = await r.json().catch(() => null); }
    catch (e) { red = e.message || "Sin conexión con el ESB"; }
    const ms = Math.round(performance.now() - t0);
    const out = { ok: !!(j && j.ok), status: r ? r.status : 0, data: j ? j.data : { mensaje: red || "Sin respuesta" }, meta: j ? j.meta || {} : {}, ms, error: red };
    this.oyentes.forEach(f => f({ t: new Date(), metodo, ruta: "/esb/v1" + ruta, url, estado: out.status, ms, meta: out.meta, peticion: cuerpo, respuesta: j || { error: red }, auth }));
    if (out.status === 401 && auth && this.token) { this.cerrar(); this.alVencer(); }
    return out;
  }
  async entrar(usuario, clave) {
    const r = await this.llamar("POST", "/auth/login", { usuario, clave }, { auth: false });
    if (r.ok) { this.token = r.data.token; this.usuario = r.data.usuario; this.alm.setItem("soa.token", this.token); this.alm.setItem("soa.usuario", JSON.stringify(this.usuario)); }
    return r;
  }
  cerrar() { this.token = null; this.usuario = null; this.alm.removeItem("soa.token"); this.alm.removeItem("soa.usuario"); }
  get = (p) => this.llamar("GET", p); post = (p, b) => this.llamar("POST", p, b); patch = (p, b) => this.llamar("PATCH", p, b);
}
