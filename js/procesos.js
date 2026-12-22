// Decidir por PROCESO: qué material sirve en cada fluido de la planta, rápido y con su fuente.
// Lee data/procesos.json (índice derivado, ver herramientas/procesos.py): cada elemento apunta a un
// registro verificado, así que cada respuesta corta tiene detrás su cita.
import { D, esc, norm } from './datos.js';
import { chipCita, abrirFuente } from './ui.js';
const n = x => (x ?? 0).toLocaleString('es-CO');
const fuente = b => { const c = JSON.parse(b.dataset.cita); abrirFuente(c.id, c.pagina, b.dataset.ev, c.seccion); };

const P = () => D.procesos?.procesos || [];
const FAM = () => Object.fromEntries((D.procesos?.familias || []).map(f => [f.id, f]));
const CAT = () => Object.fromEntries((D.procesos?.categorias || []).map(c => [c.id, c]));
const reg = id => D.porId.get(id);
const cita = r => chipCita(r.cita, r.evidencia, r.verificacion === 'aproximada');

const ICONO_V = { si: '✓', cuidado: '!', no: '✕', uso: '●', nada: '?' };
const TXT_V = { si: 'Compatible según fuente', cuidado: 'Con cuidado', no: 'No recomendado', uso: 'En uso en la planta', nada: 'Sin dato' };

// qué familias de material importan para cada tipo de pieza
const TIPOS_POR_CAT = {
  empaques: ['elastomero', 'plastico'], tornilleria: ['metal'], bridas: ['metal', 'plastico'], valvulas: ['metal', 'plastico', 'elastomero'],
  tuberia: ['metal', 'plastico'], rotativos: ['metal', 'ceramico', 'plastico'], cuerpos: ['metal', 'plastico'], soportes: ['metal'], otros: ['metal', 'plastico', 'elastomero', 'ceramico'],
};

// --------------------------------------------------------------- veredicto proceso × familia
export function veredicto(proc, fid, origen = 'todas') {
  const c = proc.compat.filter(x => x.f === fid && (origen === 'todas' || (origen === 'externa') === !!x.x));
  const usos = Object.values(proc.componentes).reduce((s, cat) => s + (cat[fid]?.length || 0), 0);
  const v = new Set(c.map(x => x.v));
  let estado = 'nada';
  if (v.has('no') && v.has('si')) estado = 'cuidado';
  else if (v.has('no')) estado = 'no';
  else if (v.has('si')) estado = 'si';
  else if (v.has('cuidado')) estado = 'cuidado';
  else if (usos && origen !== 'externa') estado = 'uso';
  return { estado, compat: c, usos, mixto: v.has('no') && v.has('si'), precauciones: c.filter(x => x.v === 'cuidado').length };
}

// --------------------------------------------------------------- búsqueda de material por nombre o sinónimo
export function familiasPorTexto(q) {
  const t = norm(q).trim(); if (!t) return [];
  const fams = Object.values(FAM()).filter(f => f.id !== 'otro');
  const exactas = fams.filter(f => f.sinonimos.some(s => norm(s) === t) || norm(f.nombre) === t);
  if (exactas.length) return exactas;
  return fams.filter(f => f.sinonimos.some(s => norm(s).startsWith(t) || (t.length > 2 && norm(s).includes(t))) || norm(f.nombre).includes(t));
}

const color = p => `data-area="${p.area}"`;

