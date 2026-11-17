/* Cliente del ESB compartido por los canales. Todo texto dinámico se inserta con textContent (anti-XSS). */
const CP = {
  base: '/esb/v1', key: '', store: 'cp', tok: null, ref: null, user: null, last: null, onLog: null,
  init(key, store) {
    this.key = key; this.store = store;
    try { const s = JSON.parse(sessionStorage.getItem(store) || 'null'); if (s) { this.tok = s.tok; this.ref = s.ref; this.user = s.user; } } catch (e) {}
  },
  save() { sessionStorage.setItem(this.store, JSON.stringify({ tok: this.tok, ref: this.ref, user: this.user })); },
  async call(method, path, body, opts = {}) {
    const h = { 'X-Api-Key': this.key, 'Content-Type': 'application/json' };
    if (this.tok && !opts.noAuth) h.Authorization = 'Bearer ' + this.tok;
    if (opts.idem) h['Idempotency-Key'] = opts.idem;
    const t0 = performance.now();
    let r = await fetch(this.base + path, { method, headers: h, body: body ? JSON.stringify(body) : undefined });
    if (r.status === 401 && this.ref && !opts.noRetry && !path.startsWith('/auth/')) {
      if (await this.refrescar()) return this.call(method, path, body, { ...opts, noRetry: true });
    }
    let j = {}; try { j = await r.json(); } catch (e) {}
    const res = { ok: r.ok, status: r.status, data: j.data, error: j.error, meta: j.meta, ms: Math.round(performance.now() - t0), req: { method, path, body } };
    this.last = res; if (this.onLog) this.onLog(res); return res;
  },
  async refrescar() {
    const r = await fetch(this.base + '/auth/refresh', { method: 'POST', headers: { 'X-Api-Key': this.key, 'Content-Type': 'application/json' }, body: JSON.stringify({ refreshToken: this.ref }) });
    if (!r.ok) { this.salir(false); return false; }
    const d = (await r.json()).data; this.tok = d.accessToken; this.ref = d.refreshToken; this.save(); return true;
  },
  async login(usuario, password) {
    const r = await this.call('POST', '/auth/login', { usuario, password }, { noAuth: true });
    if (r.ok) { this.tok = r.data.accessToken; this.ref = r.data.refreshToken; this.user = r.data; this.save(); }
    return r;
  },
  async salir(avisar = true) {
    if (avisar && this.ref) { try { await this.call('POST', '/auth/logout', { refreshToken: this.ref }, { noAuth: true }); } catch (e) {} }
    this.tok = this.ref = this.user = null; sessionStorage.removeItem(this.store);
  },
  uuid() { return (crypto.randomUUID ? crypto.randomUUID() : String(Date.now()) + Math.random()).replace(/-/g, ''); },
  money: n => 'S/ ' + Number(n).toLocaleString('es-PE', { minimumFractionDigits: 2, maximumFractionDigits: 2 }),
  pct: n => (n * 100).toFixed(1) + '%',
};
/* Hiperscript mínimo: h('div',{class:'x',onclick:fn},'texto',[hijos]) — nunca interpreta HTML. */
function h(tag, attrs, ...kids) {
  const e = document.createElement(tag);
  for (const [k, v] of Object.entries(attrs || {})) {
    if (v === null || v === undefined || v === false) continue;
    if (k.startsWith('on')) e.addEventListener(k.slice(2), v); else if (k === 'class') e.className = v; else e.setAttribute(k, v === true ? '' : v);
  }
  for (const k of kids.flat(5)) if (k !== null && k !== undefined && k !== false) e.append(k.nodeType ? k : document.createTextNode(String(k)));
  return e;
}
const $ = (s, r = document) => r.querySelector(s);
function limpiar(el, ...kids) { el.replaceChildren(...kids.flat(5).filter(Boolean)); return el; }
function toast(msg, tipo = '') { const t = h('div', { class: 'toast ' + tipo }, msg); document.body.append(t); setTimeout(() => t.remove(), 3800); }
function badge(e) { return h('span', { class: 'badge ' + e }, e); }
function modal(...contenido) {
  const bg = h('div', { class: 'modal-bg' }, h('div', { class: 'modal' }, contenido));
  bg.addEventListener('mousedown', ev => { if (ev.target === bg) bg.remove(); }); document.body.append(bg); return bg;
}
function errMsg(r) { return (r.error && (r.error.mensaje + (r.error.motivos && r.error.motivos.length ? ' — ' + r.error.motivos.join('; ') : ''))) || 'Error ' + r.status; }
/* Panel técnico: muestra la última llamada (correlación, ruta ESB, servicio, transformaciones) = evidencia de arquitectura. */
function panelTecnico() {
  const pre = h('pre', {}, 'Aún sin llamadas'), cont = h('div', { class: 'tech' });
  const btn = h('button', { class: 'btn azul sm', onclick: () => { pre.hidden = !pre.hidden; } }, '⚙ Panel técnico');
  pre.hidden = true; cont.append(btn, pre); document.body.append(cont);
  CP.onLog = r => {
    const m = r.meta || {};
    pre.textContent = `${r.req.method} /esb/v1${r.req.path}  →  ${r.status}  (${r.ms} ms)\nconsumidor: ${m.consumidor}\ncorrelationId: ${m.correlationId}\nruta ESB: ${m.ruta || '-'} → servicio: ${m.servicio || '-'}\ntransformaciones: ${(m.transformaciones || []).join(', ') || '-'}\n\n` + JSON.stringify(r.ok ? r.data : r.error, null, 1).slice(0, 1400);
  };
}
/* Cámara + 2 fotogramas (prueba de vida ligera) */
const Cam = {
  stream: null,
  async iniciar(video) { this.stream = await navigator.mediaDevices.getUserMedia({ video: { facingMode: 'user', width: 480, height: 360 }, audio: false }); video.srcObject = this.stream; await video.play(); },
  parar() { if (this.stream) this.stream.getTracks().forEach(t => t.stop()); this.stream = null; },
  async capturar(video) {
    const c = document.createElement('canvas'); c.width = video.videoWidth || 480; c.height = video.videoHeight || 360; const out = [];
    for (let i = 0; i < 2; i++) { c.getContext('2d').drawImage(video, 0, 0, c.width, c.height); out.push(c.toDataURL('image/jpeg', 0.85)); if (i === 0) await new Promise(r => setTimeout(r, 800)); }
    return out;
  },
};
