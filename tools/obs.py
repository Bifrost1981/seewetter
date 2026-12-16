#!/usr/bin/env python3
import warnings; warnings.filterwarnings("ignore")
"""Seewetter-Verifikation: Messungen einsammeln (stuendlich, UTC).
Quellen: NOAA NDBC (Bojen/Feuerschiffe), DWD Open Data (10-Minuten-Werte), METAR (aviationweather.gov),
Copernicus Marine In Situ TAC (Bojen, data-marineinsitu.ifremer.fr).
Wind in kn, auf 10 m Hoehe umgerechnet (logarithmisches Profil ueber See, z0 = 0,0002 m).
Aufruf: python3 obs.py [ausgabe.json] [stunden_zurueck=48]
"""
import json, os, sys, io, math, zipfile, datetime, urllib.request

HERE = os.path.dirname(os.path.abspath(__file__))
CFG = json.load(open(os.path.join(HERE, 'config.json')))
OUT = sys.argv[1] if len(sys.argv) > 1 else os.path.join(HERE, 'obs-%s.json' % datetime.datetime.utcnow().strftime('%Y-%m-%d'))
HOURS = int(sys.argv[2]) if len(sys.argv) > 2 else 48
NOW = datetime.datetime.utcnow().replace(minute=0, second=0, microsecond=0)
T_MIN = NOW - datetime.timedelta(hours=HOURS)
MS2KN = 1.943844
Z0 = 0.0002

def get(url, timeout=40):
    req = urllib.request.Request(url, headers={'User-Agent': 'seewetter-verifikation/1.0'})
    with urllib.request.urlopen(req, timeout=timeout) as r:
        return r.read()

def hkey(dt): return dt.strftime('%Y-%m-%dT%H')
def to10m(v, z):
    if v is None or not z or abs(z - 10) < 1: return v
    return v * math.log(10 / Z0) / math.log(z / Z0)

def nearest_hour(samples):
    """samples: list of (datetime, record). Pro voller Stunde den Wert mit kleinstem Abstand (<= 30 min)."""
    best = {}
    for dt, rec in samples:
        h = (dt + datetime.timedelta(minutes=30)).replace(minute=0, second=0, microsecond=0)
        d = abs((dt - h).total_seconds())
        if d > 1800 or h < T_MIN or h > NOW: continue
        k = hkey(h)
        if k not in best or d < best[k][0]: best[k] = (d, rec)
    return {k: v[1] for k, v in best.items()}

def ndbc(sid, st):
    txt = get('https://www.ndbc.noaa.gov/data/realtime2/%s.txt' % sid).decode('latin1').splitlines()
    head = txt[0].lstrip('#').split()
    samples = []
    for line in txt[2:]:
        f = line.split()
        if len(f) < len(head): continue
        d = dict(zip(head, f))
        dt = datetime.datetime(int(d['YY']), int(d['MM']), int(d['DD']), int(d['hh']), int(d['mm']))
        if dt < T_MIN - datetime.timedelta(hours=1): break
        num = lambda k: None if d.get(k, 'MM') == 'MM' else float(d[k])
        ws = num('WSPD'); gs = num('GST')
        rec = {'ws': None if ws is None else round(to10m(ws, st.get('z', 10)) * MS2KN, 1),
               'wd': num('WDIR'), 'wg': None if gs is None else round(to10m(gs, st.get('z', 10)) * MS2KN, 1),
               'hs': num('WVHT'), 'tp': num('DPD'), 'p': num('PRES')}
        samples.append((dt, rec))
    # Seegang wird oft nur zu anderen Minuten gemeldet: separat zuordnen
    hourly = nearest_hour([(dt, r) for dt, r in samples if r['ws'] is not None or r['p'] is not None])
    waves = nearest_hour([(dt, {'hs': r['hs'], 'tp': r['tp']}) for dt, r in samples if r['hs'] is not None])
    for k, w in waves.items():
        hourly.setdefault(k, {'ws': None, 'wd': None, 'wg': None, 'p': None})
        hourly[k].update(w)
    return hourly