// ================================================================ vista: lista de procesos + "¿sirve este material?"
export function procesos(cont, params) {
  if (!P().length) { cont.innerHTML = '<div class="vacio">Falta el índice por proceso (data/procesos.json).</div>'; return; }
  const q = params.get('m') || '';
  cont.innerHTML = `
  <div class="cabecera"><div><h1>Decidir por proceso</h1><p>Elige el fluido o escribe un material. La respuesta corta sale primero; el detalle y la fuente, cuando los pidas.</p></div></div>
  <form class="sirve" id="f-sirve" role="search">
    <label for="m-in">¿Sirve este material?</label>
    <div class="sirve-campo"><input id="m-in" name="m" list="m-lista" value="${esc(q)}" placeholder="EPDM, Viton, teflón, 316, PVC…" autocomplete="off"><button class="boton" type="submit">Revisar</button></div>
    <datalist id="m-lista">${Object.values(FAM()).filter(f => f.id !== 'otro').map(f => `<option value="${esc(f.nombre)}">`).join('')}</datalist>
  </form>
  <div id="sirve-res"></div>
  <h2 class="tit-sec">Procesos de la planta</h2>
  <div class="grid-procesos">${P().map(p => {
    const piezas = Object.values(p.componentes).reduce((s, c) => s + Object.values(c).reduce((a, v) => a + v.length, 0), 0);
    const noUsar = [...new Set(p.compat.filter(x => x.v === 'no').map(x => x.f))].length;
    return `<a class="proc-card" ${color(p)} href="#/proceso/${p.id}"><span class="proc-linea" aria-hidden="true"></span><b>${esc(p.nombre)}</b><span class="mudo">${n(piezas)} piezas con material${noUsar ? ` · <span class="rojo-t">${noUsar} materiales a evitar</span>` : ''}</span></a>`;
  }).join('')}</div>
  ${brechasHTML()}`;
  const f = document.getElementById('f-sirve');
  f.onsubmit = e => { e.preventDefault(); const v = f.m.value.trim(); history.replaceState(null, '', '#/procesos?keep=1&m=' + encodeURIComponent(v)); pintarSirve(v); };
  if (q) pintarSirve(q); else setTimeout(() => document.getElementById('m-in')?.focus(), 50);
}

function pintarSirve(q) {
  const out = document.getElementById('sirve-res');
  const fams = familiasPorTexto(q);
  if (!q.trim()) { out.innerHTML = ''; return; }
  if (!fams.length) { out.innerHTML = `<div class="vacio hoja">No reconozco «${esc(q)}» como material. Prueba con el nombre genérico: EPDM, NBR, Viton, PTFE, 304, 316, acero al carbono, PVC, PP.</div>`; return; }
  const fam = fams[0];
  const otras = fams.slice(1, 5);
  const filas = P().map(p => ({ p, v: veredicto(p, fam.id) }));
  const orden = { no: 0, cuidado: 1, si: 2, uso: 3, nada: 4 };
  filas.sort((a, b) => orden[a.v.estado] - orden[b.v.estado]);
  out.innerHTML = `<section class="hoja sirve-res">
    <div class="sirve-cab"><h2>${esc(fam.nombre)}</h2>${otras.length ? `<span class="mudo pequeno">¿Querías decir ${otras.map(o => `<a href="#/procesos?m=${encodeURIComponent(o.nombre)}">${esc(o.nombre)}</a>`).join(', ')}?</span>` : ''}</div>
    <div class="veredictos">${filas.map(({ p, v }) => `
      <details class="ver-fila" ${color(p)}>
        <summary><span class="ver-ico v-${v.estado}" aria-hidden="true">${ICONO_V[v.estado]}</span><span class="ver-proc">${esc(p.nombre)}</span><span class="ver-txt v-${v.estado}-t">${v.mixto ? 'Depende de la concentración o la condición' : TXT_V[v.estado]}${v.estado === 'si' && v.precauciones ? ` (con ${v.precauciones} precaución${v.precauciones > 1 ? 'es' : ''})` : ''}${v.usos && v.estado !== 'uso' ? ` · ${v.usos} en uso` : ''}</span></summary>
        <div class="ver-det">${detalleVeredicto(p, fam, v)}</div>
      </details>`).join('')}</div>
    <p class="mudo pequeno nota-ver">✓ y ✕ salen de tablas y reglas de los fabricantes, con su condición (concentración, temperatura). ● solo dice que la planta ya lo usa en ese fluido. «Sin dato» es información por pedir.</p>
  </section>`;
}

