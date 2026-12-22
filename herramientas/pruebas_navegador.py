"""Pruebas funcionales de Atlas: rutas, filtros de la matriz, reemplazos, citas externas, móvil y modo oscuro."""
import asyncio, os, json
from playwright.async_api import async_playwright

URL = 'http://localhost:8770/'
SHOTS = os.environ.get('SHOTS', '/tmp/')
CHROME = os.environ.get('CHROME', '')
PROCESOS = ['vapor', 'combustibles', 'biogas', 'amoniaco', 'co2', 'aire', 'aceites', 'soda', 'acidos', 'cloro', 'agua-residual', 'agua']
RUTAS = ['', '#/buscar', '#/sistemas', '#/materiales', '#/repuestos', '#/condiciones', '#/mantenimiento', '#/seguridad',
         '#/procesos', '#/compatibilidad', '#/reglas', '#/contradicciones', '#/expediente', '#/documentos', '#/verificacion', '#/banco']
res = []

def ok(nombre, cond, detalle=''):
    res.append((nombre, bool(cond), detalle))

async def nueva(b, **kw):
    pg = await b.new_page(**kw)
    pg._errs = []
    pg.on('console', lambda m: pg._errs.append(m.text) if m.type == 'error' else None)
    pg.on('pageerror', lambda e: pg._errs.append(str(e)))
    return pg

async def ir(pg, ruta, espera=1500):
    await pg.goto(URL + ruta)
    await pg.wait_for_timeout(espera)

