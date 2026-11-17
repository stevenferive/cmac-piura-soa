CP.init('app-key-demo', 'capp'); panelTecnico();
const pant = $('#pantalla'); let tab = 'inicio'; const KEY_BOT = 'bot-key-demo';

function cabecera(titulo, extra) { return h('div', { class: 'hd' }, h('img', { src: '/shared/logo_header.png', alt: 'Caja Piura' }), h('span', { class: 't grow' }, titulo), extra || ''); }

function bienvenida() {
  limpiar(pant, h('div', { class: 'bien' }, h('img', { src: '/shared/logo_header.png', width: 150, alt: 'Caja Piura' }), h('h2', { style: 'color:#fff;margin-top:1.2rem' }, 'Hablemos menos, hagamos más.'),
    h('div', { class: 'card' }, h('p', {}, 'Tu oportunidad es ahora. Simula tu crédito o ahorro, solicita y haz seguimiento desde tu celular.'),
      h('button', { class: 'btn', style: 'width:100%', onclick: login }, 'Ingresar'), h('button', { class: 'btn ghost', style: 'width:100%;margin-top:.6rem', onclick: registro }, 'Regístrate'), h('button', { class: 'btn ghost', style: 'width:100%;margin-top:.6rem', onclick: () => simulador(true) }, 'Simular sin ingresar'))));
}

function login() {
  const u = h('input', { value: 'cliente1', autocomplete: 'username' }), p = h('input', { type: 'password', value: 'Cliente#2026', autocomplete: 'current-password' }), msg = h('div', { style: 'color:var(--mal);min-height:1.2em;font-size:.85rem' });
  const go = async () => { const r = await CP.login(u.value, p.value); if (!r.ok) { msg.textContent = errMsg(r); return; } tab = 'inicio'; principal(); };
  p.addEventListener('keydown', e => e.key === 'Enter' && go());
  limpiar(pant, cabecera('Ingreso', h('button', { onclick: bienvenida }, 'Atrás')), h('div', { class: 'cuerpo' }, h('div', { class: 'card' }, h('label', {}, 'Usuario'), u, h('label', {}, 'Contraseña'), p, msg, h('button', { class: 'btn', style: 'width:100%;margin-top:.6rem', onclick: go }, 'Ingresar'), h('p', { class: 'muted' }, 'Demo: cliente1 / Cliente#2026 · cliente2 / Cliente#2026'))));
}

