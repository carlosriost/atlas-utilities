#!/usr/bin/env python3
"""Genera data/procesos.json: un índice por PROCESO (fluido) sobre los registros verificados.

No crea datos nuevos: solo clasifica registros existentes (que ya tienen documento, página y
evidencia) por proceso, por tipo de componente y por familia de material, con reglas fijas
(expresiones regulares) que se pueden revisar en este archivo. Cada elemento apunta al id del
registro original, así que la pantalla siempre puede mostrar la cita.

También lista las BRECHAS: combinaciones proceso × material sobre las que ningún documento de la
planta dice nada, para pedirlas o buscarlas en fuentes oficiales.

Uso:  python3 herramientas/procesos.py   (desde la raíz del repositorio)
"""
import json, os, re, collections

RAIZ = os.path.join(os.path.dirname(os.path.abspath(__file__)), '..')
D = lambda n: os.path.join(RAIZ, 'data', n + '.json')
carga = lambda n: json.load(open(D(n), encoding='utf-8'))

# ---------------------------------------------------------------- procesos (por fluido)
PROCESOS = [
    ('vapor', 'Vapor y condensado', 'calderas', 'Generación y distribución de vapor, agua de alimentación, condensado y purgas.',
     r'vapor(?!es)|steam|condensad|condensate|agua de caldera|agua de alimentaci|boiler water|feed ?water|purga'),
    ('combustibles', 'Gas natural, GLP y ACPM', 'calderas', 'Combustibles de los quemadores de las calderas.',
     r'gas natural|natural gas|\bglp\b|\blpg\b|propano|propane|acpm|di[eé]sel|fuel oil|combustible'),
    ('biogas', 'Biogás', 'residuales', 'Biogás de la PTAR: recuperación, impulsión y quema en la Caldera 5.',
     r'biog[aá]s|biogas|\bh2s\b|sulfuro de hidr'),
    ('amoniaco', 'Amoníaco (refrigeración)', 'maquinaria', 'Circuito de NH₃ de los compresores MYCOM: líneas, válvulas y separadores.',
     r'amon[ií]ac|\bnh3\b|nh₃|r-?717|ammonia'),
    ('co2', 'CO₂', 'maquinaria', 'Recuperación, purificación y distribución de CO₂.',
     r'\bco2\b|co₂|di[oó]xido de carbono|carbon dioxide|r-?744'),
    ('aire', 'Aire comprimido', 'maquinaria', 'Compresores, secadores y red de aire de planta e instrumentos.',
     r'aire comprimido|compressed air|aire de instrument|instrument air|aire de planta|\baire\b|\bair\b'),
    ('aceites', 'Aceites y lubricantes', 'maquinaria', 'Aceite de compresores, grasas y lubricantes.',
     r'aceite|\boil\b|lubric|grasa|grease'),
    ('soda', 'Soda cáustica (NaOH)', 'desmineralizador', 'Regeneración aniónica, CIP alcalino y dosificación de soda.',
     r'soda|naoh|hidr[oó]xido de sodio|caustic|c[aá]ustic|alcalin'),
    ('acidos', 'Ácidos (HCl y otros)', 'desmineralizador', 'Regeneración catiónica, limpiezas ácidas y dosificación de ácido.',
     r'[aá]cido|\bacid|\bhcl\b|clorh[ií]dric|n[ií]tric|sulf[uú]ric|fosf[oó]ric|c[ií]tric|ox[aá]lic'),
    ('cloro', 'Cloro e hipoclorito', 'desmineralizador', 'Desinfección y limpiezas con cloro, hipoclorito u ozono.',
     r'hipoclor|hypochlor|\bcloro\b|chlorine|naocl|ozono|ozone|clorad'),
    ('agua-residual', 'Agua residual, lodos y polímero', 'residuales', 'Tratamiento de agua residual, lodos y preparación de polímero.',
     r'residual|\blodo|sludge|wastewater|pol[ií]mero|polymer|efluente|effluent'),
    ('agua', 'Agua de servicio y tratada', 'desmineralizador', 'Agua desmineralizada, permeado de ósmosis, agua de servicio y de enfriamiento.',
     r'desmineraliz|demineraliz|permeado|permeate|[oó]smosis|osmosis|agua tratada|agua de servicio|agua potable|agua blanda|agua de enfriamiento|cooling water|\bagua\b|\bwater\b|coagulante|hidroxicloruro|policloruro|per[oó]xido de hidr'),
]
RX_PROC = [(p[0], re.compile(p[4], re.I)) for p in PROCESOS]

