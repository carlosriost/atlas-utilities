#!/usr/bin/env python3
"""Agrega a data/ las referencias externas (fuentes oficiales y manuales de fabricantes).

Entrada: carpetas con compatibilidad.json, reglas.json, fuentes.json y (opcional) fichas.json, en el
formato del encargo de investigación. Solo entran registros con evidencia literal comprobada en una
segunda lectura de la página ("verificado": "doble"), URL https y fuente que no sea blog ni wiki.

Uso: python3 herramientas/fusionar_externo.py <carpeta> [<carpeta> ...]
Es idempotente: antes de agregar, quita lo externo que ya hubiera.
"""
import sys, os, json, hashlib, re, datetime
from urllib.parse import urlparse

RAIZ = os.path.join(os.path.dirname(os.path.abspath(__file__)), '..')
D = lambda n: os.path.join(RAIZ, 'data', n + '.json')
carga = lambda n: json.load(open(D(n), encoding='utf-8'))
guarda = lambda n, x: json.dump(x, open(D(n), 'w', encoding='utf-8'), ensure_ascii=False, separators=(',', ':'))
md5 = lambda s: hashlib.md5(s.encode('utf-8')).hexdigest()[:10]
VETADOS = re.compile(r'wikipedia|wiki\b|blog|reddit|quora|medium\.com|youtube|facebook|scribd|pinterest|chatgpt|openai', re.I)
LECTURAS = {'si', 'cuidado', 'no'}
FAMILIAS = ['EPDM', 'NBR (nitrilo)', 'FKM (Viton)', 'PTFE (teflón)', 'Neopreno (CR)', 'Silicona', 'Grafito', 'Fibra comprimida sin asbesto', 'Poliuretano',
            'Acero al carbono', 'Inox 304 / 304L', 'Inox 316 / 316L', 'Fundición gris', 'Fundición dúctil', 'Cobre, bronce y latón', 'Aluminio', 'Acero galvanizado',
            'PVC', 'CPVC', 'PP (polipropileno)', 'PE / HDPE', 'PVDF', 'PRFV (fibra de vidrio)']

def lee(carpeta, nombre):
    p = os.path.join(carpeta, nombre)
    return json.load(open(p, encoding='utf-8')) if os.path.exists(p) else []

ft = lambda r: 'sharepoint' if r.get('fuente_tipo') == 'sharepoint' else 'externa'

def valida(r, rechazos, tabla):
    c = r.get('cita') or {}
    url = c.get('url') or ''
    ev = (r.get('evidencia') or '').strip()
    motivo = None
    if r.get('verificado') != 'doble': motivo = 'sin doble verificación'
    elif not url.startswith('https://'): motivo = 'url no https'
    elif VETADOS.search(urlparse(url).netloc + urlparse(url).path): motivo = 'fuente no aceptada'
    elif not (12 <= len(ev) <= 400): motivo = 'evidencia de largo inválido'
    elif tabla == 'compatibilidad' and r.get('lectura') not in LECTURAS: motivo = 'lectura inválida'
    elif tabla == 'compatibilidad' and not r.get('material'): motivo = 'sin material'
    if motivo: rechazos.append((tabla, motivo, r)); return False
    return True