function registro() {
  const f = { dni: h('input', { maxlength: 8, inputmode: 'numeric', placeholder: '8 dígitos' }), nombres: h('input', {}), apellidos: h('input', {}), telefono: h('input', { maxlength: 9, placeholder: '9XXXXXXXX' }), email: h('input', { type: 'email' }), ingresoMensual: h('input', { type: 'number', value: 2500 }),
    usuario: h('input', { autocomplete: 'username' }), password: h('input', { type: 'password', autocomplete: 'new-password' }) };
  let rostro = null; const msg = h('div', { style: 'color:var(--mal);min-height:1.2em;font-size:.85rem' });
  const lbl = (t, el) => [h('label', {}, t), el];
  const paso = n => h('div', { class: 'paso' }, [1, 2, 3].map(i => h('i', { class: i <= n ? 'on' : '' })));
  const p1 = () => { limpiar(pant, cabecera('Regístrate · 1/3', h('button', { onclick: bienvenida }, 'Cancelar')), h('div', { class: 'cuerpo' }, paso(1), h('div', { class: 'card' }, lbl('DNI', f.dni), lbl('Nombres', f.nombres), lbl('Apellidos', f.apellidos), lbl('Celular', f.telefono), lbl('Correo', f.email), lbl('Ingreso mensual (S/)', f.ingresoMensual), h('button', { class: 'btn', style: 'width:100%;margin-top:1rem', onclick: p2 }, 'Continuar')))); };
  const p2 = () => { limpiar(pant, cabecera('Regístrate · 2/3', h('button', { onclick: p1 }, 'Atrás')), h('div', { class: 'cuerpo' }, paso(2), h('div', { class: 'card' }, lbl('Usuario', f.usuario), lbl('Contraseña (10+, mayús., minús., número, símbolo)', f.password), msg, h('button', { class: 'btn', style: 'width:100%;margin-top:1rem', onclick: p3 }, 'Continuar')))); };
  const p3 = () => {
    const v = h('video', { playsinline: true, muted: true }), info = h('p', { class: 'muted' }, 'Validación biométrica: mire a la cámara y parpadee. No se guarda la foto, solo una plantilla cifrada (AES-256-GCM).');
    const fin = async (conRostro) => {
      const body = { dni: f.dni.value, nombres: f.nombres.value, apellidos: f.apellidos.value, telefono: f.telefono.value, email: f.email.value, ingresoMensual: +f.ingresoMensual.value, usuario: f.usuario.value, password: f.password.value, ...(conRostro && rostro ? { rostro } : {}) };
      const r = await CP.call('POST', '/auth/registro', body, { noAuth: true }); Cam.parar();
      if (!r.ok) { msg.textContent = errMsg(r); p2(); return; }
      toast(`¡Registro exitoso! Cliente ${r.data.clienteId}`, 'ok'); const l = await CP.login(f.usuario.value, f.password.value); if (l.ok) principal(); else login(); };
    const cap = async () => { try { rostro = await Cam.capturar(v); info.textContent = 'Rostro capturado ✔ Enviando…'; fin(true); } catch (e) { toast('No se pudo usar la cámara', 'err'); } };
    limpiar(pant, cabecera('Regístrate · 3/3', h('button', { onclick: p2 }, 'Atrás')), h('div', { class: 'cuerpo' }, paso(3), h('div', { class: 'card' }, h('h3', {}, 'Verificación facial'), v, info,
      h('button', { class: 'btn azul', style: 'width:100%', onclick: async () => { try { await Cam.iniciar(v); toast('Cámara lista: pulse Capturar'); } catch (e) { toast('Cámara no disponible', 'err'); } } }, '📷 Activar cámara'),
      h('button', { class: 'btn', style: 'width:100%;margin-top:.5rem', onclick: cap }, 'Capturar y registrar'), h('button', { class: 'btn ghost', style: 'width:100%;margin-top:.5rem', onclick: () => fin(false) }, 'Omitir (registrar sin rostro)'))));
  };
  p1();
}

function principal() {
  const m = CP.user; if (!m) return bienvenida();
  if (m.rol !== 'CLIENTE') { CP.salir(); return bienvenida(); }
  const tabs = [['inicio', '🏠', 'Inicio'], ['simular', '🧮', 'Simular'], ['solicitar', '📝', 'Solicitar'], ['mis', '📂', 'Mis solicitudes'], ['richi', '🤖', 'RICHI'], ['perfil', '👤', 'Perfil']];
  const cuerpo = h('div', { class: 'cuerpo', id: 'cuerpo' });
  const nav = h('div', { class: 'nav2' }, tabs.map(([k, i, t]) => h('button', { class: k === tab ? 'on' : '', onclick: () => { tab = k; principal(); } }, h('div', { style: 'font-size:1.2rem' }, i), t)));
  limpiar(pant, cabecera(`Hola, ${m.nombre.split(' ')[0]}`, h('button', { onclick: async () => { await CP.salir(); bienvenida(); } }, 'Salir')), tab === 'richi' ? '' : cuerpo, tab === 'richi' ? richi() : '', nav);
  ({ inicio, simular: () => simulador(false), solicitar, mis, perfil, richi: () => 0 })[tab](cuerpo);
}

async function inicio(c) {
  const ctas = await CP.call('GET', '/cuentas'); const saldo = h('div', { class: 'sal' }, '••••••'), cta = ctas.ok && ctas.data[0];
  const ver = async () => { const r = await CP.call('GET', `/cuentas/${cta.cuenta}/saldo`); if (r.ok) { saldo.textContent = CP.money(r.data.saldo); toast('Saldo obtenido del core financiero (SOAP) vía ESB', 'ok'); } else toast(errMsg(r), 'err'); };
  limpiar(c, h('div', { class: 'hero' }, h('div', { class: 'muted', style: 'color:#d6efff' }, cta ? `Cuenta de ahorro ${cta.cuenta}` : 'Sin cuenta'), saldo, h('button', { class: 'btn sm', style: 'margin-top:.6rem', onclick: ver, disabled: !cta }, '👁 Ver saldo')),
    h('div', { class: 'acc' }, [['🧮', 'Simular crédito', () => { tab = 'simular'; principal(); }], ['📝', 'Pedir crédito', () => { tab = 'solicitar'; principal(); }], ['📂', 'Mis solicitudes', () => { tab = 'mis'; principal(); }], ['🤖', 'Habla con RICHI', () => { tab = 'richi'; principal(); }]].map(([i, t, f]) => h('button', { onclick: f }, h('span', {}, i), t))),
    h('div', { class: 'card' }, h('b', {}, 'Encuentra el producto que mejor se adapta a ti'), h('p', { class: 'muted' }, 'Responde unas breves preguntas y recibe tu recomendación personalizada.'), h('button', { class: 'btn', onclick: () => { tab = 'simular'; principal(); } }, 'Descubre tu crédito ideal')));
}