def procesos_de(texto):
    t = texto or ''
    out = [pid for pid, rx in RX_PROC if rx.search(t)]
    # "agua" genérica no se suma cuando el texto ya es de vapor o de agua residual
    if 'agua' in out and ({'vapor', 'agua-residual'} & set(out)) and not re.search(r'desmineraliz|permeado|[oó]smosis|agua de servicio|agua tratada', t, re.I):
        out.remove('agua')
    # "aire" por sí solo aparece en textos de combustión (aire de combustión): solo cuenta si no es combustible
    # "servicio ácido (H2S)" es corrosión por sulfuro (biogás), no un químico de dosificación
    if 'acidos' in out and 'biogas' in out and not re.search(r'hcl|clorh|n[ií]tric|sulf[uú]ric|fosf|c[ií]tric', t, re.I):
        out.remove('acidos')
    if 'aire' in out and 'combustibles' in out and not re.search(r'aire comprimido|compressed air|instrument', t, re.I):
        out.remove('aire')
    return out

# ---------------------------------------------------------------- tipo de componente
CATEGORIAS = [
    ('tornilleria', 'Tornillería', r'perno|tornill|esp[aá]rrag|tuerca|\bstud|\bbolt|\bnut\b|arandela|washer|prisionero'),
    ('bridas', 'Bridas', r'\bbrida|flange|flanche'),
    ('empaques', 'Empaques y sellos', r'junta|empaque|empaquetadura|o-?ring|\bsello|\bseal|gasket|packing|diafragma|diaphragm|v-?ring|anillo|\bring\b|membrana del|asiento|\bseat'),
    ('valvulas', 'Válvulas', r'v[aá]lvula|\bvalve|obturador|v[aá]stago|\bstem\b|\bbola\b|\bdisco\b|\bdisc\b'),
    ('tuberia', 'Tubería y accesorios', r'tuber[ií]a|\btubo|\bpipe|piping|niple|\bcodo|accesorio|fitting|cabezal|header|manguera|\bhose|ducto|l[ií]nea'),
    ('rotativos', 'Ejes, rodetes y bujes', r'\beje\b|shaft|rodete|impulsor|impeller|\brotor|estator|stator|rodamiento|bearing|\bbuje|casquillo|bushing|acople|coupling'),
    ('cuerpos', 'Cuerpos, tanques y carcasas', r'cuerpo|carcasa|housing|casing|tanque|\btank|recipiente|vessel|\btapa|cover|filtro|caja|envolvente|enclosure|camisa|carcaza|tubos? del haz|placa'),
    ('soportes', 'Soportes y estructura', r'soporte|support|abrazadera|bracket|\bbase\b|bastidor|estructura|skid'),
]
RX_CAT = [(c[0], re.compile(c[2], re.I)) for c in CATEGORIAS]

def categoria_de(texto):
    for cid, rx in RX_CAT:
        if rx.search(texto or ''):
            return cid
    return 'otros'

