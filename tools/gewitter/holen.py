"""Prüfdaten für den Gewitterhinweis: Vorhersagen (offener Speicher von Open-Meteo, Zeitreihen) und Gewittermeldungen (METAR-Archiv der Iowa State University).
Läuft nur auf dem Zweig gewitter-pruefung, nicht im Betrieb. Ergebnis: daten.json.gz"""
import csv, datetime as dt, gzip, io, json, sys, time, urllib.error, urllib.parse, urllib.request

A, B = "2025-05-01", "2026-12-30"
ORTE = {"LEPA": (39.45, 2.65), "LEMH": (39.80, 4.33), "LEIB": (38.82, 1.38), "LEBL": (41.20, 2.15), "LEAL": (38.20, -0.45), "LFMN": (43.60, 7.20), "LFTH": (43.00, 6.20), "LFML": (43.30, 5.15),
        "LFKJ": (41.90, 8.70), "LIEE": (39.12, 9.05), "LICJ": (38.25, 13.15), "LICT": (37.90, 12.35), "LIRN": (40.75, 14.20), "LIPZ": (45.35, 12.50), "LDSP": (43.45, 16.30), "LDDU": (42.50, 18.20),
        "LDPL": (44.80, 13.80), "LGKR": (39.60, 20.00), "LGKO": (36.85, 27.05), "LGRP": (36.42, 27.95), "LGIR": (35.45, 25.15), "LGMK": (37.40, 25.25), "LMML": (35.80, 14.50), "LGAV": (37.90, 24.10),
        "GCTS": (27.98, -16.60), "GCLP": (27.90, -15.32), "GCRR": (28.90, -13.60), "GCLA": (28.62, -17.72), "EDHK": (54.45, 10.25), "EHKD": (52.95, 4.65), "EKRN": (55.05, 14.65), "ESSV": (57.70, 18.20), "EGJJ": (49.15, -2.25)}
import concurrent.futures as cf
import threading
import fsspec
import numpy as np
from omfiles import OmFileReader

S3 = "s3://openmeteo/data/"
# Gitter: Breite0, Laenge0, Schritt
DY13 = 0.11714935
GITTER = {"dwd_icon_eu": (29.5, -23.5, .0625, .0625), "ecmwf_ifs025": (-90, -180, .25, .25), "ncep_gfs013": (-DY13 * 1535 / 2, -180, DY13, 360 / 3072), "ncep_gfs025": (-90, -180, .25, .25),
          "meteofrance_arpege_europe": (20, -32, .1, .1), "dwd_icon": (-90, -180, .125, .125)}
FELDER = {"dwd_icon_eu": ["cape", "precipitation", "wind_gusts_10m", "wind_u_component_500hPa", "wind_v_component_500hPa", "wind_u_component_10m", "wind_v_component_10m"],
          "ecmwf_ifs025": ["cape", "precipitation", "wind_u_component_500hPa", "wind_v_component_500hPa"], "ncep_gfs013": ["cape", "precipitation"], "ncep_gfs025": ["wind_u_component_500hPa", "wind_v_component_500hPa"],
          "meteofrance_arpege_europe": ["cape", "precipitation"], "dwd_icon": ["cape", "precipitation"]}
fs = fsspec.filesystem("s3", anon=True, default_block_size=65536, default_cache_type="none")


def hole(url, text=False):
    for v in range(7):
        try:
            with urllib.request.urlopen(urllib.request.Request(url, headers={"User-Agent": "seewetter-pruefung"}), timeout=180) as f:
                r = f.read()
                return r.decode("utf-8", "replace") if text else json.loads(r)
        except urllib.error.HTTPError as e:
            t = e.read().decode("utf-8", "replace")[:200]
            if e.code == 429:
                w = 65 if "inute" in t else 900
                print("  Limit, warte", w, t[:80], flush=True); time.sleep(w); continue
            raise RuntimeError(f"{e.code} {t}")
        except (urllib.error.URLError, TimeoutError, ConnectionError) as e:
            print("  Netz", type(e).__name__, flush=True); time.sleep(20)
    raise RuntimeError("aufgegeben")



