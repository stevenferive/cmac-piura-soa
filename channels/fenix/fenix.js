CP.init('fenix-key-demo', 'fenix'); panelTecnico();
const raiz = $('#raiz'); let vista = 'bandeja'; let timerSU = null;
const ROLES = { ASESOR: 'Asesor de Negocios', ANALISTA: 'Analista de Riesgos', COMITE: 'Comité de Créditos', ADMIN: 'Administrador' };

function pantallaLogin() {
  const u = h('input', { value: 'asesor1', autocomplete: 'username' }), p = h('input', { type: 'password', value: 'Asesor#2026', autocomplete: 'current-password' });
  const msg = h('div', { class: 'muted', style: 'color:var(--mal);min-height:1.2em;margin-top:.5rem' });
  const go = async () => { const r = await CP.login(u.value, p.value); if (!r.ok) { msg.textContent = errMsg(r); return; } app(); };
  p.addEventListener('keydown', e => e.key === 'Enter' && go());
  limpiar(raiz, h('div', { class: 'login' },
    h('div', { class: 'foto' }, h('img', { src: '/shared/logo_header.png', alt: 'Caja Piura' }), h('h1', {}, 'Fénix'), h('p', {}, 'Canal de Asesores de Negocios · CON01'), h('p', { class: 'muted', style: 'color:#cfe' }, 'Proyecto académico APF3 — sin afiliación oficial a CMAC Piura.')),
    h('div', { class: 'form' }, h('div', { class: 'card' }, h('h2', {}, 'Ingreso de personal'), h('p', { class: 'muted' }, 'Perfiles de prueba: asesor1 · analista1 · comite1 · admin (clave: Perfil#2026)'),
      h('label', {}, 'Usuario'), u, h('label', {}, 'Contraseña'), p, msg, h('div', { style: 'margin-top:1rem' }, h('button', { class: 'btn', onclick: go, style: 'width:100%' }, 'Ingresar'))))));
}

async function app() {
  const me = CP.user; if (!me) return pantallaLogin();
  if (!['ASESOR', 'ANALISTA', 'COMITE', 'ADMIN'].includes(me.rol)) { await CP.salir(); return pantallaLogin(); }
  const chip = h('span', { class: 'chip', id: 'chipsu' }, 'Token digital: no verificado');
  const content = h('div', { class: 'main', id: 'contenido' });
  const items = [['bandeja', '📥 Bandeja'], ...(me.rol === 'ASESOR' ? [['nueva', '➕ Nueva solicitud']] : []), ['clientes', '👥 Clientes'], ['desembolsos', '💸 Desembolsos'], ['notif', '🔔 Notificaciones']];
  const nav = h('div', { class: 'nav' }, items.map(([k, t]) => h('button', { class: k === vista ? 'on' : '', onclick: () => { vista = k; app(); } }, t)));
  limpiar(raiz, h('div', { class: 'top' }, h('img', { src: '/shared/logo_header.png', alt: 'Caja Piura' }), h('b', {}, 'Fénix · Asesores'), h('span', { class: 'right' }), chip,
    h('span', { class: 'chip' }, `${me.nombre} · ${ROLES[me.rol]}`), h('button', { class: 'btn sm', onclick: async () => { await CP.salir(); pantallaLogin(); } }, 'Salir')),
    h('div', { class: 'layout' }, nav, content));
  actualizarSU(chip); await ({ bandeja, nueva, clientes, desembolsos, notif })[vista](content);
}

async function actualizarSU(chip) {
  const r = await CP.call('GET', '/auth/me'); if (!r.ok) return; const d = r.data; clearInterval(timerSU);
  const pintar = () => { const rest = Math.round(d.expira ? 0 : 0); };
  if (d.stepupVigente) { chip.className = 'chip su'; chip.textContent = `Verificado (${d.stepupMetodo}) ✔`; } else { chip.className = 'chip'; chip.textContent = 'Token digital: no verificado'; }
}