function detalleVeredicto(p, fam, v) {
  const partes = [];
  if (v.compat.length) partes.push(`<ul class="lista-fuente">${v.compat.map(c => { const { r } = reg(c.id); return `<li><span class="ver-ico mini v-${c.v}">${ICONO_V[c.v]}</span><span>${c.x ? '<span class="etq ext">externa</span> ' : ''}${r.calificacion ? `<b>${esc(r.calificacion)}</b> — ` : ''}${esc(r.material)} con ${esc(r.quimico_fluido)}${r.concentracion_condicion ? ` (${esc(r.concentracion_condicion)})` : ''} ${cita(r)}</span></li>`; }).join('')}</ul>`);
  if (v.usos) {
    const ids = Object.values(p.componentes).flatMap(c => c[fam.id] || []);
    partes.push(`<p class="pequeno mudo" style="margin:8px 0 4px">Dónde se usa en la planta:</p><ul class="lista-fuente">${ids.slice(0, 8).map(id => { const { r } = reg(id); return `<li><span class="ver-ico mini v-uso">●</span><span>${esc(r.componente)} — ${esc(r.material)}${r.norma_grado ? ` (${esc(r.norma_grado)})` : ''} · <span class="mudo">${esc(r.equipo)}</span> ${cita(r)}</span></li>`; }).join('')}${ids.length > 8 ? `<li class="mudo">y ${ids.length - 8} más en <a href="#/proceso/${p.id}">la vista del proceso</a></li>` : ''}</ul>`);
  }
  if (v.estado === 'no' || v.estado === 'nada' || v.estado === 'cuidado') {
    const alt = alternativas(p, fam);
    partes.push(alt.length ? `<p class="pequeno" style="margin:10px 0 4px"><b>Alternativas en este proceso</b> <span class="mudo">(para contingencia: confirma presión y temperatura y apruébalo con ingeniería)</span></p><div class="chips-mat">${alt.map(a => `<a class="chip-mat v-${a.estado}-b" href="#/procesos?m=${encodeURIComponent(a.nombre)}"><span class="ver-ico mini v-${a.estado}">${ICONO_V[a.estado]}</span>${esc(a.nombre)}</a>`).join('')}</div>` : '<p class="pequeno mudo">No hay alternativas documentadas del mismo tipo de material para este proceso.</p>');
  }
  if (v.estado === 'nada') partes.unshift(`<p class="pequeno">Ningún documento de la planta dice si ${esc(fam.nombre)} sirve con ${esc(p.nombre.toLowerCase())}. Está en la lista de información por pedir.</p>`);
  return partes.join('');
}

function alternativas(p, fam) {
  const F = FAM();
  const mismas = Object.values(F).filter(f => f.tipo === fam.tipo && f.id !== fam.id && f.id !== 'otro');
  const rank = { si: 0, uso: 1, cuidado: 2 };
  return mismas.map(f => ({ ...f, ...veredicto(p, f.id) })).filter(a => a.estado in rank).sort((a, b) => rank[a.estado] - rank[b.estado] || b.usos - a.usos).slice(0, 6);
}

// "Puede reemplazarlo": materiales del mismo tipo que alguna fuente da como aptos en este proceso
function reemplazos(p, fam) {
  if (!fam) return '';
  if (fam.id === 'otro') return `<div class="reemplazos"><p class="pequeno mudo">Este material no se pudo ubicar en una familia (por ejemplo, un nombre comercial sin composición), así que Atlas no propone reemplazos. Revisa la fuente de cada pieza.</p></div>`;
  const alt = alternativas(p, fam);
  const v = veredicto(p, fam.id);
  return `<div class="reemplazos"><p class="pequeno"><b>Puede reemplazarlo en ${esc(p.nombre.toLowerCase())}</b>${v.estado === 'no' ? ' <span class="rojo-t">· este material no es recomendado aquí</span>' : ''}</p>${alt.length ? `<div class="chips-mat">${alt.map(a => `<a class="chip-mat v-${a.estado}-b" href="#/procesos?m=${encodeURIComponent(a.nombre)}" title="${esc(TXT_V[a.estado])}"><span class="ver-ico mini v-${a.estado}">${ICONO_V[a.estado]}</span>${esc(a.nombre)}</a>`).join('')}</div><p class="pequeno mudo" style="margin:4px 0 0">✓ según fuente; ● la planta ya lo usa en este proceso. Es una opción para contingencia: confirma presión y temperatura y apruébalo con ingeniería.</p>` : '<p class="pequeno mudo">Ninguna fuente da un reemplazo del mismo tipo para este proceso. Está en la lista de información por pedir.</p>'}</div>`;
}

function brechasHTML() {
  const B = D.procesos?.brechas || []; if (!B.length) return '';
  const F = FAM(); const porP = {};
  for (const b of B) (porP[b.proceso] ||= { nada: [], uso: [] })[b.estado === 'sin dato' ? 'nada' : 'uso'].push(F[b.familia]?.nombre || b.familia);
  return `<details class="hoja brechas"><summary><b>Información por pedir</b> <span class="mudo">· ${B.filter(b => b.estado === 'sin dato').length} combinaciones sin ningún dato</span></summary>
    <p class="mudo pequeno">Materiales habituales sobre los que ningún documento de la planta dice si sirven en ese proceso. «Solo en uso» quiere decir que la planta lo tiene instalado, pero ninguna tabla confirma la compatibilidad.</p>
    <div class="tabla-env"><table class="tabla"><thead><tr><th>Proceso</th><th>Sin ningún dato</th><th>Solo en uso, sin tabla</th></tr></thead><tbody>${P().map(p => porP[p.id] ? `<tr><td><b>${esc(p.nombre)}</b></td><td>${porP[p.id].nada.map(esc).join(', ') || '—'}</td><td class="mudo">${porP[p.id].uso.map(esc).join(', ') || '—'}</td></tr>` : '').join('')}</tbody></table></div></details>`;
}