def metar(st):
    a, b = dt.date.fromisoformat(A), dt.date.fromisoformat(B) + dt.timedelta(days=1)
    q = [("station", st), ("data", "wxcodes"), ("data", "gust"), ("data", "sknt"), ("year1", a.year), ("month1", a.month), ("day1", a.day), ("year2", b.year), ("month2", b.month), ("day2", b.day),
         ("tz", "Etc/UTC"), ("format", "onlycomma"), ("missing", "empty"), ("trace", "empty"), ("latlon", "no"), ("report_type", 3), ("report_type", 4)]
    o = {}
    for z in csv.DictReader(io.StringIO(hole("https://mesonet.agron.iastate.edu/cgi-bin/request/asos.py?" + urllib.parse.urlencode(q), True))):
        t = z["valid"][:13].replace(" ", "T") + ":00"; e = o.setdefault(t, [0, None, 0])
        w = z.get("wxcodes") or ""
        e[0] = max(e[0], 2 if "TS" in w and "VCTS" not in w else 1 if "VCTS" in w else 0)
        for k in ("gust", "sknt"):
            if z.get(k):
                e[1] = max(e[1] or 0, float(z[k]))
        e[2] += 1
    return o


def modell(m, orte):
    meta = json.load(urllib.request.urlopen(f"https://openmeteo.s3.amazonaws.com/data/{m}/static/meta.json", timeout=60))
    L, dt_s = meta["chunk_time_length"], meta["temporal_resolution_seconds"]
    la0, lo0, dy, dx = GITTER[m]
    a, b = (dt.datetime.fromisoformat(x).replace(tzinfo=dt.timezone.utc).timestamp() for x in (A, B + "T23:00"))
    n = int((b - a) // 3600) + 1
    c0, c1 = int(a // (L * dt_s)), int(b // (L * dt_s))
    aus = {st: {v: np.full(n, np.nan, np.float32) for v in FELDER[m]} for st in orte}
    form, fehlt, sperre = set(), [], threading.Lock()

    def eine(v, c):
        p = f"{S3}{m}/{v}/chunk_{c}.om"
        for versuch in range(4):
            try:
                r = OmFileReader.from_fsspec(fs, p); sh = r.shape
                with sperre: form.add(tuple(sh[:-1]))
                for st, (la, lo) in orte.items():
                    y, x = round((la - la0) / dy), round((lo - lo0) / dx)
                    if len(sh) == 3: d = r[y:y + 1, x:x + 1, 0:sh[2]]
                    else: d = r[y * NX[m] + x:y * NX[m] + x + 1, 0:sh[1]]
                    d = np.asarray(d, np.float32).ravel()
                    for i, w in enumerate(d):
                        t = (c * L + i) * dt_s - a
                        if 0 <= t < n * 3600 and t % 3600 == 0: aus[st][v][int(t // 3600)] = w
                return
            except FileNotFoundError:
                with sperre: fehlt.append((v, c))
                return
            except Exception as e:
                if versuch == 3:
                    with sperre: fehlt.append((v, c, type(e).__name__, str(e)[:80]))
                time.sleep(2)
    t0 = time.time()
    with cf.ThreadPoolExecutor(24) as ex: list(ex.map(lambda q: eine(*q), [(v, c) for v in FELDER[m] for c in range(c0, c1 + 1)]))
    print(m, "Teil", L, "x", dt_s, "s, Form", form, f"{time.time() - t0:.0f} s, fehlend", len(fehlt), fehlt[:4], flush=True)
    return aus


NX = {"dwd_icon_eu": 1377, "ecmwf_ifs025": 1440, "ncep_gfs013": 3072, "ncep_gfs025": 1440, "meteofrance_arpege_europe": 741, "dwd_icon": 2879}


def main():
    aus = {"von": A, "bis": B, "orte": {st: {"mod": {}} for st in ORTE}}
    for m in GITTER:
        eu = {st: p for st, p in ORTE.items() if not st.startswith("GC")}
        o = eu if m in ("dwd_icon_eu", "meteofrance_arpege_europe") else {st: p for st, p in ORTE.items() if st.startswith("GC")} if m == "dwd_icon" else ORTE
        for st, f in modell(m, o).items():
            aus["orte"][st]["mod"][m] = {v: [None if x != x else round(float(x), 2) for x in w] for v, w in f.items()}
    for st in ORTE:
        try: aus["orte"][st]["mess"] = metar(st)
        except Exception as x: print(st, "METAR", x, flush=True); continue
        q = aus["orte"][st]
        print(st, "Stunden", len(q["mess"]), "Gewitter", sum(v[0] == 2 for v in q["mess"].values()), {m: (sum(x is not None for x in f["cape"]), max((x for x in f["cape"] if x is not None), default=None)) for m, f in q["mod"].items() if "cape" in f}, flush=True)
        time.sleep(1)
    with gzip.open("daten.json.gz", "wt") as f: json.dump(aus, f, separators=(",", ":"))


main()