function pedirStepUp() {
  return new Promise(res => {
    const code = h('input', { maxlength: 6, inputmode: 'numeric', placeholder: '6 dígitos', style: 'font-size:1.4rem;text-align:center;letter-spacing:.4em' });
    const msg = h('div', { class: 'muted', style: 'min-height:1.2em' });
    const m = modal(h('h2', {}, '🔐 Verificación de token digital'), h('p', { class: 'muted' }, 'Operación sensible. Ingrese el código de su token digital (TOTP, RFC 6238).'), code, msg,
      h('div', { class: 'row', style: 'margin-top:1rem' },
        h('button', { class: 'btn ghost', onclick: async () => { const r = await CP.call('GET', '/demo/token-digital'); if (r.ok) { code.value = r.data.codigo; msg.textContent = 'DEMO: en producción este código sale de la app autenticadora.'; } } }, 'Mostrar código (demo)'),
        h('button', { class: 'btn', onclick: async () => {
          const r = await CP.call('POST', '/auth/stepup/totp', { codigo: code.value });
          if (!r.ok) { msg.textContent = errMsg(r); msg.style.color = 'var(--mal)'; return; }
          CP.tok = r.data.accessToken; CP.save(); m.remove(); toast('Verificación correcta (5 min)', 'ok'); actualizarSU($('#chipsu')); res(true); } }, 'Verificar')));
    m.addEventListener('mousedown', e => { if (e.target === m) res(false); });
  });
}

async function bandeja(c) {
  const f = h('select', {}, ['', 'REGISTRADA', 'EN_COMITE', 'APROBADA', 'OBSERVADA', 'RECHAZADA', 'DESEMBOLSADA', 'ANULADA'].map(e => h('option', { value: e }, e || 'Todos los estados')));
  const cuerpo = h('div', {});
  const cargar = async () => {
    const r = await CP.call('GET', '/solicitudes' + (f.value ? '?estado=' + f.value : '')); if (!r.ok) return toast(errMsg(r), 'err');
    const cnt = k => r.data.filter(s => s.estado === k).length;
    limpiar(cuerpo, h('div', { class: 'kpis' }, [['Total', r.data.length], ['En comité', cnt('EN_COMITE')], ['Aprobadas', cnt('APROBADA')], ['Desembolsadas', cnt('DESEMBOLSADA')], ['Rechazadas', cnt('RECHAZADA')]].map(([t, n]) => h('div', { class: 'card kpi' }, h('b', {}, n), t))),
      h('div', { class: 'card' }, h('table', {}, h('tr', {}, ['N°', 'Cliente', 'Producto', 'Monto', 'Cuota', 'Score', 'Estado', 'Canal'].map(x => h('th', {}, x))),
        r.data.map(s => h('tr', { class: 'clic', onclick: () => detalle(s.solicitudId) }, h('td', {}, s.solicitudId), h('td', {}, s.clienteId), h('td', {}, s.producto), h('td', {}, CP.money(s.monto)), h('td', {}, CP.money(s.cuota)), h('td', {}, s.score ?? '-'), h('td', {}, badge(s.estado)), h('td', { class: 'muted' }, s.canal))))));
  };
  f.addEventListener('change', cargar); limpiar(c, h('div', { class: 'row', style: 'align-items:center;margin-bottom:1rem' }, h('h2', { class: 'grow' }, 'Bandeja de solicitudes'), h('div', { style: 'max-width:240px' }, f)), cuerpo); cargar();
}

