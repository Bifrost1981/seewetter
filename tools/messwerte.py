#!/usr/bin/env python3
"""Seewetter: jüngste Messwerte von Bojen, Feuerschiffen, Küsten- und Flughafenstationen für die App.

Holt die letzten 12 Stunden mit obs.py (NOAA NDBC, DWD, Copernicus Marine, METAR) und schreibt je Station
den jüngsten Wert plus kurzen Verlauf in eine kleine JSON-Datei. Wind in kn, auf 10 m Höhe umgerechnet.
Aufruf: python3 messwerte.py [ausgabe.json]
"""
import json, os, subprocess, sys, datetime, tempfile

HERE = os.path.dirname(os.path.abspath(__file__))
OUT = sys.argv[1] if len(sys.argv) > 1 else 'messwerte.json'
ART = {'A': 'Boje/Plattform', 'B': 'Küstenstation', 'C': 'Landstation'}

tmp = os.path.join(tempfile.mkdtemp(), 'obs.json')
subprocess.run([sys.executable, os.path.join(HERE, 'obs.py'), tmp, '12'], check=False)
obs = json.load(open(tmp))
stations = json.load(open(os.path.join(HERE, 'config.json')))['stations']

out = {'stand': datetime.datetime.utcnow().strftime('%Y-%m-%dT%H:%M:%SZ'),
       'hinweis': 'Wind in kn auf 10 m umgerechnet, Seegang in m. Klasse A = offene See, B = Küste, C = an Land (meist weniger Wind als auf See).',
       'stationen': []}
for sid, meta in stations.items():
    rows = obs.get('stations', {}).get(sid) or {}
    hours = sorted(h for h, v in rows.items() if v.get('ws') is not None or v.get('hs') is not None)
    if not hours: continue
    last = hours[-1]; v = rows[last]
    rnd = lambda x, n=1: None if x is None else round(float(x), n)
    out['stationen'].append({
        'id': sid,
        'name': meta.get('name') or ('Flughafen ' + sid if meta.get('src') == 'metar' else sid),
        'lat': meta['lat'], 'lon': meta['lon'], 'klasse': meta.get('cls', '?'), 'art': ART.get(meta.get('cls'), ''),
        'zeit': last + ':00Z',
        'ws': rnd(v.get('ws')), 'wd': rnd(v.get('wd'), 0), 'wg': rnd(v.get('wg')), 'hs': rnd(v.get('hs'), 2), 'tp': rnd(v.get('tp')),
        'verlauf': [[h[11:13], rnd(rows[h].get('ws'))] for h in hours[-6:]],
    })
json.dump(out, open(OUT, 'w'), ensure_ascii=False, separators=(',', ':'))
print('Messwerte:', len(out['stationen']), 'Stationen ->', OUT, os.path.getsize(OUT) // 1024, 'kB')