# ---------------------------------------------------------------- familias de material (con sinónimos)
FAMILIAS = [
    ('ptfe', 'PTFE (teflón)', 'elastomero', ['teflón', 'teflon', 'ptfe', 'tfe', 'gylon'], r'ptfe|tefl[oó]n|gylon|c-?tfe|\btfe\b'),
    ('ffkm', 'FFKM (Kalrez)', 'elastomero', ['kalrez', 'ffkm', 'perfluoroelastómero'], r'kalrez|ffkm'),
    ('fkm', 'FKM (Viton)', 'elastomero', ['viton', 'vitón', 'fkm', 'fpm', 'caucho fluorado', 'fluoroelastómero'], r'\bfkm\b|\bfpm\b|vit[oó]n|caucho fluorado|fluoroelast'),
    ('epdm', 'EPDM', 'elastomero', ['epdm', 'epr', 'etileno propileno'], r'epdm|\bepr\b|etileno[- ]propileno|ethylene[- ]propylene'),
    ('nbr', 'NBR (nitrilo)', 'elastomero', ['nbr', 'nitrilo', 'buna', 'buna-n', 'perbunán', 'nitrile'], r'\bnbr\b|nitril|\bbuna|perbun|\bhnbr'),
    ('cr', 'Neopreno (CR)', 'elastomero', ['neopreno', 'cloropreno', 'cr'], r'neopren|cloropren|chloropren'),
    ('silicona', 'Silicona', 'elastomero', ['silicona', 'silicone', 'vmq'], r'silicon|\bvmq\b'),
    ('pur', 'Poliuretano', 'elastomero', ['poliuretano', 'pu', 'tpu', 'urethane'], r'poliuret|polyureth|\btpu\b'),
    ('grafito', 'Grafito', 'elastomero', ['grafito', 'graphoil', 'graphite'], r'grafit|graphoil|graphite'),
    ('fibra', 'Fibra comprimida sin asbesto', 'elastomero', ['fibra', 'klingersil', 'non-asbestos'], r'sin asbesto|non-?asbestos|klinger|fibra (comprimida|aram)'),
    ('cpvc', 'CPVC', 'plastico', ['cpvc'], r'cpvc'),
    ('pvc', 'PVC', 'plastico', ['pvc', 'pvc-u', 'upvc'], r'(?<!c)pvc'),
    ('pp', 'PP (polipropileno)', 'plastico', ['pp', 'polipropileno', 'polypropylene'], r'\bpp\b|polipropil|polypropyl'),
    ('csm', 'Hypalon (CSM)', 'elastomero', ['hypalon', 'csm', 'polietileno clorosulfonado'], r'hypalon|\bcsm\b|clorosulfon|chlorosulfon'),
    ('pe', 'PE / HDPE', 'plastico', ['pe', 'hdpe', 'pead', 'polietileno', 'uhmw'], r'hdpe|pe-?hd|\bpead|polietil|polyethyl|uhmw|\bpe\b'),
    ('pvdf', 'PVDF', 'plastico', ['pvdf', 'kynar'], r'pvdf|kynar'),
    ('prfv', 'PRFV (fibra de vidrio)', 'plastico', ['prfv', 'frp', 'grp', 'fibra de vidrio', 'derakane'], r'prfv|\bfrp\b|\bgrp\b|fibra de vidrio|fiberglass|derakane'),
    ('pa', 'Nylon (PA)', 'plastico', ['nylon', 'nailon', 'poliamida', 'pa', 'pa6'], r'nylon|nail[oó]n|poliamid|polyamid|\bpa ?6|\bpa ?12|\bpa\b'),
    ('pom', 'POM (acetal)', 'plastico', ['pom', 'acetal', 'delrin'], r'\bpom\b|acetal|delrin'),
    ('peek', 'PEEK', 'plastico', ['peek'], r'peek'),
    ('pc', 'Policarbonato', 'plastico', ['policarbonato', 'pc'], r'policarbon|polycarbon|\bpc\b'),
    ('ss316', 'Inox 316 / 316L', 'metal', ['316', '316l', 'inox 316', 'cf8m', '1.4404'], r'\b316|1\.440[14]|1\.4571|cf8m|cf3m'),
    ('ss304', 'Inox 304 / 304L', 'metal', ['304', '304l', 'inox 304', 'cf8', '1.4301'], r'\b304|1\.430[17]|\bcf8\b|\bcf3\b|ss304'),
    ('duplex', 'Inox dúplex', 'metal', ['dúplex', 'duplex', '2205'], r'd[uú]plex|\b2205\b|1\.4462'),
    ('inox', 'Inox (grado no indicado)', 'metal', ['inox', 'inoxidable', 'stainless'], r'inox|stainless|acero inoxidable|\b41[06]\b|\b420\b|17-4'),
    ('fundicion-gris', 'Fundición gris', 'metal', ['fundición gris', 'hierro fundido', 'cast iron', 'gg25'], r'fundici[oó]n gris|gr[ae]y (cast )?iron|cast iron|hierro fundido|\bgg ?-?2[05]|\ba126|\ba48\b|gjl'),
    ('fundicion-ductil', 'Fundición dúctil', 'metal', ['fundición dúctil', 'nodular', 'ductile iron', 'ggg40'], r'd[uú]ctil|ductile|nodular|\bggg|a536|gjs'),
    ('aleado', 'Acero aleado (pernos B7, L7)', 'metal', ['b7', 'a193', 'l7', 'a320', '2h', 'grado 8'], r'a193|\bb7\b|\bb16\b|a320|\bl7\b|a194|\b2h\b|grado 8|grade 8|8\.8|10\.9|42crmo'),
    ('acero-carbono', 'Acero al carbono', 'metal', ['acero al carbono', 'acero', 'carbon steel', 'a105', 'a106', 'a53', 'wcb', 'a36'], r'acero al carbono|carbon steel|a105|a106|\ba53\b|a216|\bwcb\b|\ba36\b|sa-?516|a516|a234|\bwpb\b|st ?37|s235|s275|a285|a515|\bacero\b|\bsteel\b'),
    ('galvanizado', 'Acero galvanizado', 'metal', ['galvanizado', 'galvanized', 'zinc'], r'galvaniz|\bzinc\b|\bzinc-coated'),
    ('cobre', 'Cobre, bronce y latón', 'metal', ['cobre', 'bronce', 'latón', 'copper', 'bronze', 'brass'], r'bronce|bronze|lat[oó]n|brass|\bcobre|copper|cuni|gunmetal'),
    ('aluminio', 'Aluminio', 'metal', ['aluminio', 'aluminum'], r'alumin'),
    ('niquel', 'Aleaciones de níquel', 'metal', ['hastelloy', 'monel', 'inconel', 'níquel'], r'hastelloy|monel|inconel|n[ií]quel|nickel'),
    ('titanio', 'Titanio', 'metal', ['titanio'], r'titan'),
    ('sic', 'Carburo de silicio', 'ceramico', ['carburo de silicio', 'sic'], r'carburo de silicio|silicon carbide|\bsic\b'),
    ('ceramica', 'Cerámica', 'ceramico', ['cerámica', 'alúmina'], r'cer[aá]mic|al[uú]mina'),
]
RX_FAM = [(f[0], re.compile(f[4], re.I)) for f in FAMILIAS]