def main(carpetas):
    hoy = datetime.date.today().isoformat()
    docs = [d for d in carga('documentos') if not d.get('externo')]
    comp = [r for r in carga('compatibilidad') if r.get('fuente_tipo') not in ('externa', 'sharepoint')]
    regl = [r for r in carga('reglas_homologacion') if r.get('fuente_tipo') not in ('externa', 'sharepoint')]
    segu = [r for r in carga('seguridad') if r.get('fuente_tipo') not in ('externa', 'sharepoint')]
    fuentes, rechazos, vistos = {}, [], set()
    ext_docs = {}

    def doc_de(c):
        url = c['url']
        if url not in ext_docs:
            f = fuentes.get(url, {})
            ext_docs[url] = {'id': md5(url), 'path': url, 'url': url, 'nombre': c.get('titulo') or f.get('titulo') or urlparse(url).netloc,
                             'organizacion': c.get('organizacion') or f.get('organizacion') or urlparse(url).netloc, 'tipo': f.get('tipo') or 'fabricante',
                             'leyenda': f.get('leyenda') or '', 'fecha_consulta': f.get('fecha_consulta') or hoy, 'area': 'externo', 'sistema': 'Referencias externas',
                             'sid': None, 'ext': 'web', 'pages': 0, 'externo': True, 'citas': 0,
                             **({'sharepoint': True, 'area': 'quimicos-planta', 'sistema': 'Fichas de seguridad de la planta (SharePoint)'} if 'sharepoint.com' in url else {})}
        ext_docs[url]['citas'] += 1
        return ext_docs[url]

    def cita_de(c):
        d = doc_de(c)
        pg = c.get('pagina') or 0
        try: pg = int(pg)
        except Exception: pg = 0
        return {'doc': c['url'], 'pagina': pg, 'id': d['id'], 'seccion': c.get('seccion') or ''}

    for carpeta in carpetas:
        for f in lee(carpeta, 'fuentes.json'):
            if f.get('url'): fuentes[f['url']] = f
    n = {'compatibilidad': 0, 'reglas': 0, 'fichas': 0}
    for carpeta in carpetas:
        for r in lee(carpeta, 'compatibilidad.json'):
            if not valida(r, rechazos, 'compatibilidad'): continue
            clave = (r['cita']['url'], r['evidencia'].strip(), r['material'], r.get('quimico_fluido'))
            if clave in vistos: continue
            vistos.add(clave)
            x = {'material': r['material'], 'quimico_fluido': r.get('quimico_fluido') or '', 'concentracion_condicion': r.get('concentracion_condicion') or '',
                 'calificacion': r.get('calificacion') or '', 'lectura': r['lectura'], 'nota': r.get('nota') or '', 'fuente_tipo': ft(r),
                 'equipo': '', 'area': 'externo', 'sistema': None, 'cita': cita_de(r['cita']), 'evidencia': r['evidencia'].strip(),
                 'verificacion': 'web-doble' if ft(r) == 'externa' else 'texto-pdf', 'porcion': 'externo_' + hoy[:7]}
            x['id'] = md5(json.dumps(x, ensure_ascii=False, sort_keys=True))
            comp.append(x); n['compatibilidad'] += 1
        for r in lee(carpeta, 'reglas.json'):
            if not valida(r, rechazos, 'reglas'): continue
            clave = (r['cita']['url'], r['evidencia'].strip(), r.get('regla'))
            if clave in vistos: continue
            vistos.add(clave)
            x = {'regla': r.get('regla') or '', 'tipo': r.get('tipo') or 'norma de diseño', 'equipo_o_fabricante': (r['cita'].get('organizacion') or ''),
                 'proceso': r.get('proceso') or '', 'materiales': r.get('materiales') or [], 'fuente_tipo': ft(r), 'area': 'externo', 'sistema': None,
                 'cita': cita_de(r['cita']), 'evidencia': r['evidencia'].strip(), 'verificacion': 'web-doble' if ft(r) == 'externa' else 'texto-pdf', 'porcion': 'externo_' + hoy[:7]}
            x['id'] = md5(json.dumps(x, ensure_ascii=False, sort_keys=True))
            regl.append(x); n['reglas'] += 1
        for r in lee(carpeta, 'fichas.json'):
            if not valida(r, rechazos, 'fichas'): continue
            clave = (r['cita']['url'], r['evidencia'].strip(), r.get('quimico'))
            if clave in vistos: continue
            vistos.add(clave)
            det = ' '.join(x for x in [f"Incompatible con: {r['incompatibles']}." if r.get('incompatibles') else '',
                                        f"Almacenamiento: {r['materiales_almacenamiento']}." if r.get('materiales_almacenamiento') else ''] if x)
            x = {'equipo': r.get('quimico') or '', 'riesgo_o_requisito': r.get('peligros') or '', 'detalle': det, 'cas': r.get('cas') or '',
                 'fuente_tipo': ft(r), 'area': 'externo', 'sistema': None, 'cita': cita_de(r['cita']), 'evidencia': r['evidencia'].strip(),
                 'verificacion': 'web-doble' if ft(r) == 'externa' else 'texto-pdf', 'porcion': 'externo_' + hoy[:7]}
            x['id'] = md5(json.dumps(x, ensure_ascii=False, sort_keys=True))
            segu.append(x); n['fichas'] += 1

    docs += list(ext_docs.values())
    guarda('documentos', docs); guarda('compatibilidad', comp); guarda('reglas_homologacion', regl); guarda('seguridad', segu)
    V = carga('verificacion')
    V['externos'] = {'sharepoint': sum(1 for d in ext_docs.values() if d.get('sharepoint')), 'registros': sum(n.values()), 'por_tabla': n, 'fuentes': len(ext_docs), 'fecha': hoy,
                     'metodo': 'Cita literal copiada de la fuente y confirmada en una segunda lectura independiente de la misma página.'}
    json.dump(V, open(D('verificacion'), 'w', encoding='utf-8'), ensure_ascii=False, indent=1)
    print('agregados', n, '| fuentes', len(ext_docs), '| rechazados', len(rechazos))
    for t, m, r in rechazos[:25]: print('  RECHAZO', t, m, json.dumps(r, ensure_ascii=False)[:140])
    fuera = {r['material'] for r in comp if r.get('fuente_tipo') == 'externa'} - set(FAMILIAS)
    if fuera: print('  materiales con nombre fuera de la lista (se clasifican por regex):', sorted(fuera)[:30])

if __name__ == '__main__':
    main(sys.argv[1:])