async function detalle(id) {
  const r = await CP.call('GET', '/solicitudes/' + id); if (!r.ok) return toast(errMsg(r), 'err'); const s = r.data, ev = s.evaluacion, rol = CP.user.rol;
  const cerrar = () => d.remove(); const acc = [];
  const cambiar = async (estado, motivo) => { const x = await CP.call('POST', `/solicitudes/${id}/estado`, { estado, motivo }); toast(x.ok ? `Estado → ${estado}` : errMsg(x), x.ok ? 'ok' : 'err'); if (x.ok) { cerrar(); app(); } };
  if (rol === 'COMITE' || rol === 'ADMIN') { if (['EN_COMITE', 'REGISTRADA'].includes(s.estado)) acc.push(h('button', { class: 'btn ok', onclick: () => cambiar('APROBADA', 'Aprobado por comité') }, 'Aprobar'), h('button', { class: 'btn mal', onclick: () => cambiar('RECHAZADA', 'Rechazado por comité') }, 'Rechazar'), h('button', { class: 'btn ghost', onclick: () => cambiar('OBSERVADA', 'Subsanar documentación') }, 'Observar')); }
  if (rol === 'ANALISTA' && s.estado === 'EN_COMITE') acc.push(h('button', { class: 'btn ghost', onclick: () => cambiar('OBSERVADA', 'Observada por riesgos') }, 'Observar'));
  if (rol === 'ASESOR' && s.estado === 'APROBADA') acc.push(h('button', { class: 'btn', onclick: async () => { if (!(await autenticado())) return; const x = await CP.call('POST', '/desembolsos', { solicitudId: id }); toast(x.ok ? (x.status === 202 ? 'Core caído: operación en cola (PENDIENTE_CORE)' : `Desembolsado · operación core ${x.data.nroOperacionCore}`) : errMsg(x), x.ok ? 'ok' : 'err'); cerrar(); app(); } }, '💸 Desembolsar (requiere token)'));
  if (rol === 'ASESOR' && ['REGISTRADA', 'APROBADA', 'OBSERVADA'].includes(s.estado)) acc.push(h('button', { class: 'btn ghost', onclick: () => cambiar('ANULADA', 'Anulada por asesor') }, 'Anular'));
  const d = h('div', { class: 'drawer' }, h('div', { class: 'row', style: 'align-items:center' }, h('h2', { class: 'grow' }, s.solicitudId), h('span', { style: 'flex:none;min-width:0' }, badge(s.estado)), h('button', { class: 'btn sm ghost', style: 'flex:none;min-width:0', onclick: cerrar }, '✕')),
    h('div', { class: 'kv' }, h('b', {}, 'Cliente'), s.clienteId, h('b', {}, 'Producto'), s.producto, h('b', {}, 'Monto'), CP.money(s.monto), h('b', {}, 'Plazo'), s.plazoMeses + ' meses', h('b', {}, 'Cuota'), CP.money(s.cuota), h('b', {}, 'Canal'), s.canal, h('b', {}, 'Motivo'), s.motivo || '-'),
    h('h3', { style: 'margin-top:1.2rem' }, 'Evaluación de riesgo (SRV03)'),
    ev ? [h('div', { class: 'kv' }, h('b', {}, 'Score'), String(ev.score), h('b', {}, 'Cuota/ingreso'), CP.pct(ev.ratio), h('b', {}, 'Recomendación'), ev.recomendacion), h('div', { class: 'gauge', style: 'margin:.6rem 0' }, h('i', { style: `width:${Math.round((ev.score - 300) / 6)}%` })), h('pre', { class: 'mono', style: 'background:#f4f6fa;padding:.6rem;border-radius:8px;white-space:pre-wrap' }, ev.detalle)] : h('p', { class: 'muted' }, 'Sin evaluación'),
    h('div', { class: 'row', style: 'margin-top:1rem' }, acc));
  document.body.append(d);
}
async function autenticado() { const me = (await CP.call('GET', '/auth/me')).data; return me && me.stepupVigente ? true : pedirStepUp(); }