def familias_de(texto):
    t = texto or ''
    out = [fid for fid, rx in RX_FAM if rx.search(t)]
    if 'csm' in out and 'pe' in out: out.remove('pe')
    if 'inox' in out and ({'ss304', 'ss316', 'duplex'} & set(out)): out.remove('inox')
    if 'galvanizado' in out and 'acero-carbono' in out: out.remove('acero-carbono')
    if 'acero-carbono' in out and ({'inox', 'ss304', 'ss316', 'duplex', 'aleado'} & set(out)) and not re.search(r'acero al carbono|carbon steel|a105|a106|a53|wcb|a36|516', t, re.I):
        out.remove('acero-carbono')
    return out

# ---------------------------------------------------------------- lectura de la calificación
NO = re.compile(r'^d\b|^nr\b|\bnr \(|no usar|no apto|no recomend|not recommended|prohib|evitar|no permit|no utiliz|no puede|no compatible|incompatib|no resiste|no soportado|no aprobado|insuficientemente|da[ñn]a |destruye|no se permite|not? suitable|do not use', re.I)
CUIDADO = re.compile(r'^c\b|precauci|caution|consultar|verificar|comprobar|limitad|solo |intermitente|riesgo|alternativa|considerar|puede (dañar|requerir|decolor)|acelera el envejecimiento|susceptible', re.I)
SI = re.compile(r'^a\b|^b$|^b \(?resist|\bapto\b|compatible|recomendad|resistente|resiste|indicado|aceptad|admitid|admisible|aplicable|soportado|conforme|excelente|cumple|preferid|universal|especificado|material indicado|alta resistencia|muy resistente|estanco|suitable|recommended', re.I)

# Revisión manual de la lectura automática (id del registro → veredicto; None = no es compatibilidad
# material-fluido sino un procedimiento o un requisito general).
REVISADO = {
    '66624cc9d2': None,   # "Prohibido mezclar hasta que el agua esté aclimatada": procedimiento, no material
    'b6bdd6978c': None,   # "Deben ser compatibles con pH...": requisito general del CIP
    '8314525a36': None,   # cerámica del QGO20: prohibido limpiarla con aire comprimido (procedimiento)
    '231acc3bdc': 'si',   # EPDM: "recomendado para agua potable; no apto para áreas peligrosas" (lo no apto es el área Ex)
}