def dwd(sid, z=None):
    base = 'https://opendata.dwd.de/climate_environment/CDC/observations_germany/climate/10_minutes/'
    rows_w, rows_x = {}, {}
    for kind, d, pre in (('wind', rows_w, '10minutenwerte_wind_'), ('extreme_wind', rows_x, '10minutenwerte_extrema_wind_')):
        for per in ('recent', 'now'):
            try:
                zf = zipfile.ZipFile(io.BytesIO(get('%s%s/%s/%s%s_%s.zip' % (base, kind, per, pre, sid, 'akt' if per == 'recent' else 'now'))))
            except Exception:
                continue
            for name in zf.namelist():
                for line in zf.read(name).decode('latin1').splitlines()[1:]:
                    f = [x.strip() for x in line.split(';')]
                    if len(f) < 5: continue
                    dt = datetime.datetime.strptime(f[1], '%Y%m%d%H%M')
                    if dt < T_MIN - datetime.timedelta(hours=1): continue
                    d[dt] = f
    out = {}
    h = T_MIN
    while h <= NOW:
        w = rows_w.get(h)
        rec = {'ws': None, 'wd': None, 'wg': None}
        if w:
            ff, dd = float(w[3]), float(w[4])
            if ff > -900: rec['ws'] = round(to10m(ff, z) * MS2KN, 1)
            if dd > -900: rec['wd'] = dd
        gx = [float(rows_x[h - datetime.timedelta(minutes=10 * i)][3]) for i in range(6) if (h - datetime.timedelta(minutes=10 * i)) in rows_x]
        gx = [g for g in gx if g > -900]
        if gx: rec['wg'] = round(to10m(max(gx), z) * MS2KN, 1)
        if rec['ws'] is not None: out[hkey(h)] = rec
        h += datetime.timedelta(hours=1)
    return out

def metar(ids):
    data = []
    import time
    for i in ids:  # einzeln abfragen: Sammelabfragen werden vom Server gekuerzt
        for versuch in range(3):  # 504/Timeout: bis zu 3 Versuche je Station, Fehler einer Station bricht nicht alle ab
            try:
                data += json.loads(get('https://aviationweather.gov/api/data/metar?ids=%s&hours=%d&format=json' % (i, HOURS + 2)) or b'[]'); break
            except Exception:
                time.sleep(5 * (versuch + 1))
    per = {}
    for m in data:
        dt = datetime.datetime.utcfromtimestamp(m['obsTime'])
        wd = m.get('wdir'); wd = None if wd in (None, 'VRB') else float(wd)
        rec = {'ws': m.get('wspd'), 'wd': wd, 'wg': m.get('wgst'), 'p': m.get('altim'), 'vis': m.get('visib'), 'raw': m.get('rawOb')}
        per.setdefault(m['icaoId'], []).append((dt, rec))
    return {k: nearest_hour(v) for k, v in per.items()}

import threading
NC_LOCK = threading.Lock()   # netCDF4/HDF5 ist nicht threadsicher: Herunterladen parallel, Lesen nacheinander
CMEMS = 'https://data-marineinsitu.ifremer.fr/glo_multiparameter_nrt/latest/%s/%s_%s.nc'
def cmems(st):
    """Copernicus Marine In Situ (NRT, Tagesdateien). Wind auf 10 m umgerechnet (Hoehe aus DEPH), nur QC 1/2."""
    import numpy as np, netCDF4, tempfile
    samples = []; got = 0
    d = T_MIN.date()
    while d <= NOW.date():
        ds = d.strftime('%Y%m%d')
        try: raw = get(CMEMS % (ds, st['file'], ds), timeout=60)
        except Exception: d += datetime.timedelta(days=1); continue
        got += 1
        with NC_LOCK, tempfile.NamedTemporaryFile(suffix='.nc') as tf:
            tf.write(raw); tf.flush()
            nc = netCDF4.Dataset(tf.name)
            tt = netCDF4.num2date(nc['TIME'][:], nc['TIME'].units, only_use_cftime_datetimes=False)
            deph = np.ma.filled(nc['DEPH'][:], np.nan) if 'DEPH' in nc.variables else None
            def col(name):
                """Werte je Zeit: erste Tiefenspalte mit gueltigem Wert und QC <= 2; dazu Hoehe."""
                if name not in nc.variables: return None
                v = nc[name][:]; q = nc[name + '_QC'][:] if name + '_QC' in nc.variables else None
                if v.ndim == 1: v = v[:, None]; q = q[:, None] if q is not None else None
                out = []
                for i in range(v.shape[0]):
                    val = None; z = None
                    for j in range(v.shape[1]):
                        x = v[i, j]
                        if np.ma.is_masked(x) or not np.isfinite(float(x)): continue
                        if q is not None:
                            qq = q[i, j]
                            if np.ma.is_masked(qq) or int(qq) not in (1, 2): continue
                        val = float(x)
                        if deph is not None:
                            dz = deph[i, j] if deph.ndim == 2 else deph[j]
                            z = -float(dz) if np.isfinite(dz) and dz < 0 else None
                        break
                    out.append((val, z))
                return out
            ws, wd, wg = col('WSPD'), col('WDIR'), col('GSPD')
            hs = col('VHM0') or col('VAVH'); tp = col('VTPK'); pr = col('ATMS')
            for i, t in enumerate(tt):
                t = datetime.datetime(t.year, t.month, t.day, t.hour, t.minute)
                rec = {}
                if ws and ws[i][0] is not None:
                    z = ws[i][1] or st.get('z')   # Hoehe aus DEPH, sonst aus config, sonst keine Umrechnung
                    rec['ws'] = round(to10m(ws[i][0], z) * MS2KN, 1)
                    if wd and wd[i][0] is not None: rec['wd'] = round(wd[i][0])
                    if wg and wg[i][0] is not None: rec['wg'] = round(to10m(wg[i][0], z) * MS2KN, 1)
                if hs and hs[i][0] is not None: rec['hs'] = round(hs[i][0], 2)
                if tp and tp[i][0] is not None: rec['tp'] = round(tp[i][0], 1)
                if pr and pr[i][0] is not None: rec['p'] = round(pr[i][0], 1)
                if rec: samples.append((t, rec))
            nc.close()
        d += datetime.timedelta(days=1)
    if not got: raise RuntimeError('keine Copernicus-Datei im Zeitfenster')
    # Wind und Seegang getrennt zur vollen Stunde zuordnen (unterschiedliche Messtakte)
    w = nearest_hour([(t, {k: r[k] for k in ('ws', 'wd', 'wg', 'p') if k in r}) for t, r in samples if 'ws' in r])
    s2 = nearest_hour([(t, {k: r[k] for k in ('hs', 'tp') if k in r}) for t, r in samples if 'hs' in r])
    for k, v in s2.items(): w.setdefault(k, {}).update(v)
    return w