async function simulador(publico) {
  const prods = (await CP.call('GET', '/productos', null, { noAuth: true })).data || [];
  const sel = h('select', {}, prods.map(p => h('option', { value: p.codigo }, p.nombre))), monto = h('input', { type: 'number', value: 5000 }), plazo = h('input', { type: 'number', value: 12 }), out = h('div', {});
  const calc = async () => { const r = await CP.call('POST', '/productos/simular', { producto: sel.value, monto: +monto.value, plazoMeses: +plazo.value }, { noAuth: true });
    limpiar(out, !r.ok ? h('p', { style: 'color:var(--mal)' }, errMsg(r)) : r.data.tipo === 'CREDITO' ? h('div', { class: 'card', style: 'background:#eef6ff;margin-top:1rem' }, h('div', { class: 'muted' }, `TEA ${CP.pct(r.data.tea)}`), h('div', { style: 'font-size:1.7rem;font-weight:800;color:var(--azul)' }, CP.money(r.data.cuota) + ' /mes'), h('div', { class: 'muted' }, `Total a pagar ${CP.money(r.data.totalPagar)}`)) : h('div', { class: 'card', style: 'background:#eef6ff;margin-top:1rem' }, h('div', { class: 'muted' }, `TEA ${CP.pct(r.data.tea)}`), h('div', { style: 'font-size:1.7rem;font-weight:800;color:var(--azul)' }, CP.money(r.data.montoFinal)), h('div', { class: 'muted' }, `Interés estimado ${CP.money(r.data.interesEstimado)}`))); };
  const cont = h('div', { class: 'card' }, h('label', {}, 'Producto'), sel, h('label', {}, 'Monto (S/)'), monto, h('label', {}, 'Plazo (meses)'), plazo, h('button', { class: 'btn', style: 'width:100%;margin-top:1rem', onclick: calc }, 'Simular'), out);
  if (publico) { limpiar(pant, cabecera('Simula tu crédito o ahorro', h('button', { onclick: bienvenida }, 'Atrás')), h('div', { class: 'cuerpo' }, cont)); } else { limpiar($('#cuerpo'), cont); } calc();
}