def veredicto(calif):
    c = (calif or '').strip()
    if NO.search(c): return 'no'
    if CUIDADO.search(c): return 'cuidado'
    if SI.search(c): return 'si'
    return None  # límites, rangos y notas: informativos

ALERTA = re.compile(r'prohib|no usar|no debe|never|must not|do not|no se permite|solo original|obligatori|sí o sí|siempre|único|unico|exclusiv', re.I)

# proceso principal de cada sistema (solo para condiciones cuyo parámetro no nombra el fluido)
SISTEMA_PROC = {'caldera-6': ['vapor'], 'caldera-5': ['vapor'], 'caldera-900': ['vapor'], 'mycom-n160': ['amoniaco'], 'mypro': ['amoniaco'],
                'haffmans': ['co2'], 'torre-co2': ['co2'], 'ir-e110n': ['aire'], 'fs-curtis': ['aire'], 'secador-ir': ['aire'],
                'desmineralizador': ['agua'], 'terciario': ['agua'], 'ptar': ['agua-residual']}

# Sistemas que pertenecen a cada proceso. Un material instalado solo cuenta para un proceso si su
# equipo es de ese proceso (p. ej., una solenoide de aire de la Caldera 6 no es "aire comprimido").
PROC_SISTEMAS = {
    'vapor': {'caldera-6', 'caldera-5', 'caldera-900'},
    'combustibles': {'caldera-6', 'caldera-5', 'caldera-900'},
    'biogas': {'caldera-5', 'ptar'},
    'amoniaco': {'mycom-n160', 'mypro', 'haffmans'},
    'co2': {'haffmans', 'torre-co2', 'mycom-n160'},
    'aire': {'ir-e110n', 'fs-curtis', 'secador-ir'},
    'aceites': {'ir-e110n', 'fs-curtis', 'mycom-n160', 'haffmans', 'secador-ir'},
    'soda': {'desmineralizador', 'terciario', 'ptar'},
    'acidos': {'desmineralizador', 'terciario', 'ptar'},
    'cloro': {'desmineralizador', 'terciario', 'ptar'},
    'agua-residual': {'ptar', 'terciario'},
    'agua': {'desmineralizador', 'terciario'},
}