def main():
    try:
        import netCDF4  # noqa: im Hauptthread laden
    except Exception as e:
        print('netCDF4 fehlt:', e)
    st = CFG['stations']
    res = {'created': datetime.datetime.utcnow().strftime('%Y-%m-%dT%H:%M:%SZ'), 'from': hkey(T_MIN), 'to': hkey(NOW), 'stations': {}, 'errors': {}}
    # Alle Stationen parallel abrufen, mit fester Zeitgrenze: ein haengender Server darf den Schritt nicht blockieren
    import concurrent.futures as cf, time
    BUDGET = float(os.environ.get('OBS_BUDGET_S', 140))
    def one(k, v):
        t = time.time()
        if v['src'] == 'metar': r = metar([k]).get(k, {})
        elif v['src'] == 'ndbc': r = ndbc(k, v)
        elif v['src'] == 'dwd': r = dwd(v['id'], v.get('z'))
        elif v['src'] == 'cmems': r = cmems(v)
        else: raise RuntimeError('unbekannte Quelle ' + v['src'])
        return r, time.time() - t
    ex = cf.ThreadPoolExecutor(max_workers=8)
    futs = {ex.submit(one, k, v): k for k, v in st.items()}
    done, pending = cf.wait(futs, timeout=BUDGET)
    slow = []
    for f in done:
        k = futs[f]
        try:
            r, dt = f.result(); res['stations'][k] = r
            if dt > 30: slow.append('%s %.0f s' % (k, dt))
            if not r: res['errors'][k] = 'keine gueltigen Werte im Zeitfenster'
        except Exception as e:
            res['errors'][k] = str(e)[:200]
    for f in pending: res['errors'][futs[f]] = 'Zeitlimit %d s ueberschritten' % BUDGET
    if slow: print('langsam:', ', '.join(slow))
    # Bestehende Tagesdatei nicht verlieren: alte Stundenwerte behalten, neue ergaenzen/ueberschreiben
    if os.path.exists(OUT):
        try:
            old = json.load(open(OUT))
            for k, rows in old.get('stations', {}).items():
                merged = dict(rows); merged.update(res['stations'].get(k) or {}); res['stations'][k] = merged
                if merged and k in res['errors'] and not res['stations'].get(k) is None: res['errors'][k] += ' (alte Werte behalten)'
            res['from'] = min(res['from'], old.get('from', res['from']))
        except Exception as e:
            print('alte Tagesdatei nicht lesbar:', e)
    json.dump(res, open(OUT, 'w'), ensure_ascii=False, separators=(',', ':'))
    n = sum(len(x) for x in res['stations'].values())
    print('Messungen: %d Stationsstunden, %d Stationen mit Daten, Fehler: %s' % (n, sum(1 for x in res['stations'].values() if x), res['errors'] or 'keine'))
    print('gespeichert', OUT, os.path.getsize(OUT) // 1024, 'KB')

if __name__ == '__main__':
    main()
    sys.stdout.flush(); os._exit(0)