// ================================================================ vista: un proceso, con su línea interactiva
const EQUIPO_SVG = {
  vapor: '<rect x="18" y="70" width="170" height="110" rx="55" class="eq-f"/><rect x="18" y="70" width="170" height="110" rx="55" class="eq-l"/><path class="eq-l" d="M86 158c-12-9-3-24 6-30 0 9 9 12 9 21 3-3 6-9 6-15 9 9 9 24-3 30"/><path class="eq-l" d="M150 70V40h40"/>',
  combustibles: '<rect x="40" y="60" width="130" height="130" rx="18" class="eq-f"/><rect x="40" y="60" width="130" height="130" rx="18" class="eq-l"/><path class="eq-l" d="M95 165c-16-12-4-34 8-42 0 12 12 16 12 28 4-4 8-12 8-20 12 12 12 32-4 40"/>',
  biogas: '<path class="eq-f" d="M30 190V120a75 60 0 0 1 150 0v70z"/><path class="eq-l" d="M30 190V120a75 60 0 0 1 150 0v70zM30 190h150"/><circle class="eq-l" cx="80" cy="160" r="5"/><circle class="eq-l" cx="120" cy="150" r="4"/>',
  amoniaco: '<circle cx="105" cy="125" r="70" class="eq-f"/><circle cx="105" cy="125" r="70" class="eq-l"/><path class="eq-l" d="M105 75v100M62 100l86 50M62 150l86-50"/>',
  co2: '<rect x="60" y="30" width="90" height="170" rx="45" class="eq-f"/><rect x="60" y="30" width="90" height="170" rx="45" class="eq-l"/><text x="105" y="125" text-anchor="middle" class="eq-t">CO₂</text>',
  aire: '<rect x="30" y="80" width="160" height="90" rx="14" class="eq-f"/><rect x="30" y="80" width="160" height="90" rx="14" class="eq-l"/><circle class="eq-l" cx="80" cy="125" r="28"/><path class="eq-l" d="M80 97v56M52 125h56M130 100h40M130 125h40M130 150h40"/>',
  aceites: '<path class="eq-f" d="M105 40c30 45 55 75 55 105a55 55 0 0 1-110 0c0-30 25-60 55-105z"/><path class="eq-l" d="M105 40c30 45 55 75 55 105a55 55 0 0 1-110 0c0-30 25-60 55-105z"/>',
 soda: null, acidos: null, cloro: null,
  quimicos: '<rect x="45" y="50" width="120" height="150" rx="20" class="eq-f"/><rect x="45" y="50" width="120" height="150" rx="20" class="eq-l"/><path class="eq-l" d="M90 90v25l-20 40h70l-20-40V90M84 90h42"/>',
  'agua-residual': '<path class="eq-f" d="M25 110h170v60a25 25 0 0 1-25 25H50a25 25 0 0 1-25-25z"/><path class="eq-l" d="M25 110h170v60a25 25 0 0 1-25 25H50a25 25 0 0 1-25-25zM25 135c20-14 35 14 55 0s35 14 55 0 35 14 60 2"/><circle class="eq-l" cx="70" cy="170" r="5"/><circle class="eq-l" cx="130" cy="175" r="4"/>',
  agua: '<rect x="35" y="60" width="140" height="130" rx="16" class="eq-f"/><rect x="35" y="60" width="140" height="130" rx="16" class="eq-l"/><path class="eq-l" d="M60 90h90M60 115h90M60 140h90M60 165h90"/>',
};
// posiciones de los puntos de la línea (viewBox 0 0 960 260)
const PUNTOS = [
  // [pieza, x, y, x etiqueta, y etiqueta, anclaje]
  ['cuerpos', 105, 205, 105, 242, 'middle'], ['tuberia', 300, 126, 300, 94, 'middle'], ['bridas', 424, 72, 424, 46, 'middle'],
  ['empaques', 424, 182, 424, 214, 'middle'], ['tornilleria', 360, 172, 342, 206, 'end'],
  ['valvulas', 590, 62, 590, 36, 'middle'], ['rotativos', 744, 182, 744, 214, 'middle'], ['soportes', 880, 172, 880, 236, 'middle'],
];

