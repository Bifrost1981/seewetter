#!/usr/bin/env python3
"""Testlauf der Seewetter-App vor jeder Veröffentlichung.

  python3 tests/pruefen.py            alle Reviere, Kunstdaten (kein Abruf bei Open-Meteo)
  python3 tests/pruefen.py nordsee    nur ein Revier
  python3 tests/pruefen.py --bilder   zusätzlich Bildschirmfotos nach tests/out/

Braucht: pip install playwright && playwright install chromium

Die Wetterdaten werden künstlich erzeugt (ein Tief zieht von West nach Ost durch, dazu Seegang
und Ensemble). So lässt sich jedes Revier laden, ohne das Abruflimit von Open-Meteo zu belasten,
und die Hinweise von Flaute bis Sturm kommen alle vor. Geprüft wird die Darstellung, nicht die
Vorhersagegüte – die misst die Winterbeobachtung an Bojen.

Geprüft wird je Revier:
  - keine JavaScript-Fehler
  - Hinweiskasten, Karte der Großwetterlage, eine Zeile je Teilgebiet
  - Karte: keine Landfläche mit einer Kante quer über das Bild (Fehler vom 27.12.2026)
  - Hinweise nur aus dem festen Wortlaut (HZ), kein „Starkwind“ neben „Sturm erwartet“ im selben Gebiet
  - Aufklappen eines Teilgebiets, Modellvergleich, Infoblatt, Textkopie
Einmal für ein Revier: Neuladen-Sperre, Abruflimit mit Selbstversuch, ohne Netz, Datensparmodus,
zweiter Versuch je Quelle, Druckfeld aus dem Zwischenspeicher.
"""
import json, math, os, subprocess, sys, time, urllib.parse, urllib.request, datetime

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
OUT = os.path.join(ROOT, 'tests', 'out')
PORT = 8799
LAND_URL = 'https://cdn.jsdelivr.net/npm/world-atlas@2/land-50m.json'
LAND_FILE = os.path.join(OUT, 'land-50m.json')
tropfen = False
modus_ohne_hoehe = False   # True: Höhenwind fehlt (dann nur Stufe 1)
STAERKE = 1.0   # Faktor auf den Wind; wird je Durchgang gesetzt


def tropf(la, lo, la0, lo0): return ((la - la0 + 1) ** 2 + ((lo - lo0 - 1) * 0.75) ** 2) / 14


