CP.init('consola-key-demo', 'consola'); const raiz = $('#raiz'); let tab = 'arq', timer = null;
function login() {
  const u = h('input', { value: 'admin' }), p = h('input', { type: 'password', value: 'Admin#2026' }), m = h('div', { style: 'color:var(--mal)' });
  const go = async () => { const r = await CP.login(u.value, p.value); if (r.ok) app(); else m.textContent = errMsg(r); }; p.addEventListener('keydown', e => e.key === 'Enter' && go());
  limpiar(raiz, h('div', { style: 'display:flex;min-height:100vh;align-items:center;justify-content:center;background:var(--noche)' }, h('div', { class: 'card', style: 'width:min(380px,92vw)' }, h('img', { src: '/shared/logo_circulo.png', width: 120, style: 'display:block;margin:0 auto' }), h('h2', {}, 'Observatorio de Arquitectura'), h('p', { class: 'muted' }, 'Acceso exclusivo ADMIN (CON04)'), h('label', {}, 'Usuario'), u, h('label', {}, 'Contraseña'), p, m, h('button', { class: 'btn', style: 'width:100%;margin-top:1rem', onclick: go }, 'Ingresar'))));
}
function app() {
  if (!CP.user || CP.user.rol !== 'ADMIN') { CP.salir(); return login(); }
  const T = [['arq', '🏗 Arquitectura híbrida'], ['trz', '🔎 Trazas ESB'], ['bd', '🗄 Base de datos'], ['seg', '🛡 Seguridad y auditoría'], ['pru', '✅ Pruebas E2E'], ['doc', '📘 Contratos']];
  const c = h('div', { class: 'main' });
  limpiar(raiz, h('div', { class: 'top' }, h('img', { src: '/shared/logo_header.png' }), h('b', { class: 'grow' }, 'Observatorio · SOA híbrida CMAC Piura'), h('button', { class: 'btn sm', onclick: async () => { await CP.salir(); login(); } }, 'Salir')),
    h('div', { class: 'tabs' }, T.map(([k, t]) => h('button', { class: k === tab ? 'on' : '', onclick: () => { tab = k; app(); } }, t))), c);
  clearInterval(timer); ({ arq, trz, bd, seg, pru, doc })[tab](c);
}
const nodo = (t, d, est) => h('div', { class: 'nodo' }, h('b', {}, h('span', { class: 'dot ' + (est || '') }), t), d);
async function arq(c) {
  const draw = async () => {
    const r = await CP.call('GET', '/admin/salud'); const s = r.data || {}, sv = s.servicios || {}, co = s.coreLegado || {}, br = (sv.core || {}).breaker || '—';
    limpiar(c, h('div', { class: 'row', style: 'align-items:center;margin-bottom:.6rem' }, h('h2', { class: 'grow' }, 'Arquitectura híbrida en ejecución'), h('button', { class: 'btn ' + (co.falla_simulada ? 'ok' : 'mal'), style: 'max-width:300px', onclick: async () => { await CP.call('POST', '/admin/core/falla', { activo: !co.falla_simulada }); toast(co.falla_simulada ? 'Core restablecido' : 'Core legado CAÍDO (simulado)', co.falla_simulada ? 'ok' : 'err'); draw(); } }, co.falla_simulada ? '▶ Restablecer core legado' : '⛔ Simular caída del core legado')),
      h('div', { class: 'capa c1' }, h('h4', {}, '1 · Canales (modernos)'), h('div', { class: 'nodos' }, nodo('CON01 Fénix', 'Web asesores · JWT + token digital', 'UP'), nodo('CON02 Caja Piura App', 'Web móvil · registro + rostro', 'UP'), nodo('CON03 RICHI', 'Asistente virtual (mismo ESB)', 'UP'))),
      h('div', { class: 'flecha' }, '▼ HTTPS · REST/JSON · X-Api-Key + Bearer JWT'),
      h('div', { class: 'capa c2' }, h('h4', {}, '2 · API Gateway + ESB-CMAC (traductor seguro)'), h('div', { class: 'nodos' }, nodo('API Gateway :8000', 'JWT · RBAC · rate-limit · cabeceras seguras · correlación', (s.gateway || {}).estado), nodo('ESB', 'Enrutamiento R01–R06 · transformación canónica · trazas'), nodo('Identidad', 'Login · refresh rotativo · TOTP · rostro (' + ((s.biometria || {}).modo || '-') + ')'))),
      h('div', { class: 'flecha' }, '▼ REST/JSON interno · identidad de sistema + JWT re-validado'),
      h('div', { class: 'capa c3' }, h('h4', {}, '3 · Servicios SOA (nuevo) — SRV01…SRV06 :8001'), h('div', { class: 'nodos' }, nodo('SRV01 Solicitudes', 'Orquestador del proceso', sv.estado), nodo('SRV02 Clientes', 'Datos cifrados + enmascarados', sv.estado), nodo('SRV03 Riesgo', 'Score + buró (simulado)', sv.estado), nodo('SRV04 Productos', 'Simulador + saldo vía ACL', sv.estado), nodo('SRV05 Desembolsos', 'Step-up + core + outbox', sv.estado), nodo('SRV06 Notificaciones', 'Utilidad', sv.estado))),
      h('div', { class: 'flecha' }, '▼ SQL                                   ▼ ACL: JSON → SOAP/XML · timeout · reintentos · circuit breaker'),
      h('div', { class: 'row' },
        h('div', { class: 'capa c4' }, h('h4', {}, '4 · Datos modernos'), h('div', { class: 'nodos' }, nodo('BD empresarial', `${(s.db || {}).motor} · esquemas usr_ cli_ prd_ sol_ rsk_ des_ ntf_ aud_`, 'UP'))),
        h('div', { class: 'capa c5' }, h('h4', {}, `5 · Sistema LEGADO · breaker: ${br}`), h('div', { class: 'nodos' }, nodo('Core financiero legado :9000', 'SOAP 1.1/XML · campos COBOL-style · latencia host', co.estado), nodo('Externos (simulados)', 'Buró de crédito · SMS/Correo/Push', 'UP')))),
      h('div', { class: 'card', style: 'margin-top:1rem' }, h('b', {}, 'Por qué híbrida: '), 'el core tradicional se conserva (no se reescribe), y la capa de APIs lo "traduce" de forma segura hacia las experiencias digitales; la lógica nueva (solicitudes, riesgo, notificaciones) vive en servicios desacoplados. Patrón Strangler Fig + Anti-Corruption Layer.'));
  };
  await draw(); timer = setInterval(draw, 6000);
}
async function trz(c) {
  const draw = async () => { const r = await CP.call('GET', '/admin/trazas?limite=40'); limpiar(c, h('h2', {}, 'Trazas del ESB (auditoría de integración)'), h('div', { class: 'card' }, h('table', {}, h('tr', {}, ['Hora', 'Correlación', 'Consumidor', 'Usuario', 'Método', 'Ruta', 'Ruta ESB', 'Servicio', 'HTTP', 'ms', 'Transformaciones'].map(x => h('th', {}, x))),
    (r.data || []).map(t => h('tr', {}, h('td', { class: 'muted' }, (t.ts || '').slice(11)), h('td', { class: 'mono' }, t.corr), h('td', {}, t.consumidor), h('td', {}, t.usuario || '—'), h('td', {}, t.metodo), h('td', { class: 'mono' }, t.ruta), h('td', {}, t.ruta_id), h('td', {}, t.servicio), h('td', {}, badge(t.status < 400 ? 'UP' : 'DOWN'), ' ', t.status), h('td', {}, t.latencia_ms), h('td', { class: 'muted' }, t.transformaciones || '')))))); };
  await draw(); timer = setInterval(draw, 3000);
}
async function bd(c) {
  const lista = (await CP.call('GET', '/admin/db/tablas')).data || [], cont = h('div', { style: 'flex:3;min-width:300px' });
  const abrir = async t => { const r = await CP.call('GET', `/admin/db/${t}?limite=25`); const rows = (r.data || {}).filas || []; const cols = rows[0] ? Object.keys(rows[0]) : [];
    limpiar(cont, h('div', { class: 'card', style: 'overflow:auto' }, h('h3', {}, t), rows.length ? h('table', {}, h('tr', {}, cols.map(k => h('th', {}, k))), rows.map(f => h('tr', {}, cols.map(k => h('td', { class: (/_enc$|_idx$|hash|pass/.test(k) ? 'cifrado' : '') + ' mono' }, f[k] === null ? '∅' : String(f[k])))))) : h('p', { class: 'muted' }, 'Sin filas'), h('p', { class: 'muted' }, 'Las columnas resaltadas (_enc, _idx, hash) muestran datos cifrados / derivados: nunca texto plano.'))); };
  limpiar(c, h('h2', {}, 'Base de datos empresarial (esquemas por dominio)'), h('div', { class: 'row', style: 'align-items:flex-start' }, h('div', { class: 'card', style: 'flex:1;min-width:230px' }, lista.map(t => h('div', { style: 'padding:.3rem 0' }, h('button', { class: 'btn ghost sm', style: 'width:100%;text-align:left', onclick: () => abrir(t.tabla) }, `${t.tabla} (${t.filas})`)))), cont));
  if (lista[0]) abrir('cli_clientes');
}
async function seg(c) {
  const draw = async () => { const v = (await CP.call('GET', '/admin/auditoria/verificar')).data || {}, a = (await CP.call('GET', '/admin/auditoria?limite=25')).data || [];
    limpiar(c, h('h2', {}, 'Seguridad y auditoría'), h('div', { class: 'row' }, h('div', { class: 'card' }, h('h3', {}, 'Integridad del registro de auditoría'), h('p', {}, badge(v.integra ? 'UP' : 'DOWN'), v.integra ? ` Cadena de hashes íntegra (${v.total} registros)` : ` ¡Alterado desde el registro ${v.primer_registro_alterado}!`), h('button', { class: 'btn ghost sm', onclick: draw }, 'Verificar de nuevo')),
      h('div', { class: 'card' }, h('h3', {}, 'Controles activos'), h('ul', { style: 'padding-left:1.1rem;line-height:1.7' }, ['JWT HS256 con iss/aud/exp/jti + refresh rotativo', 'RBAC en gateway Y en cada servicio (confianza cero)', 'AES-256-GCM por campo + índice ciego HMAC', 'Enmascarado de DNI/teléfono/correo', 'Step-up: token digital TOTP o rostro (5 min)', 'Rate-limit, bloqueo por intentos, mensajes genéricos', 'Cabeceras CSP/XFO/nosniff, validación de entrada', 'Idempotencia y outbox ante caídas del core'].map(x => h('li', {}, x))))),
      h('div', { class: 'card', style: 'margin-top:1rem;overflow:auto' }, h('h3', {}, 'Últimas operaciones auditadas'), h('table', {}, h('tr', {}, ['Hora', 'Usuario', 'Rol', 'Acción', 'Recurso', 'Resultado', 'Hash'].map(x => h('th', {}, x))), a.map(r => h('tr', {}, h('td', { class: 'muted' }, r.ts.slice(11)), h('td', {}, r.usuario), h('td', {}, r.rol), h('td', {}, r.accion), h('td', { class: 'mono' }, r.recurso), h('td', {}, r.resultado), h('td', { class: 'mono' }, r.hash)))))); };
  await draw();
}
/* Pruebas E2E en el navegador: cada una usa los canales reales vía ESB. */
async function pru(c) {
  const lis = h('ul', { class: 'tests', style: 'padding:0' }), res = h('div', { class: 'muted' });
  const call = async (key, m, p, b, tok, idem) => { const h2 = { 'X-Api-Key': key, 'Content-Type': 'application/json' }; if (tok) h2.Authorization = 'Bearer ' + tok; if (idem) h2['Idempotency-Key'] = idem; const t = performance.now(); const r = await fetch('/esb/v1' + p, { method: m, headers: h2, body: b ? JSON.stringify(b) : undefined }); const j = await r.json().catch(() => ({})); return { s: r.status, j, ms: Math.round(performance.now() - t) }; };
  const casos = [
    ['Login asesor en Fénix (CON01)', async x => { const r = await call('fenix-key-demo', 'POST', '/auth/login', { usuario: 'asesor1', password: 'Asesor#2026' }); x.as = r.j.data && r.j.data.accessToken; return [r.s === 200, r]; }],
    ['Login cliente en App (CON02)', async x => { const r = await call('app-key-demo', 'POST', '/auth/login', { usuario: 'cliente1', password: 'Cliente#2026' }); x.cl = r.j.data && r.j.data.accessToken; return [r.s === 200, r]; }],
    ['Cliente NO puede entrar a Fénix (canal/rol)', async () => { const r = await call('fenix-key-demo', 'POST', '/auth/login', { usuario: 'cliente1', password: 'Cliente#2026' }); return [r.s === 403, r]; }],
    ['Reutilización: SRV04 lo consumen CON01 y CON02', async x => { const a = await call('fenix-key-demo', 'GET', '/productos'), b = await call('app-key-demo', 'GET', '/productos'); return [a.s === 200 && b.s === 200 && a.j.meta.consumidor !== b.j.meta.consumidor, b]; }],
    ['Simulador de cuota (S/ 8,000 · 24 m · TEA 38%)', async () => { const r = await call('app-key-demo', 'POST', '/productos/simular', { producto: 'CRE-PYME', monto: 8000, plazoMeses: 24 }); return [r.s === 200 && Math.abs(r.j.data.cuota - 458.26) < .01, r]; }],
    ['Proceso completo: solicitud CON01 → APROBADA (SRV02→04→01→03→06)', async x => { const r = await call('fenix-key-demo', 'POST', '/solicitudes', { clienteId: 'CLI-0003', producto: 'CRE-PYME', monto: 7000, plazoMeses: 20 }, x.as, CP.uuid()); x.sid = r.j.data && r.j.data.solicitudId; return [r.s === 201 && r.j.data.estado === 'APROBADA', r]; }],
    ['Solicitud desde la App: ESB transforma formato', async x => { const r = await call('app-key-demo', 'POST', '/solicitudes', { tipo: 'CRE-CONS', importe: 9000, cuotas: 24 }, x.cl, CP.uuid()); return [r.s === 201 && (r.j.meta.transformaciones || []).includes('formato_app→canónico'), r]; }],
    ['Cliente suspendido → 422 con motivos', async x => { const r = await call('fenix-key-demo', 'POST', '/solicitudes', { clienteId: 'CLI-0005', producto: 'CRE-PYME', monto: 5000, plazoMeses: 12 }, x.as); return [r.s === 422, r]; }],
    ['DNI enmascarado en la API', async x => { const r = await call('fenix-key-demo', 'GET', '/clientes/CLI-0001', null, x.as); return [r.s === 200 && r.j.data.dni.startsWith('*'), r]; }],
    ['Revelar datos SIN token digital → 403', async x => { const r = await call('fenix-key-demo', 'GET', '/clientes/CLI-0001?revelar=true', null, x.as); return [r.s === 403, r]; }],
    ['Desembolso SIN step-up → 403', async x => { const r = await call('fenix-key-demo', 'POST', '/desembolsos', { solicitudId: x.sid }, x.as); return [r.s === 403, r]; }],
    ['Token digital (TOTP) → desembolso en CORE LEGADO (SOAP)', async x => { const d = await call('fenix-key-demo', 'GET', '/demo/token-digital', null, x.as); const s = await call('fenix-key-demo', 'POST', '/auth/stepup/totp', { codigo: d.j.data.codigo }, x.as); const t2 = s.j.data.accessToken; const r = await call('fenix-key-demo', 'POST', '/desembolsos', { solicitudId: x.sid }, t2); return [r.s === 200 && /^OP/.test(r.j.data.nroOperacionCore), r]; }],
    ['Saldo desde core legado vía ACL (REST→SOAP)', async x => { const c = await call('app-key-demo', 'GET', '/cuentas', null, x.cl); const r = await call('app-key-demo', 'GET', `/cuentas/${c.j.data[0].cuenta}/saldo`, null, x.cl); return [r.s === 200 && r.j.data.origen === 'CORE-LEGADO', r]; }],
    ['Cliente no ve cuenta ajena → 403', async x => { const r = await call('app-key-demo', 'GET', '/cuentas/0010-0000123457/saldo', null, x.cl); return [r.s === 403, r]; }],
    ['Token manipulado → 401', async x => { const r = await call('app-key-demo', 'GET', '/solicitudes', null, x.cl.slice(0, -4) + 'AAAA'); return [r.s === 401, r]; }],
    ['Cadena de auditoría íntegra', async () => { const l = await call('consola-key-demo', 'POST', '/auth/login', { usuario: 'admin', password: 'Admin#2026' }); const r = await call('consola-key-demo', 'GET', '/admin/auditoria/verificar', null, l.j.data.accessToken); return [r.s === 200 && r.j.data.integra, r]; }],
  ];
  const run = async () => { limpiar(lis); const x = {}; let ok = 0; for (const [n, f] of casos) { const li = h('li', {}, h('span', {}, '⏳'), n); lis.append(li); let p = false, r = null; try { [p, r] = await f(x); } catch (e) { p = false; } li.firstChild.textContent = p ? '✔' : '✘'; li.firstChild.className = p ? 'p' : 'f'; li.append(h('span', { class: 'muted right' }, r ? `HTTP ${r.s} · ${r.ms} ms` : '')); if (p) ok++; }
    res.textContent = `Resultado: ${ok}/${casos.length} pruebas correctas`; res.style.color = ok === casos.length ? 'var(--ok)' : 'var(--mal)'; res.style.fontWeight = 700; };
  limpiar(c, h('div', { class: 'row', style: 'align-items:center' }, h('h2', { class: 'grow' }, 'Pruebas end-to-end (en vivo)'), h('button', { class: 'btn', style: 'max-width:220px', onclick: run }, '▶ Ejecutar pruebas')), h('div', { class: 'card' }, lis, res), h('p', { class: 'muted' }, 'También disponibles: pytest (tests/test_e2e.py) y la colección Postman en docs/.'));
}
function doc(c) {
  limpiar(c, h('h2', {}, 'Contratos y documentación'), h('div', { class: 'card' }, h('ul', { style: 'line-height:2' }, h('li', {}, h('a', { href: 'http://127.0.0.1:8001/docs', target: '_blank', rel: 'noopener' }, 'Swagger UI de los servicios SRV01–SRV06 (OpenAPI 3.1) — :8001/docs')), h('li', {}, h('a', { href: '/esb/v1/openapi.json', target: '_blank', rel: 'noopener' }, 'OpenAPI del Gateway/ESB')), h('li', {}, 'Colección Postman: docs/CMAC_Piura_SOA.postman_collection.json'), h('li', {}, 'Nota: Swagger de servicios es interno (puerto 8001); en producción solo el gateway queda expuesto.'))));
}
CP.user && CP.user.rol === 'ADMIN' ? app() : login();