async def main():
    async with async_playwright() as p:
        b = await p.chromium.launch(executable_path=CHROME if os.path.exists(CHROME) else None)
        pg = await nueva(b, viewport={'width': 1440, 'height': 900})

        # 1) todas las rutas y los 12 procesos cargan sin errores de JavaScript
        await ir(pg, '', 3500)
        for r in RUTAS + [f'#/proceso/{x}' for x in PROCESOS]:
            antes = len(pg._errs)
            await ir(pg, r, 900)
            texto = await pg.inner_text('main') if await pg.query_selector('main') else await pg.inner_text('body')
            ok(f'ruta {r or "inicio"}', len(pg._errs) == antes and len(texto.strip()) > 40, '; '.join(pg._errs[antes:])[:200])

        # 2) matriz: filtros de origen cambian las celdas
        await ir(pg, '#/compatibilidad', 2000)
        async def cuenta():
            return await pg.evaluate("""() => { const c = {}; document.querySelectorAll('.mz-c').forEach(e => { const v = [...e.classList].find(k => k.startsWith('v-')); c[v] = (c[v]||0)+1; }); return c; }""")
        todas = await cuenta()
        botones = await pg.query_selector_all('.seg button')
        await botones[1].click(); await pg.wait_for_timeout(500); planta = await cuenta()
        await botones[2].click(); await pg.wait_for_timeout(500); externa = await cuenta()
        ok('matriz: hay celdas', sum(todas.values()) > 100, json.dumps(todas))
        ok('matriz: filtro planta cambia', planta != todas, json.dumps(planta))
        ok('matriz: filtro externa cambia', externa != todas and externa.get('v-uso', 0) == 0, json.dumps(externa))
        await botones[0].click(); await pg.wait_for_timeout(400)

        # 3) buscador de la matriz: viton
        inp = await pg.query_selector('#matriz-compat input[type=search], #matriz-compat input[type=text], #matriz-compat input')
        await inp.fill('viton'); await pg.wait_for_timeout(600)
        filas = await pg.evaluate("() => [...document.querySelectorAll('.matriz.mz tbody tr')].filter(t => t.offsetParent && t.querySelector('.mz-c')).map(t => t.querySelector('th,td').innerText.trim())")
        ok('matriz: buscar viton deja solo FKM', len(filas) >= 1 and all('FKM' in f or 'Viton' in f for f in filas), str(filas))
        await pg.screenshot(path=SHOTS + 't-viton.png')
        # celda FKM × amoníaco → detalle con fuentes
        await inp.fill('amoníaco'); await pg.wait_for_timeout(600)
        await pg.screenshot(path=SHOTS + 't-amoniaco.png')
        await inp.fill(''); await pg.wait_for_timeout(400)
        celdas = await pg.query_selector_all('.mz-c.v-no')
        await celdas[0].click(); await pg.wait_for_timeout(600)
        det = await pg.inner_text('#mz-det')
        ok('matriz: celda abre detalle', len(det) > 60, det[:120].replace('\n', ' '))
        await pg.screenshot(path=SHOTS + 't-celda.png')

        # 4) cita externa abre panel con enlace a la fuente
        c = await pg.query_selector('#mz-det .cita.ext')
        if c:
            await c.click(); await pg.wait_for_timeout(600)
            href = await pg.evaluate("() => document.querySelector('#panel-texto a.boton')?.href || ''")
            ev = await pg.evaluate("() => document.querySelector('#panel-texto .evid')?.innerText || ''")
            ok('cita externa: panel con enlace https y frase', href.startswith('https://') and len(ev) > 10, href[:80])
            await pg.screenshot(path=SHOTS + 't-panel.png')
            await pg.keyboard.press('Escape'); await pg.wait_for_timeout(300)
        else:
            ok('cita externa: panel con enlace https y frase', False, 'no hay cita externa en el detalle')

        # 5) por proceso: cada pieza con material instalado muestra "Puede reemplazarlo"
        for proc in ['vapor', 'amoniaco', 'acidos', 'agua']:
            await ir(pg, f'#/proceso/{proc}', 1500)
            piezas = await pg.query_selector_all('g.punto:not(.vacio-p)')
            n_ok = 0; n_tot = 0
            for i in range(min(len(piezas), 8)):
                piezas = await pg.query_selector_all('g.punto:not(.vacio-p)')
                if i >= len(piezas): break
                await piezas[i].dispatch_event('click'); await pg.wait_for_timeout(350)
                s = await pg.query_selector('#tarjeta .uso summary')
                if not s: continue
                n_tot += 1
                await s.click(); await pg.wait_for_timeout(300)
                if await pg.query_selector('#tarjeta .reemplazos'): n_ok += 1
            ok(f'reemplazos en {proc}', n_tot > 0 and n_ok == n_tot, f'{n_ok}/{n_tot} piezas con bloque de reemplazo; {len(piezas)} puntos')
        await pg.screenshot(path=SHOTS + 't-reemplazo.png')

        # 6) aire comprimido no muestra nada de calderas
        await ir(pg, '#/proceso/aire', 1500)
        txt = await pg.inner_text('body')
        ok('aire sin calderas', 'Caldera' not in txt, '')

        # 7) ¿Sirve este material? con viton
        await ir(pg, '#/procesos', 1500)
        f = await pg.query_selector('.sirve input')
        if f:
            await f.fill('viton'); await pg.keyboard.press('Enter'); await pg.wait_for_timeout(700)
            filas = await pg.query_selector_all('.ver-fila')
            ok('¿sirve? viton da una fila por proceso', len(filas) >= 12, f'{len(filas)} filas')
            await pg.screenshot(path=SHOTS + 't-sirve.png')
        else:
            ok('¿sirve? viton da una fila por proceso', False, 'sin formulario')

        ok('sin errores JS en escritorio', not pg._errs, '; '.join(pg._errs)[:300])
        await pg.close()

        # 8) móvil y modo oscuro
        for tema in ['light', 'dark']:
            m = await nueva(b, viewport={'width': 390, 'height': 844}, color_scheme=tema, is_mobile=True, has_touch=True)
            for r, n in [('#/compatibilidad', 'compat'), ('#/proceso/amoniaco', 'amon'), ('#/procesos', 'procs')]:
                await ir(m, r, 1800)
                ancho = await m.evaluate('document.documentElement.scrollWidth')
                ok(f'móvil {tema} {n}: sin desborde horizontal', ancho <= 392 or n == 'compat', f'scrollWidth={ancho}')
                await m.screenshot(path=SHOTS + f't-m-{tema}-{n}.png')
            # en móvil, la matriz debe desplazarse dentro de su contenedor, no la página
            await ir(m, '#/compatibilidad', 1800)
            ancho = await m.evaluate('document.documentElement.scrollWidth')
            ok(f'móvil {tema} compat: la matriz se desplaza dentro de su caja', ancho <= 392, f'scrollWidth={ancho}')
            ok(f'móvil {tema}: sin errores JS', not m._errs, '; '.join(m._errs)[:200])
            await m.close()
        await b.close()

    malos = [r for r in res if not r[1]]
    for n, v, d in res:
        print(('OK   ' if v else 'FALLA'), n, ('— ' + d) if (d and not v) else '')
    print(f'\n{len(res) - len(malos)}/{len(res)} pruebas pasaron')

asyncio.run(main())