export function proceso(cont, params, id) {
  const p = P().find(x => x.id === id);
  if (!p) { cont.innerHTML = '<div class="vacio">Proceso no encontrado. <a href="#/procesos">Ver todos</a></div>'; return; }
  const C = CAT();
  const piezasCat = cat => Object.values(p.componentes[cat] || {}).reduce((a, v) => a + v.length, 0);
  const puntaje = c => (c.f ? 4 : 0) + (c.k ? 2 : 0) + (/dise/i.test(reg(c.id)?.r.parametro) ? 1 : 0);
  const condTop = [...p.condiciones].sort((a, b) => puntaje(b) - puntaje(a)).slice(0, 3).map(c => reg(c.id)?.r).filter(Boolean);
  // solo lo que ninguna fuente aprueba en este proceso; si una fuente dice que sí y otra que no, queda «con cuidado» y se ve en la pieza
  const evitar = [...new Map(p.compat.filter(x => x.v === 'no' && veredicto(p, x.f).estado === 'no').map(x => [x.f, x])).values()];
  const F = FAM();
  cont.innerHTML = `<div ${color(p)}>
  <header class="cab-sistema" ${color(p)}><a class="pequeno" href="#/procesos">Decidir por proceso</a><h1>${esc(p.nombre)}</h1><p>${esc(p.descripcion)}</p>
    ${condTop.length ? `<div class="cond-chips">${condTop.map(r => `<span class="cond-chip"><span class="mudo">${esc(r.parametro)}</span> <b>${esc(r.valor)} ${esc(r.unidad || '')}</b> ${cita(r)}</span>`).join('')}</div>` : ''}
    <span class="tuberia" aria-hidden="true"></span></header>
  <div class="proc-layout">
    <section class="hoja linea-proc">
      <p class="mudo pequeno" style="margin:0 0 4px">Toca una pieza de la línea para ver qué material lleva en este proceso.</p>
      <svg class="linea-svg" viewBox="0 0 960 260" role="group" aria-label="Línea de ${esc(p.nombre)}">
        <g class="eq">${EQUIPO_SVG[p.id] || (['soda', 'acidos', 'cloro'].includes(p.id) ? EQUIPO_SVG.quimicos : EQUIPO_SVG.agua)}</g>
        <path class="tubo-borde" d="M190 126 H940"/><path class="tubo" d="M190 126 H940"/><path class="fluido" d="M190 126 H940"/>
        <g class="pieza-dib"><rect x="404" y="92" width="14" height="68" rx="3"/><rect x="430" y="92" width="14" height="68" rx="3"/><rect x="418" y="96" width="12" height="60" class="junta"/><circle cx="424" cy="98" r="4"/><circle cx="424" cy="154" r="4"/></g>
        <g class="pieza-dib"><path d="M560 104 L620 148 V104 L560 148 Z"/><path d="M590 126 V84 M574 84 h32"/></g>
        <g class="pieza-dib"><circle cx="744" cy="126" r="30"/><path d="M744 126 l18 -14 M744 126 l-6 22 M744 126 l-20 -6"/></g>
        <g class="pieza-dib"><path d="M880 140 v60 M860 200 h40"/></g>
        ${PUNTOS.map(([cat, x, y, tx, ty, an]) => { const k = piezasCat(cat); return `<g class="punto ${k ? '' : 'vacio-p'}" data-cat="${cat}" tabindex="0" role="button" aria-label="${esc(C[cat]?.nombre || cat)}: ${k} piezas"><circle class="halo" cx="${x}" cy="${y}" r="16"/><circle class="nucleo" cx="${x}" cy="${y}" r="9"/><text x="${tx}" y="${ty}" text-anchor="${an}">${esc(C[cat]?.nombre || cat)}${k ? ` · ${k}` : ''}</text></g>`; }).join('')}
      </svg>
      <div class="piezas-lista">${[...PUNTOS.map(x => x[0]), 'otros'].filter(c => c !== 'otros' || piezasCat('otros')).map(c => `<button class="chip-otros ${piezasCat(c) ? '' : 'sin'}" type="button" data-cat="${c}">${esc(C[c]?.nombre || c)} <small>${piezasCat(c)}</small></button>`).join('')}</div>
    </section>
    <aside class="hoja tarjeta-pieza" id="tarjeta" aria-live="polite"><div class="vacio" style="padding:20px">Elige una pieza en la línea.</div></aside>
  </div>
  <div class="franjas">
    <section class="franja"><h3><span class="ver-ico mini v-no">✕</span> No usar en este proceso</h3>${evitar.length ? `<div class="chips-mat">${evitar.map(x => { const { r } = reg(x.id); return `<button class="chip-mat v-no-b" type="button" data-cita='${esc(JSON.stringify(r.cita))}' data-ev="${esc(r.evidencia)}">${esc(F[x.f]?.nombre || x.f)} <small class="mudo">${esc(r.quimico_fluido || '')}</small></button>`; }).join('')}</div>` : '<p class="mudo pequeno">Ninguna fuente prohíbe un material en este proceso. Eso no significa que todos sirvan.</p>'}</section>
    ${p.alertas.length ? `<section class="franja"><h3><span class="ver-ico mini v-cuidado">!</span> Reglas y alertas</h3><ul class="lista-fuente">${[...p.alertas].sort((a, b) => (b.x || 0) - (a.x || 0)).slice(0, 5).map(a => { const { r } = reg(a.id); return `<li><span>${a.x ? '<span class="etq ext">norma / guía</span> ' : ''}${esc(r.regla || r.detalle || r.riesgo_o_requisito)} ${cita(r)}</span></li>`; }).join('')}</ul>${p.alertas.length > 5 ? `<p class="pequeno mudo">y ${p.alertas.length - 5} más en <a href="#/reglas">Reglas</a></p>` : ''}</section>` : ''}
    <section class="franja"><h3><span class="ver-ico mini v-nada">?</span> Falta información</h3><p class="pequeno">${(() => { const b = (D.procesos.brechas || []).filter(x => x.proceso === p.id && x.estado === 'sin dato').map(x => F[x.familia]?.nombre); return b.length ? `Sin ningún dato para: ${b.map(esc).join(', ')}.` : 'Los materiales habituales tienen al menos un dato.'; })()} <a href="#/procesos">Ver la lista completa</a></p></section>
  </div></div>`;
  const tarjeta = document.getElementById('tarjeta');
  const abrir = cat => {
    cont.querySelectorAll('.punto, .chip-otros').forEach(g => g.classList.toggle('activo', g.dataset.cat === cat));
    tarjeta.innerHTML = tarjetaPieza(p, cat); tarjeta.classList.remove('entra'); void tarjeta.offsetWidth; tarjeta.classList.add('entra');
    if (innerWidth < 960) tarjeta.scrollIntoView({ behavior: 'smooth', block: 'start' });
  };
  cont.querySelectorAll('.punto, .chip-otros').forEach(g => {
    g.addEventListener('click', () => abrir(g.dataset.cat));
    g.addEventListener('keydown', e => { if (e.key === 'Enter' || e.key === ' ') { e.preventDefault(); abrir(g.dataset.cat); } });
  });
  cont.querySelectorAll('.chip-mat[data-cita]').forEach(b => b.onclick = () => fuente(b));
  const primera = PUNTOS.map(x => x[0]).find(c => piezasCat(c)) ; if (primera) abrir(params.get('pieza') || primera);
}