def kunst(url):
    """Antwort im Format von Open-Meteo für eine beliebige Abfrage der App."""
    u = urllib.parse.urlparse(url); q = urllib.parse.parse_qs(u.query)
    lats = [float(x) for x in q['latitude'][0].split(',')]; lons = [float(x) for x in q['longitude'][0].split(',')]
    var = q['hourly'][0].split(','); days = int(q.get('forecast_days', ['3'])[0]); model = q.get('models', [''])[0]
    t0 = datetime.datetime.now(datetime.timezone.utc).replace(minute=0, second=0, microsecond=0, hour=0)
    n = days * 24; times = [(t0 + datetime.timedelta(hours=i)).strftime('%Y-%m-%dT%H:00') for i in range(n)]
    seed = sum(ord(c) for c in model) % 7

    def druck(la, lo, i):   # Tief zieht mit 0,5°/h nach Osten, Hoch im Südwesten
        cx = lo0 - 25 + 0.5 * i; cy = la0 + 8
        d2 = ((lo - cx) * math.cos(math.radians(la))) ** 2 + (la - cy) ** 2
        h2 = ((lo - (lo0 - 20)) * 0.7) ** 2 + (la - (la0 - 14)) ** 2
        return round(1014 - 34 * math.exp(-d2 / 160) + 18 * math.exp(-h2 / 300), 1)
    la0 = sum(lats) / len(lats); lo0 = sum(lons) / len(lons)
    if 'pressure_msl' in var and len(lats) > 40:   # Druckgitter: Mittelpunkt aus dem Gitter schätzen
        la0 = (min(lats) + max(lats)) / 2 - 1; lo0 = (min(lons) + max(lons)) / 2 + 4
    out = []
    for k, (la, lo) in enumerate(zip(lats, lons)):
        H = {'time': times}
        base = [(6 + 22 * math.exp(-((i - 30 - 3 * k) / 14) ** 2) + 2 * math.sin(i / 5 + k)) * STAERKE * (1 + 0.04 * (seed - 3)) for i in range(n)]
        dirn = [(200 + 3.2 * i + 10 * k) % 360 if i < 36 else (315 + 0.4 * i) % 360 for i in range(n)]
        for v in var:
            if v == 'wind_speed_10m': H[v] = [round(x, 1) for x in base]
            elif v == 'wind_direction_10m': H[v] = [round(x) for x in dirn]
            elif v == 'wind_gusts_10m': H[v] = [round(x * 1.38, 1) for x in base]
            elif v == 'pressure_msl': H[v] = [druck(la, lo, i) for i in range(n)]
            # Gewitterfälle: Gebiet 0 labil, Regen nur im ersten Modell, kräftiger Höhenwind (Stufe 2); Gebiet 1 labil mit Regen, schwacher Höhenwind (Stufe 1); Gebiet 2 labil, aber trocken (kein Hinweis)
            elif v == 'precipitation': H[v] = [0.6 if ((k == 0 and model == 'ecmwf_ifs') or k == 1) and 40 <= i <= 42 else 0.0 for i in range(n)]
            elif v == 'visibility': H[v] = [600 if (k == 1 and 8 <= i <= 14) else 20000 for i in range(n)]
            elif v == 'cape': H[v] = [900 if (k <= 2 and 40 <= i <= 44) else 50 for i in range(n)]
            elif v == 'wind_speed_500hPa': H[v] = [None] * n if modus_ohne_hoehe else [base[i] + (60 if k == 0 else 10) for i in range(n)]
            elif v == 'wind_direction_500hPa': H[v] = [round(x) for x in dirn]
            # Gebiet 3: Kreuzsee (Windsee 1,8 m und Dünung 1,6 m, 60° auseinander)
            elif k == 3 and v == 'wind_wave_height': H[v] = [1.8 if 30 <= i <= 47 else 0.2 for i in range(n)]
            elif k == 3 and v == 'swell_wave_height': H[v] = [1.6] * n
            elif k == 3 and v == 'swell_wave_direction': H[v] = [round((d + 75) % 360) for d in dirn]
            # Höhenkarte: Gefälle nach Norden, mit tropfen=True ein kaltes Höhentief südöstlich der Mitte
            elif v == 'geopotential_height_500hPa': H[v] = [round(5750 - 9 * (la - la0) - (150 * math.exp(-tropf(la, lo, la0, lo0)) if tropfen else 0))] * n
            elif v == 'temperature_500hPa': H[v] = [round(-16 - 0.4 * (la - la0) - (7 * math.exp(-tropf(la, lo, la0, lo0)) if tropfen else 0), 1)] * n
            elif v in ('wave_height', 'wind_wave_height'): H[v] = [round(0.3 + (x / 11) ** 2 * (0.7 if v[0:4] == 'wind' else 1), 2) for x in base]
            elif v == 'swell_wave_height': H[v] = [round(0.8 + 0.3 * math.sin(i / 20), 2) for i in range(n)]
            elif v.endswith('direction'): H[v] = [round((d + 15) % 360) for d in dirn]
            elif v == 'wave_peak_period': H[v] = [round(6 + x / 6, 1) for x in base] if model == 'ecmwf_wam' else [None] * n
            elif v.endswith('period'): H[v] = [round((11 if 'swell' in v else 4) + x / 9, 1) for x in base]
            elif v == 'ocean_current_velocity': H[v] = [round(0.6 + 0.4 * math.sin(i / 6.2), 2) for i in range(n)]
            elif v == 'sea_surface_temperature': H[v] = [12.5] * n
            elif v == 'sea_level_height_msl': H[v] = [round(0.9 * math.sin(i / 1.98), 2) for i in range(n)]
            else: H[v] = [None] * n
        if 'ensemble' in u.netloc:
            for m in range(1, 51): H['wind_speed_10m_member%02d' % m] = [round(x * (0.8 + 0.008 * m + 0.004 * i / 24 * (m - 25)), 1) for i, x in enumerate(base)]
        units = {v: ('kn' if 'wind_speed' in v or 'gust' in v else 'km/h' if 'velocity' in v else '') for v in var}
        out.append({'latitude': la, 'longitude': lo, 'elevation': 0, 'utc_offset_seconds': 0, 'timezone': 'GMT', 'timezone_abbreviation': 'GMT', 'hourly_units': units, 'hourly': H})
    return json.dumps(out if len(out) > 1 else out[0])