async function nueva(c) {
  const dni = h('input', { placeholder: '8 dígitos (ej. 70000003)', maxlength: 8, inputmode: 'numeric' }), cli = h('div', {}), form = h('div', {}), res = h('div', {});
  let cliente = null;
  const prods = (await CP.call('GET', '/productos?tipo=CREDITO')).data || [];
  const sel = h('select', {}, prods.map(p => h('option', { value: p.codigo }, `${p.nombre} (TEA ${CP.pct(p.tea)})`))), monto = h('input', { type: 'number', value: 8000 }), plazo = h('input', { type: 'number', value: 24 }), sim = h('div', {});
  const simular = async () => { const r = await CP.call('POST', '/productos/simular', { producto: sel.value, monto: +monto.value, plazoMeses: +plazo.value }); limpiar(sim, r.ok ? h('div', { class: 'card', style: 'background:#eef6ff;margin-top:.8rem' }, h('b', {}, `Cuota mensual: ${CP.money(r.data.cuota)}`), h('div', { class: 'muted' }, `Total a pagar ${CP.money(r.data.totalPagar)} · sistema francés`)) : h('p', { style: 'color:var(--mal)' }, errMsg(r))); };
  const buscar = async () => { const r = await CP.call('GET', '/clientes?dni=' + dni.value); if (!r.ok || !r.data.length) { cliente = null; limpiar(cli, h('p', { style: 'color:var(--mal)' }, r.ok ? 'Cliente no encontrado' : errMsg(r))); limpiar(form); return; }
    cliente = r.data[0]; limpiar(cli, h('div', { class: 'card', style: 'background:#f4f8ff;margin-top:.8rem' }, h('div', { class: 'kv' }, h('b', {}, 'Cliente'), `${cliente.nombres} ${cliente.apellidos} (${cliente.id})`, h('b', {}, 'DNI'), cliente.dni, h('b', {}, 'Ingreso'), CP.money(cliente.ingresoMensual), h('b', {}, 'Estado'), badge(cliente.estado), h('b', {}, 'Mora'), cliente.moraDias + ' días'), h('p', { class: 'muted' }, '🔒 Datos protegidos: DNI/teléfono/email se cifran en BD y se muestran enmascarados.')));
    limpiar(form, h('h3', { style: 'margin-top:1rem' }, 'Condiciones del crédito'), h('div', { class: 'row' }, h('div', {}, h('label', {}, 'Producto'), sel), h('div', {}, h('label', {}, 'Monto (S/)'), monto), h('div', {}, h('label', {}, 'Plazo (meses)'), plazo)), sim,
      h('div', { class: 'row', style: 'margin-top:1rem' }, h('button', { class: 'btn ghost', onclick: simular }, 'Simular'), h('button', { class: 'btn', onclick: registrar }, 'Registrar solicitud'))); simular(); };
  const registrar = async () => {
    const r = await CP.call('POST', '/solicitudes', { clienteId: cliente.id, producto: sel.value, monto: +monto.value, plazoMeses: +plazo.value }, { idem: CP.uuid() });
    if (!r.ok) { limpiar(res, h('div', { class: 'card', style: 'border-left:5px solid var(--mal);margin-top:1rem' }, h('b', {}, errMsg(r)))); return; }
    const s = r.data, pasos = ['SRV02 valida al cliente (habilitado, sin mora)', 'SRV04 calcula la cuota', 'SRV01 registra la solicitud', `SRV03 evalúa riesgo (score ${s.score}, cuota/ingreso ${CP.pct(s.ratioCuotaIngreso)})`, `Regla de decisión → ${s.estado}`, 'SRV06 notifica al cliente'];
    limpiar(res, h('div', { class: 'card', style: 'margin-top:1rem' }, h('h3', {}, `${s.solicitudId} · `, badge(s.estado)), h('p', { class: 'muted' }, s.motivo), pasos.map(t => h('div', { class: 'step' }, h('i', {}, '✓'), t)), h('p', { class: 'muted' }, 'Orquestación completa ejecutada por SRV01 a través del ESB.'))); };
  dni.addEventListener('keydown', e => e.key === 'Enter' && buscar());
  limpiar(c, h('h2', {}, 'Nueva solicitud de crédito'), h('div', { class: 'card' }, h('label', {}, 'Buscar cliente por DNI (índice ciego: no se descifra la tabla)'), h('div', { class: 'row' }, dni, h('button', { class: 'btn azul', style: 'max-width:140px', onclick: buscar }, 'Buscar')), cli, form), res);
}