function tarjetaPieza(p, cat) {
  const C = CAT(), F = FAM();
  const fams = Object.entries(p.componentes[cat] || {}).sort((a, b) => b[1].length - a[1].length);
  const tipos = TIPOS_POR_CAT[cat] || [];
  const compat = [...new Map(p.compat.filter(x => tipos.includes(F[x.f]?.tipo)).map(x => [x.f + x.v, x])).values()];
  const total = fams.reduce((a, [, v]) => a + v.length, 0);
  const grupoV = v => compat.filter(x => x.v === v);
  return `<h2>${esc(C[cat]?.nombre || cat)}</h2>
  ${total ? `<p class="mudo pequeno" style="margin:2px 0 10px">${total} ${total === 1 ? 'pieza documentada' : 'piezas documentadas'} en ${esc(p.nombre.toLowerCase())}</p>
  <h3 class="sub-t">En la planta se usa</h3>
  <div class="usos">${fams.map(([f, ids]) => `<details class="uso"><summary><span class="barra-uso" style="--w:${Math.max(8, Math.round(100 * ids.length / fams[0][1].length))}%"></span><b>${esc(F[f]?.nombre || f)}</b><span class="mudo">${ids.length}</span></summary>
    ${reemplazos(p, F[f])}
    <ul class="lista-fuente">${ids.map(id => { const { r } = reg(id); return `<li><span>${esc(r.componente)} — ${esc(r.material)}${r.norma_grado ? ` <code>${esc(r.norma_grado)}</code>` : ''}${r.presion_max || r.temperatura_max ? ` <span class="mudo">(${[r.presion_max, r.temperatura_max].filter(Boolean).map(esc).join(' · ')})</span>` : ''}<br><span class="mudo pequeno">${esc(r.equipo)}</span> ${cita(r)}</span></li>`; }).join('')}</ul></details>`).join('')}</div>`
    : `<div class="vacio" style="padding:14px 0;text-align:left">Ningún documento dice qué material lleva esta pieza en este proceso.</div>`}
  ${compat.length ? `<h3 class="sub-t">Compatibilidad según fuente</h3>${Object.entries(compat.reduce((g, x) => { const { r } = reg(x.id); const k = r.quimico_fluido + (r.concentracion_condicion ? ` · ${r.concentracion_condicion}` : ''); (g[k] ||= []).push(x); return g; }, {})).map(([fl, xs]) => `<div class="grupo-fluido"><span class="mudo pequeno">${esc(fl)}</span><div class="chips-mat">${xs.sort((a, b) => ({ si: 0, cuidado: 1, no: 2 })[a.v] - ({ si: 0, cuidado: 1, no: 2 })[b.v]).map(x => { const { r } = reg(x.id); return `<button class="chip-mat v-${x.v}-b" type="button" title="${esc(r.calificacion || r.nota || '')}" data-cita='${esc(JSON.stringify(r.cita))}' data-ev="${esc(r.evidencia)}"><span class="ver-ico mini v-${x.v}">${ICONO_V[x.v]}</span>${esc(F[x.f]?.nombre || x.f)}</button>`; }).join('')}</div></div>`).join('')}` : ''}
  <p class="mudo pequeno" style="margin-top:12px">Para revisar un material puntual: <a href="#/procesos">¿Sirve este material?</a></p>`;
}