def messwerte():
    jetzt = datetime.datetime.now(datetime.timezone.utc).strftime('%Y-%m-%dT%H:%MZ')
    return json.dumps({'stand': jetzt, 'stationen': [
        {'id': 'T1', 'name': 'Testboje (Kunstdaten)', 'lat': 54.2, 'lon': 7.5, 'klasse': 'A', 'art': 'boje', 'zeit': jetzt, 'ws': 17, 'wd': 240, 'wg': 24, 'hs': 1.4, 'tp': 6},
        {'id': 'T2', 'name': 'Testflughafen', 'lat': 28.95, 'lon': -13.6, 'klasse': 'C', 'art': 'metar', 'zeit': jetzt, 'ws': 9, 'wd': 30, 'wg': None, 'hs': None, 'tp': None}]})


def main():
    global STAERKE
    from playwright.sync_api import sync_playwright
    args = [a for a in sys.argv[1:] if not a.startswith('--')]; bilder = '--bilder' in sys.argv
    os.makedirs(OUT, exist_ok=True)
    if not os.path.exists(LAND_FILE):
        open(LAND_FILE, 'wb').write(urllib.request.urlopen(LAND_URL, timeout=60).read())
    land = open(LAND_FILE, 'rb').read()
    srv = subprocess.Popen([sys.executable, '-m', 'http.server', str(PORT), '--bind', '127.0.0.1'], cwd=ROOT, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    time.sleep(1); fehler = []; modus = {'m': 'ok', 'n': 0, 'erst': set(), 'druck': 0}
    J = {'content-type': 'application/json', 'access-control-allow-origin': '*'}

    def om(route):
        url = route.request.url; modus['n'] += 1
        if 'pressure_msl%2Cwind_speed_10m' in url and 'ecmwf_ifs025' in url: modus['druck'] += 1
        if modus['m'] == 'limit': return route.fulfill(status=429, body='{"error":true,"reason":"Minutely API request limit exceeded. Please try again in one minute."}', headers=J)
        if modus['m'] == 'aus': return route.abort()
        if modus['m'] == 'voll' and url not in modus['erst']: modus['erst'].add(url); return route.fulfill(status=429, body='{"error":true,"reason":"Too many concurrent requests"}', headers=J)
        if modus['m'] == 'hoehe' and '500hPa' in url: return route.fulfill(status=400, body='{"error":true,"reason":"Invalid variable"}', headers=J)
        if modus['m'] == 'wackel' and url not in modus['erst']: modus['erst'].add(url); return route.abort()
        route.fulfill(status=200, body=kunst(url), headers=J)

    def pruefe(pg, rid, errs, tag):
        def bad(msg): fehler.append(f'{rid} ({tag}): {msg}')
        r = pg.evaluate("""()=>{ const o={}; const R=DATA&&DATA.region; if(!R) return {kein:true};
          o.subs=R.subs.length; o.zeilen=document.querySelectorAll('.subc .sh').length;
          o.karte=!!document.querySelector('#synMap svg'); const lp=document.querySelector('#synMap path[fill="#f2eee4"]');
          o.land=!!lp; o.quer=0; const SV=document.querySelector('#synMap svg'); const W=SV?SV.viewBox.baseVal.width:0, HH=SV?SV.viewBox.baseVal.height:0; // Kanten am Zuschnittsrand liegen außerhalb des Bilds
          if(lp){ lp.getAttribute('d').split('M').filter(Boolean).forEach(r=>{ const pts=r.replace('Z','').split('L').map(s=>s.trim().split(' ').map(Number)); for(let i=1;i<pts.length;i++){ if(Math.abs(pts[i][0]-pts[i-1][0])>0.6*W&&pts[i][1]>2&&pts[i-1][1]>2&&pts[i][1]<HH-2&&pts[i-1][1]<HH-2) o.quer++; } }); }
          o.hz=[...document.querySelectorAll('.warnbox .wk')].map(e=>e.textContent.replace(/^\\S+\\s/,''));
          o.fremd=o.hz.filter(x=>!HZ_ORD.includes(x));
          o.gruppen=[...document.querySelectorAll('.warnbox .w')].map(w=>[w.querySelector('.wk').textContent.replace(/^\\S+\\s/,''),[...w.querySelectorAll('.wl')].map(l=>l.textContent)]);
          o.hoehe=document.documentElement.scrollHeight; o.banner=[...document.querySelectorAll('.banner')].map(b=>b.textContent.slice(0,80));
          return o; }""")
        if r.get('kein'): return bad('kein Bericht')
        if errs: bad('Seitenfehler ' + errs[0][:120])
        if r['zeilen'] != r['subs']: bad(f"{r['zeilen']} Zeilen für {r['subs']} Teilgebiete")
        if not r['karte']: bad('Karte fehlt')
        if not r['land']: bad('Landflächen fehlen')
        if r['quer']: bad(f"{r['quer']} Kanten quer über die Karte")
        if r['fremd']: bad('Hinweis außerhalb des festen Wortlauts: ' + str(r['fremd']))
        # dasselbe Gebiet zur selben Zeit nicht unter „Sturm erwartet“ und „Starkwind …“
        g = dict(r['gruppen']); st = g.get('Sturm (ab Bft 8) erwartet', [])
        for k in ('Starkwind (Bft 6–7) erwartet', 'Starkwind (Bft 6–7) möglich', 'Sturm (ab Bft 8) möglich'):
            for zeile in g.get(k, []):
                zeit, gebiete = zeile.split(':', 1)
                for s in st:
                    z2, g2 = s.split(':', 1)
                    doppelt = set(x.strip() for x in gebiete.split(',')) & set(x.strip() for x in g2.split(','))
                    if z2 == zeit and doppelt and 'ganzen Revier' not in gebiete: bad(f'{k} neben Sturm erwartet: {doppelt}')
        return r

    try:
        with sync_playwright() as p:
            b = p.chromium.launch(); ctx = b.new_context(viewport={'width': 390, 'height': 844}, device_scale_factor=2)
            ctx.route('**/*open-meteo.com/**', om)
            ctx.route('**/raw.githubusercontent.com/**', lambda r: r.fulfill(status=200, body=messwerte(), headers=J))
            ctx.route('**/cdn.jsdelivr.net/npm/world-atlas**', lambda r: r.fulfill(status=200, body=land, headers=J))
            pg = ctx.new_page(); errs = []; pg.on('pageerror', lambda e: errs.append(str(e)))
            pg.goto(f'http://127.0.0.1:{PORT}/'); pg.wait_for_timeout(800)
            ids = pg.evaluate("REGIONS.map(r=>r.id)")
            if args: ids = [i for i in ids if i in args]
            print(f'{len(ids)} Reviere, Version', pg.evaluate("APP_VERSION"))
            for n, rid in enumerate(ids):
                STAERKE = [1.0, 1.9, 0.5][n % 3]; del errs[:]
                pg.evaluate(f"localStorage.clear(); load(REGIONS.find(r=>r.id==='{rid}'),true)")
                pg.wait_for_function("document.querySelector('#synMap svg path[fill=\"#f2eee4\"]')||document.querySelector('#out h2')&&!document.querySelector('.loading')", timeout=20000)
                pg.wait_for_timeout(700)
                r = pruefe(pg, rid, list(errs), f'Wind x{STAERKE}')
                if r: print(f"  {rid:12s} x{STAERKE}: {r['subs']:2d} Teilgebiete, Höhe {r['hoehe']:5d}, Hinweise: {'; '.join(r['hz']) or '–'}")
                # Aufklappen, Details, Infoblatt, Textkopie
                del errs[:]
                ok = pg.evaluate("""()=>{ subAuf(0,true); const a=document.querySelector('#sub-0 .sb').style.display==='block';
                    document.querySelector('#sub-0 [data-det]').click(); const d=document.querySelector('#det-0').innerHTML.length>500;
                    document.querySelector('#bInfo').click(); const i=document.querySelector('#shInfo').classList.contains('on')&&document.querySelector('#infoBd').textContent.includes('Verwendete Modelle'); closeSheets();
                    return [a,d,i]; }""")
                if not all(ok) or errs: fehler.append(f'{rid}: Aufklappen/Details/Infoblatt {ok} {errs[:1]}')
                if bilder:
                    pg.evaluate("subAuf(0); OPEN.clear(); render()"); pg.wait_for_timeout(500)
                    pg.screenshot(path=os.path.join(OUT, f'{rid}.png'), full_page=True)
            # ---- Gewitterstufen (v3.1) ----
            global modus_ohne_hoehe
            g3 = pg.evaluate("REGIONS.filter(r=>r.subs.length>2).map(r=>r.id)")[0]
            for ohne, soll in ((False, [2, 1, 0]), (True, [1, 1, 0])):
                modus_ohne_hoehe = ohne; STAERKE = 1.0
                pg.evaluate(f"localStorage.clear(); load(REGIONS.find(r=>r.id==='{g3}'),true)"); pg.wait_for_timeout(3500)
                ist = pg.evaluate("DATA.subs.slice(0,3).map(D=>Math.max(...consensus(D).gew))")
                if ist != soll: fehler.append(f'Gewitterstufen ohne Höhenwind={ohne}: {ist} statt {soll}')
                text = pg.locator('.warnbox').inner_text()
                if ('Gewitter mit starken Böen' in text) == ohne or '40 kn' not in text: fehler.append(f'Gewitterhinweis im Kasten fehlt oder falsch (ohne Höhenwind={ohne})')
                print('Gewitterstufen', 'ohne' if ohne else 'mit', 'Höhenwind:', ist)
                if bilder: pg.locator('.warnbox').screenshot(path=os.path.join(OUT, f'gewitter-{int(ohne)}.png'))
            modus_ohne_hoehe = False; modus.update(m='hoehe')   # Höhenwind abgelehnt: ICON und GFS müssen trotzdem da sein
            pg.evaluate(f"localStorage.clear(); load(REGIONS.find(r=>r.id==='{g3}'),true)"); pg.wait_for_timeout(6000)
            if not pg.evaluate("DATA.fehl===0&&!!DATA.subs[0].wind.dwd_icon_seamless&&!!DATA.subs[0].wind.ncep_gfs_seamless"): fehler.append('Höhenwind abgelehnt: ICON oder GFS fehlt')
            modus.update(m='ok')
            # ---- Kaltlufttropfen und Kreuzsee (v3.2) ----
            global tropfen
            g4 = pg.evaluate("REGIONS.filter(r=>r.subs.length>3&&r.id!=='passat').map(r=>r.id)")[0]
            for an in (True, False):
                tropfen = an; STAERKE = 0.5
                pg.evaluate(f"localStorage.clear(); load(REGIONS.find(r=>r.id==='{g4}'),true)"); pg.wait_for_timeout(3500)
                e = pg.evaluate("({k:SYN.snaps[0].klt.length, t:SYN.klt?SYN.klt.text:'', m:[...document.querySelectorAll('#synMap svg text')].some(x=>x.textContent==='K'), z:DATA.subs.slice(0,5).map(D=>consensus(D).kreuz.filter(x=>x).length), zeile:kreuzZeile(DATA.subs[3],consensus(DATA.subs[3]))})")
                text = pg.locator('.warnbox').inner_text()
                if bool(e['k']) != an or bool(e['t']) != an or e['m'] != an or ('Kaltlufttropfen in der Nähe' in text) != an: fehler.append(f'Kaltlufttropfen {an}: {e}')
                if not e['z'][3] or any(e['z'][:3]) or 'Kreuzsee (ab 2 m)' not in text: fehler.append(f'Kreuzsee: {e}')
                print('Kaltlufttropfen', an, e)
                if bilder: pg.screenshot(path=os.path.join(OUT, f'klt-{int(an)}.png'), full_page=True)
            tropfen = False
            # ---- Abläufe, einmal ----
            rid = ids[0]; STAERKE = 1.0; lade = lambda force: pg.evaluate(f"load(REGIONS.find(r=>r.id==='{rid}'),{force})")
            ban = lambda: ' | '.join(pg.locator('.banner').all_inner_texts())
            pg.evaluate("localStorage.clear()"); modus.update(m='wackel', n=0, erst=set()); lade('true'); pg.wait_for_timeout(6000)
            if pg.evaluate("DATA.fehl") != 0: fehler.append('zweiter Versuch je Quelle: es fehlen Quellen')
            pg.evaluate("localStorage.clear()"); modus.update(m='voll', erst=set()); lade('true'); pg.wait_for_timeout(9000)
            if pg.evaluate("DATA.fehl") != 0 or not pg.evaluate("!!DATA.subs[0].wind.dwd_icon_seamless.ho.some(x=>x!=null)&&!!DATA.syn.snaps[0].z"): fehler.append('zu viele Abrufe gleichzeitig: Quelle oder Höhenwerte fehlen')
            modus.update(m='ok', n=0); pg.click('#bReload'); pg.wait_for_timeout(1500)
            if modus['n'] or 'vollständig' not in ban(): fehler.append(f"Neuladen-Sperre: {modus['n']} Abrufe, Banner „{ban()}“")
            modus.update(n=0, druck=0); lade('true'); pg.wait_for_timeout(3000)
            if modus['druck']: fehler.append('Druckfeld wurde trotz Zwischenspeicher neu geholt')
            if not pg.evaluate("!!document.querySelector('#synMap svg')"): fehler.append('Karte fehlt nach Abruf mit zwischengespeichertem Druckfeld')
            modus.update(m='limit'); lade('true'); pg.wait_for_timeout(2500)
            if 'Abruflimit' not in ban(): fehler.append(f'Abruflimit: Banner „{ban()}“')
            modus.update(m='aus'); ctx.set_offline(True); lade('true'); pg.wait_for_timeout(5000)
            if 'Keine Internetverbindung' not in ban(): fehler.append(f'ohne Netz: Banner „{ban()}“')
            ctx.set_offline(False); modus.update(m='ok')
            pg.evaluate("S.spar=1; saveS()"); lade('true'); pg.wait_for_timeout(3000)
            if not pg.evaluate("DATA.subs[0].times.length<=49&&!DATA.subs[0].ens"): fehler.append('Datensparmodus: mehr als 48 h oder Ensemble geladen')
            pg.evaluate("S.spar=0; saveS()")
            txt = pg.evaluate("(()=>{ let s=''; const o=navigator.clipboard; try{ Object.defineProperty(navigator,'clipboard',{value:{writeText:t=>{s=t;return Promise.resolve();}},configurable:true}); }catch(e){} document.querySelector('#bCopy').click(); return s; })()")
            if 'SEEWETTER' not in txt: fehler.append('Textkopie leer')
            print('Abläufe geprüft: zweiter Versuch, Neuladen-Sperre, Druckfeld-Zwischenspeicher, Abruflimit, ohne Netz, Sparmodus, Textkopie')
            b.close()
    finally:
        srv.terminate()
    print('\nERGEBNIS:', 'alles in Ordnung' if not fehler else f'{len(fehler)} Fehler')
    for f in fehler: print('  ✕', f)
    sys.exit(1 if fehler else 0)


if __name__ == '__main__':
    main()