async function clientes(c) {
  const r = await CP.call('GET', '/clientes'); if (!r.ok) return limpiar(c, h('p', {}, errMsg(r)));
  const ver = async id => { if (!(await autenticado())) return; const x = await CP.call('GET', `/clientes/${id}?revelar=true`); if (!x.ok) return toast(errMsg(x), 'err'); const d = x.data;
    modal(h('h3', {}, `Datos completos · ${d.id}`), h('div', { class: 'kv' }, h('b', {}, 'DNI'), d.dni, h('b', {}, 'Teléfono'), d.telefono, h('b', {}, 'Email'), d.email), h('p', { class: 'muted' }, 'Acceso registrado en auditoría (REVELAR_DATOS_PERSONALES).')); };
  limpiar(c, h('h2', {}, 'Clientes y socios'), h('div', { class: 'card' }, h('table', {}, h('tr', {}, ['ID', 'Nombre', 'DNI', 'Teléfono', 'Email', 'Estado', ''].map(x => h('th', {}, x))),
    r.data.map(k => h('tr', {}, h('td', {}, k.id), h('td', {}, `${k.nombres} ${k.apellidos}`), h('td', { class: 'mono' }, k.dni), h('td', { class: 'mono' }, k.telefono), h('td', { class: 'mono' }, k.email), h('td', {}, badge(k.estado)), h('td', {}, ['ASESOR', 'ADMIN'].includes(CP.user.rol) ? h('button', { class: 'btn sm ghost', onclick: () => ver(k.id) }, 'Ver completo') : ''))))));
}
async function desembolsos(c) {
  const r = await CP.call('GET', '/desembolsos'); if (!r.ok) return limpiar(c, h('p', {}, errMsg(r)));
  const reint = async () => { const x = await CP.call('POST', '/desembolsos/reintentar', {}); toast(x.ok ? `Reintento: ${x.data.procesados.length} operación(es)` : errMsg(x), x.ok ? 'ok' : 'err'); if (x.ok) app(); };
  limpiar(c, h('div', { class: 'row', style: 'align-items:center;margin-bottom:1rem' }, h('h2', { class: 'grow' }, 'Desembolsos'), ['ASESOR', 'ADMIN'].includes(CP.user.rol) ? h('button', { class: 'btn ghost', style: 'max-width:240px', onclick: reint }, '↻ Reintentar cola (core)') : ''),
    h('div', { class: 'card' }, h('table', {}, h('tr', {}, ['ID', 'Solicitud', 'Monto', 'Operación en core legado', 'Estado', 'Usuario', 'Fecha'].map(x => h('th', {}, x))),
      r.data.map(d => h('tr', {}, h('td', {}, d.id), h('td', {}, d.solicitud_id), h('td', {}, CP.money(d.monto)), h('td', { class: 'mono' }, d.nro_operacion_core || '—'), h('td', {}, badge(d.estado)), h('td', {}, d.usuario), h('td', { class: 'muted' }, d.creado))))));
}
async function notif(c) {
  const r = await CP.call('GET', '/notificaciones'); if (!r.ok) return limpiar(c, h('p', {}, errMsg(r)));
  limpiar(c, h('h2', {}, 'Notificaciones enviadas (SRV06)'), h('div', { class: 'card' }, h('table', {}, h('tr', {}, ['#', 'Cliente', 'Canal', 'Asunto', 'Estado', 'Fecha'].map(x => h('th', {}, x))), r.data.map(n => h('tr', {}, h('td', {}, n.id), h('td', {}, n.cliente_id), h('td', {}, n.canal), h('td', {}, n.asunto), h('td', {}, badge(n.estado)), h('td', { class: 'muted' }, n.creado))))));
}
CP.user ? app() : pantallaLogin();