// los chips de la tarjeta se crean después: delegación para abrir su fuente
document.addEventListener('click', e => {
  const b = e.target.closest('#tarjeta .chip-mat[data-cita]'); if (!b) return;
  fuente(b);
});

// ================================================================ matriz material × proceso (Decidir → Compatibilidad)
const CORTO = { vapor: 'Vapor', combustibles: 'Gas · GLP · ACPM', biogas: 'Biogás · H₂S', amoniaco: 'Amoníaco', co2: 'CO₂', aire: 'Aire', aceites: 'Aceites', soda: 'Soda', acidos: 'Ácidos', cloro: 'Cloro', 'agua-residual': 'Agua residual', agua: 'Agua' };
const TIPO_NOM = { elastomero: 'Empaques y elastómeros', metal: 'Metales', plastico: 'Plásticos', ceramico: 'Cerámicos' };
export function matrizCompat(el) {
  let origen = 'todas', q = '', soloDatos = true, sel = null;
  el.innerHTML = `<div class="filtros mz-filtros">
      <input type="search" id="mz-q" placeholder="Material o fluido: EPDM, viton, 316, amoníaco, soda…" aria-label="Buscar material o fluido">
      <div class="seg" role="group" aria-label="Origen de los datos">${[['todas', 'Todas las fuentes'], ['planta', 'Documentos de la planta'], ['externa', 'Referencias externas']].map(([k, t]) => `<button type="button" data-o="${k}" class="${k === origen ? 'activo' : ''}">${t}</button>`).join('')}</div>
      <label class="pequeno mudo"><input type="checkbox" id="mz-solo" checked> Ocultar materiales sin datos</label></div>
    <div class="leyenda"><span><span class="ver-ico mini v-si">✓</span>Sirve según fuente</span><span><span class="ver-ico mini v-cuidado">!</span>Con cuidado o depende de la condición</span><span><span class="ver-ico mini v-no">✕</span>No recomendado</span><span><span class="ver-ico mini v-uso">●</span>En uso en la planta, sin tabla</span><span><span class="ver-ico mini v-nada">?</span>Sin dato</span></div>
    <div class="tabla-env ajuste mz-env" id="mz"></div><div id="mz-det"></div>`;
  const pintar = () => {
    const F = Object.values(FAM()).filter(f => f.id !== 'otro');
    const tq = norm(q).trim();
    const fq = tq ? familiasPorTexto(q) : [];
    let procs = P();
    const pq = tq ? procs.filter(p => norm(p.nombre).includes(tq) || norm(CORTO[p.id]).includes(tq) || (tq === 'nh3' && p.id === 'amoniaco') || (tq === 'naoh' && p.id === 'soda') || (tq === 'hcl' && p.id === 'acidos')) : [];
    if (pq.length) procs = pq;
    let fams = fq.length ? fq : F;
    const celdas = fams.map(f => ({ f, vs: procs.map(p => ({ p, v: veredicto(p, f.id, origen === 'planta' ? 'planta' : origen) })) }));
    const filtradas = celdas.filter(c => !soloDatos || c.vs.some(x => x.v.estado !== 'nada' && (origen === 'todas' || x.v.compat.length)));
    if (tq && !fq.length && !pq.length) { document.getElementById('mz').innerHTML = `<div class="vacio">No reconozco «${esc(q)}». Prueba con un material (EPDM, 316, PVC) o un fluido (amoníaco, vapor, soda).</div>`; return; }
    let tipoAnt = '';
    document.getElementById('mz').innerHTML = `<table class="matriz mz"><thead><tr><th>Material</th>${procs.map((p, j) => `<th data-c="${j}" data-area="${p.area}"><span class="th-proc">${esc(CORTO[p.id] || p.nombre)}</span></th>`).join('')}</tr></thead><tbody>${filtradas.map((c, i) => {
      const sep = c.f.tipo !== tipoAnt ? `<tr class="mz-grupo"><td colspan="${procs.length + 1}">${esc(TIPO_NOM[c.f.tipo] || c.f.tipo)}</td></tr>` : ''; tipoAnt = c.f.tipo;
      return sep + `<tr><th data-f="${i}">${esc(c.f.nombre)}</th>${c.vs.map(({ p, v }, j) => `<td data-f="${i}" data-c="${j}"><button type="button" class="mz-c v-${v.estado}" data-p="${p.id}" data-fam="${c.f.id}" aria-label="${esc(c.f.nombre)} con ${esc(p.nombre)}: ${TXT_V[v.estado]}">${ICONO_V[v.estado]}${v.compat.length > 1 ? `<sup>${v.compat.length}</sup>` : ''}</button></td>`).join('')}</tr>`;
    }).join('')}</tbody></table>`;
    const mz = el.querySelector('.matriz');
    mz.addEventListener('mouseover', e => { const td = e.target.closest('td'); mz.querySelectorAll('th.cruz').forEach(x => x.classList.remove('cruz')); if (!td || td.dataset.f == null) return; mz.querySelector(`tbody th[data-f="${td.dataset.f}"]`)?.classList.add('cruz'); mz.querySelector(`thead th[data-c="${td.dataset.c}"]`)?.classList.add('cruz'); });
    mz.addEventListener('mouseleave', () => mz.querySelectorAll('th.cruz').forEach(x => x.classList.remove('cruz')));
    if (sel) detalle(sel.p, sel.f);
  };
  const detalle = (pid, fid) => {
    sel = { p: pid, f: fid };
    const p = P().find(x => x.id === pid), fam = FAM()[fid];
    const v = veredicto(p, fid, origen === 'planta' ? 'planta' : origen);
    el.querySelectorAll('.mz-c').forEach(b => b.classList.toggle('sel', b.dataset.p === pid && b.dataset.fam === fid));
    const det = document.getElementById('mz-det');
    det.innerHTML = `<section class="hoja mz-detalle" data-area="${p.area}"><div class="sirve-cab"><span class="ver-ico v-${v.estado}">${ICONO_V[v.estado]}</span><h2>${esc(fam.nombre)} con ${esc(p.nombre.toLowerCase())}</h2><span class="ver-txt v-${v.estado}-t">${v.mixto ? 'Depende de la concentración o la condición' : TXT_V[v.estado]}</span></div>${detalleVeredicto(p, fam, v)}</section>`;
    det.scrollIntoView({ behavior: 'smooth', block: 'nearest' });
  };
  el.addEventListener('click', e => { const b = e.target.closest('.mz-c'); if (b) detalle(b.dataset.p, b.dataset.fam); const o = e.target.closest('[data-o]'); if (o) { origen = o.dataset.o; el.querySelectorAll('[data-o]').forEach(x => x.classList.toggle('activo', x === o)); pintar(); } });
  document.getElementById('mz-q').oninput = e => { q = e.target.value; pintar(); };
  document.getElementById('mz-solo').onchange = e => { soloDatos = e.target.checked; pintar(); };
  pintar();
}