async function solicitar(c) {
  const prods = ((await CP.call('GET', '/productos?tipo=CREDITO', null, {})).data) || [];
  const sel = h('select', {}, prods.map(p => h('option', { value: p.codigo }, p.nombre))), monto = h('input', { type: 'number', value: 6000 }), plazo = h('input', { type: 'number', value: 18 }), out = h('div', {});
  const enviar = async () => { // formato PROPIO de la app: el ESB lo transforma al modelo canónico
    const r = await CP.call('POST', '/solicitudes', { tipo: sel.value, importe: +monto.value, cuotas: +plazo.value }, { idem: CP.uuid() });
    limpiar(out, !r.ok ? h('div', { class: 'card', style: 'border-left:5px solid var(--mal);margin-top:1rem' }, errMsg(r)) : h('div', { class: 'card', style: 'margin-top:1rem' }, h('h3', {}, r.data.solicitudId, ' ', badge(r.data.estado)), h('p', { class: 'muted' }, r.data.motivo), h('div', { class: 'kv' }, h('b', {}, 'Cuota'), CP.money(r.data.cuota), h('b', {}, 'Score'), String(r.data.score)), h('p', { class: 'muted' }, 'El ESB transformó el formato de la app al modelo canónico (' + (r.meta.transformaciones || []).join(', ') + ').'))); };
  limpiar(c, h('div', { class: 'card' }, h('h3', {}, 'Solicita tu crédito'), h('label', {}, 'Producto'), sel, h('label', {}, 'Monto (S/)'), monto, h('label', {}, 'Cuotas'), plazo, h('button', { class: 'btn', style: 'width:100%;margin-top:1rem', onclick: enviar }, 'Enviar solicitud'), out));
}
async function mis(c) {
  const r = await CP.call('GET', '/solicitudes'); const n = await CP.call('GET', '/notificaciones');
  limpiar(c, h('h3', {}, 'Mis solicitudes'), (r.data || []).length ? r.data.map(s => h('div', { class: 'card', style: 'margin-bottom:.7rem' }, h('div', { class: 'row', style: 'align-items:center;gap:.4rem' }, h('b', { class: 'grow' }, s.solicitudId), badge(s.estado)), h('div', { class: 'muted' }, `${s.producto} · ${CP.money(s.monto)} · ${s.plazoMeses} meses`), h('div', { class: 'muted' }, s.motivo || ''))) : h('p', { class: 'muted' }, 'Aún no tienes solicitudes.'),
    h('h3', { style: 'margin-top:1rem' }, 'Notificaciones'), (n.data || []).slice(0, 5).map(x => h('div', { class: 'card', style: 'margin-bottom:.5rem;padding:.6rem .9rem' }, h('b', {}, x.asunto), h('div', { class: 'muted' }, `${x.canal} · ${x.creado}`))));
}
async function perfil(c) {
  const r = await CP.call('GET', '/auth/me'), mi = r.data; const cl = await CP.call('GET', '/clientes/' + mi.clienteId); const d = cl.data; const sal = h('div', {});
  const pintar = x => limpiar(sal, h('div', { class: 'kv' }, h('b', {}, 'DNI'), h('span', { class: 'mono' }, x.dni), h('b', {}, 'Celular'), h('span', { class: 'mono' }, x.telefono), h('b', {}, 'Correo'), h('span', { class: 'mono' }, x.email)), h('p', { class: 'muted' }, x.datosProtegidos ? '🔒 Enmascarado' : '🔓 Visible (verificación vigente)'));
  pintar(d);
  const revelar = async () => { const x = await CP.call('GET', `/clientes/${mi.clienteId}?revelar=true`); if (x.ok) pintar(x.data); else toast(errMsg(x), 'err'); };
  const porToken = async () => { const dm = await CP.call('GET', '/demo/token-digital'); const s = await CP.call('POST', '/auth/stepup/totp', { codigo: dm.data.codigo }); if (s.ok) { CP.tok = s.data.accessToken; CP.save(); toast('Token digital verificado', 'ok'); revelar(); } else toast(errMsg(s), 'err'); };
  const porRostro = () => { const v = h('video', { playsinline: true, muted: true }); const m = modal(h('h3', {}, 'Verifica tu rostro'), v, h('button', { class: 'btn', style: 'width:100%;margin-top:.7rem', onclick: async () => {
    try { const imgs = await Cam.capturar(v); const s = await CP.call('POST', '/auth/stepup/rostro', { imagenes: imgs }); Cam.parar(); m.remove(); if (s.ok) { CP.tok = s.data.accessToken; CP.save(); toast(`Rostro verificado (similitud ${s.data.similitud})`, 'ok'); revelar(); } else toast(errMsg(s), 'err'); } catch (e) { toast('Cámara no disponible', 'err'); } } }, 'Verificar')); Cam.iniciar(v).catch(() => toast('Cámara no disponible', 'err')); m.addEventListener('mousedown', () => {}); };
  limpiar(c, h('div', { class: 'card' }, h('h3', {}, mi.nombre), h('div', { class: 'muted' }, `${mi.usuario} · ${mi.clienteId}`), h('h3', { style: 'margin-top:1rem' }, 'Mis datos'), sal,
    h('div', { class: 'row', style: 'margin-top:.8rem' }, h('button', { class: 'btn azul sm', onclick: porToken }, '🔑 Con token digital'), mi.rostroRegistrado ? h('button', { class: 'btn azul sm', onclick: porRostro }, '🙂 Con rostro') : h('button', { class: 'btn ghost sm', onclick: async () => { const v = h('video', { playsinline: true, muted: true }); const m = modal(h('h3', {}, 'Registrar rostro'), v, h('button', { class: 'btn', style: 'width:100%;margin-top:.7rem', onclick: async () => { try { const imgs = await Cam.capturar(v); const s = await CP.call('POST', '/auth/rostro/enrolar', { imagenes: imgs }); Cam.parar(); m.remove(); toast(s.ok ? 'Rostro registrado' : errMsg(s), s.ok ? 'ok' : 'err'); principal(); } catch (e) { toast('Cámara no disponible', 'err'); } } }, 'Registrar')); Cam.iniciar(v).catch(() => toast('Cámara no disponible', 'err')); } }, 'Registrar rostro'))));
}