def main():
    T = {t: carga(t) for t in ['materiales', 'compatibilidad', 'condiciones', 'reglas_homologacion', 'seguridad', 'repuestos']}
    P = {p[0]: {'id': p[0], 'nombre': p[1], 'area': p[2], 'descripcion': p[3],
                'componentes': collections.defaultdict(lambda: collections.defaultdict(list)),
                'compat': [], 'alertas': [], 'condiciones': [], 'notas': []} for p in PROCESOS}

    # 1) materiales instalados: proceso × componente × familia
    sin_fam = 0
    for r in T['materiales']:
        procs = [p for p in procesos_de(f"{r.get('fluido_servicio') or ''}") if r.get('sistema') in PROC_SISTEMAS[p]]
        if not procs: continue
        cat = categoria_de(r.get('componente'))
        fams = familias_de(f"{r.get('material') or ''} {r.get('norma_grado') or ''}") or ['otro']
        if fams == ['otro']: sin_fam += 1
        for p in procs:
            for f in fams:
                P[p]['componentes'][cat][f].append(r['id'])

    # 2) compatibilidad: material × fluido con lectura de la calificación
    for r in T['compatibilidad']:
        procs = procesos_de(f"{r.get('quimico_fluido') or ''} {r.get('concentracion_condicion') or ''}")
        if not procs: continue
        v = REVISADO[r['id']] if r['id'] in REVISADO else (r.get('lectura') if r.get('lectura') in ('si', 'cuidado', 'no') else veredicto(r.get('calificacion')))
        fams = familias_de(r.get('material'))
        for p in procs:
            if v and fams:
                for f in fams: P[p]['compat'].append({'f': f, 'v': v, 'id': r['id'], **({'x': 1} if r.get('fuente_tipo') == 'externa' else {})})
            else:
                P[p]['notas'].append(r['id'])

    # 3) reglas y seguridad que mencionan el proceso
    for t in ['reglas_homologacion', 'seguridad']:
        for r in T[t]:
            texto = ' '.join(str(r.get(k) or '') for k in ('regla', 'riesgo_o_requisito', 'detalle', 'equipo_o_fabricante', 'proceso'))
            # una referencia externa se ubica solo por el proceso que declara (o el químico de la ficha), no por su texto
            procs = procesos_de(r.get('proceso') or r.get('equipo') or '') if r.get('fuente_tipo') in ('externa', 'sharepoint') else procesos_de(texto)
            fuerte = r.get('fuente_tipo') in ('externa', 'sharepoint') or r.get('tipo') in ('solo original', 'modificacion prohibida') or ALERTA.search(texto)
            for p in procs:
                if fuerte: P[p]['alertas'].append({'t': t, 'id': r['id'], 'fams': familias_de(texto), **({'x': 1} if r.get('fuente_tipo') == 'externa' else {})})

    # 4) condiciones de presión y temperatura del proceso
    for r in T['condiciones']:
        texto = f"{r.get('parametro') or ''} {r.get('equipo') or ''}"
        if not re.search(r'presi|pressure|temperat', r.get('parametro') or '', re.I): continue
        if re.search(r'ambiente|ambient|sitio|altura|almacen|storage|transporte|\bsensor|electr[oó]nic|display|pantalla|motor', r.get('parametro') or '', re.I):
            continue
        directo = procesos_de(r.get('parametro'))
        # el valor también dice de qué fluido se trata ("Tipo de agua: Agua residual …")
        por_valor = procesos_de(str(r.get('valor') or ''))
        if por_valor and not directo: directo = por_valor
        procs = [p for p in (directo or SISTEMA_PROC.get(r.get('sistema'), [])) if r.get('sistema') in PROC_SISTEMAS[p]]
        if 'agua-residual' in por_valor and 'agua' in procs: procs.remove('agua')
        clave = bool(re.search(r'dise[ñn]o|design|m[aá]x|trabajo|operaci|working', r.get('parametro') or '', re.I))
        for p in procs:
            P[p]['condiciones'].append({'id': r['id'], 'k': clave, 'f': bool(directo)})

    # 5) brechas: proceso × familias habituales sin ningún dato
    HABITUALES = ['epdm', 'nbr', 'fkm', 'ptfe', 'cr', 'silicona', 'grafito', 'fibra', 'acero-carbono', 'ss304', 'ss316', 'fundicion-gris', 'fundicion-ductil', 'cobre', 'aluminio', 'pvc', 'cpvc', 'pp', 'pe', 'pvdf', 'prfv']
    nombre = {f[0]: f[1] for f in FAMILIAS}
    brechas = []
    for p in P.values():
        usados = {f for cat in p['componentes'].values() for f in cat}
        con_veredicto = {c['f'] for c in p['compat']}
        for f in HABITUALES:
            estado = 'compatibilidad' if f in con_veredicto else ('solo uso en planta' if f in usados else 'sin dato')
            if estado != 'compatibilidad':
                brechas.append({'proceso': p['id'], 'familia': f, 'estado': estado})

    salida = {
        'nota': 'Índice derivado por herramientas/procesos.py. No contiene datos propios: cada elemento apunta a un registro verificado.',
        'procesos': [{**p, 'componentes': {c: dict(v) for c, v in p['componentes'].items()}} for p in P.values()],
        'categorias': [{'id': c[0], 'nombre': c[1]} for c in CATEGORIAS] + [{'id': 'otros', 'nombre': 'Otros componentes'}],
        'familias': [{'id': f[0], 'nombre': f[1], 'tipo': f[2], 'sinonimos': f[3]} for f in FAMILIAS] + [{'id': 'otro', 'nombre': 'Otro material', 'tipo': 'otro', 'sinonimos': []}],
        'brechas': brechas,
    }
    json.dump(salida, open(D('procesos'), 'w', encoding='utf-8'), ensure_ascii=False, separators=(',', ':'))
    for p in salida['procesos']:
        n = sum(len(x) for c in p['componentes'].values() for x in c.values())
        print(f"{p['id']:14s} materiales {n:4d}  compat {len(p['compat']):3d}  alertas {len(p['alertas']):3d}  condiciones {len(p['condiciones']):3d}  notas {len(p['notas']):3d}")
    print('materiales sin familia reconocida:', sin_fam, '| brechas:', len(brechas))

if __name__ == '__main__':
    main()