/* ---------------- RICHI: asistente virtual (CON03), mismo ESB y mismos servicios que la app ---------------- */
function richi() {
  const caja = h('div', { class: 'chat' }), inp = h('input', { placeholder: 'Escribe tu mensaje…' });
  const decir = (t, quien = 'bot') => { caja.append(h('div', { class: 'msg ' + quien }, t)); caja.scrollTop = caja.scrollHeight; };
  const bot = async (m, p, b) => { const k = CP.key; CP.key = KEY_BOT; try { return await CP.call(m, p, b); } finally { CP.key = k; } };
  const nums = t => (t.match(/\d+(?:[.,]\d+)?/g) || []).map(x => +x.replace(',', '.'));
  async function responder(t) {
    const q = t.toLowerCase();
    if (/hola|buen/.test(q)) return '¡Hola! 👋 Soy RICHI. Puedo simular cuotas, mostrar tasas, consultar tu saldo y el estado de tus solicitudes.';
    if (/tasa|producto|tea/.test(q)) { const r = await bot('GET', '/productos'); return r.ok ? r.data.map(p => `• ${p.nombre}: TEA ${CP.pct(p.tea)}`).join('\n') : errMsg(r); }
    if (/simul|cuota|prest|cr[eé]dito/.test(q)) { const n = nums(q), monto = n[0] >= 300 ? n[0] : 5000, plazo = n.find((x, i) => i > 0 && x <= 60) || 12; const r = await bot('POST', '/productos/simular', { producto: 'CRE-PYME', monto, plazoMeses: plazo }); return r.ok ? `Un crédito Mype de ${CP.money(monto)} a ${plazo} meses tendría una cuota de ${CP.money(r.data.cuota)} (TEA ${CP.pct(r.data.tea)}).` : errMsg(r); }
    if (/saldo/.test(q)) { const c = await bot('GET', '/cuentas'); if (!c.ok) return errMsg(c); const s = await bot('GET', `/cuentas/${c.data[0].cuenta}/saldo`); return s.ok ? `Tu saldo es ${CP.money(s.data.saldo)} (consultado al core financiero).` : errMsg(s); }
    if (/estado|solicitud/.test(q)) { const r = await bot('GET', '/solicitudes'); return r.ok && r.data.length ? r.data.slice(0, 3).map(s => `${s.solicitudId}: ${s.estado} (${CP.money(s.monto)})`).join('\n') : 'No tienes solicitudes aún.'; }
    return 'Puedo ayudarte con: tasas, simular un crédito (ej. "simular 8000 a 24 meses"), saldo y estado de solicitudes.';
  }
  const enviar = async (t) => { if (!t.trim()) return; decir(t, 'yo'); inp.value = ''; decir('…'); const r = await responder(t); caja.lastChild.remove(); decir(r); };
  inp.addEventListener('keydown', e => e.key === 'Enter' && enviar(inp.value)); decir('¡Hola! Soy RICHI 🤖, ¿en qué te podemos ayudar hoy? Consulta nuestros productos o accede a información útil.');
  return h('div', { style: 'flex:1;display:flex;flex-direction:column;overflow:hidden' }, h('div', { class: 'hd', style: 'background:var(--noche)' }, h('img', { class: 'mini', src: '/shared/richi_avatar.png', alt: 'RICHI' }), h('div', {}, h('b', {}, 'RICHI'), h('div', { style: 'font-size:.7rem;opacity:.8' }, 'Caja Piura · ¡Tu oportunidad es ahora!'))), caja,
    h('div', { class: 'chips' }, ['Ver tasas', 'Simular 8000 a 24 meses', 'Mi saldo', 'Estado de mis solicitudes'].map(x => h('button', { onclick: () => enviar(x) }, x))), h('div', { class: 'entrada' }, inp, h('button', { class: 'btn sm', onclick: () => enviar(inp.value) }, 'Enviar')));
}
CP.user && CP.user.rol === 'CLIENTE' ? principal() : bienvenida();
