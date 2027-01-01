"""Prüfdaten für den Gewitterhinweis: Vorhersagen (Open-Meteo, archivierte Läufe) und Gewittermeldungen (METAR-Archiv der Iowa State University).
Läuft nur auf dem Zweig gewitter-pruefung, nicht im Betrieb. Ergebnis: daten.json.gz"""
import csv, datetime as dt, gzip, io, json, sys, time, urllib.error, urllib.parse, urllib.request

A, B = "2025-07-01", "2026-12-30"
ORTE = {"LEPA": (39.45, 2.65), "LEMH": (39.80, 4.33), "LEIB": (38.82, 1.38), "LEBL": (41.20, 2.15), "LEAL": (38.20, -0.45), "LFMN": (43.60, 7.20), "LFTH": (43.00, 6.20), "LFML": (43.30, 5.15),
        "LFKJ": (41.90, 8.70), "LIEE": (39.12, 9.05), "LICJ": (38.25, 13.15), "LICT": (37.90, 12.35), "LIRN": (40.75, 14.20), "LIPZ": (45.35, 12.50), "LDSP": (43.45, 16.30), "LDDU": (42.50, 18.20),
        "LDPL": (44.80, 13.80), "LGKR": (39.60, 20.00), "LGKO": (36.85, 27.05), "LGRP": (36.42, 27.95), "LGIR": (35.45, 25.15), "LGMK": (37.40, 25.25), "LMML": (35.80, 14.50), "LGAV": (37.90, 24.10),
        "GCTS": (27.98, -16.60), "GCLP": (27.90, -15.32), "GCRR": (28.90, -13.60), "GCLA": (28.62, -17.72), "EDHK": (54.45, 10.25), "EHKD": (52.95, 4.65), "EKRN": (55.05, 14.65), "ESSV": (57.70, 18.20), "EGJJ": (49.15, -2.25)}
MODELLE = ("ecmwf_ifs", "icon_seamless", "gfs_seamless", "meteofrance_seamless")
VAR = "wind_speed_10m,wind_direction_10m,wind_gusts_10m,precipitation,cape,wind_speed_500hPa,wind_direction_500hPa,temperature_500hPa"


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


def felder():
    """Liefern die Modelle der App die Zusatzfelder im laufenden Betrieb?"""
    print("== Felder im Betrieb (Werte ungleich leer von 48)")
    for m in ("ecmwf_ifs", "ecmwf_ifs025", "dwd_icon_seamless", "ncep_gfs_seamless", "meteofrance_seamless", "ukmo_seamless", "ecmwf_aifs025_single", "knmi_seamless", "italia_meteo_arpae_icon_2i", "cmc_gem_seamless"):
        la, lo = (54.5, 7.5) if m == "knmi_seamless" else (38.2, 13.6)
        q = dict(latitude=la, longitude=lo, hourly="cape,precipitation,wind_speed_500hPa,wind_direction_500hPa,temperature_500hPa", models=m, forecast_days=2, wind_speed_unit="kn", cell_selection="sea")
        try:
            h = hole("https://api.open-meteo.com/v1/forecast?" + urllib.parse.urlencode(q))["hourly"]
            print(f"{m:28s}", {k: sum(x is not None for x in v) for k, v in h.items() if k != "time"}, flush=True)
        except Exception as e:
            print(f"{m:28s} FEHLER {e}", flush=True)
        time.sleep(1)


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


def main():
    felder()
    aus = {"von": A, "bis": B, "orte": {}}
    for st, (la, lo) in ORTE.items():
        try:
            e = {"mess": metar(st), "mod": {}}
        except Exception as x:
            print(st, "METAR", x, flush=True); continue
        for m in MODELLE:
            q = dict(latitude=la, longitude=lo, start_date=A, end_date=B, hourly=VAR, models=m, wind_speed_unit="kn", cell_selection="sea")
            try:
                h = hole("https://historical-forecast-api.open-meteo.com/v1/forecast?" + urllib.parse.urlencode(q))["hourly"]
                aus.setdefault("zeit", h["time"]); e["mod"][m] = {k: v for k, v in h.items() if k != "time"}
            except Exception as x:
                print(st, m, x, flush=True)
            time.sleep(4)
        aus["orte"][st] = e
        print(st, "Stunden mit Meldung", len(e["mess"]), "Gewitter", sum(v[0] == 2 for v in e["mess"].values()), {m: sum(x is not None for x in f["cape"]) for m, f in e["mod"].items()}, flush=True)
        time.sleep(2)
    with gzip.open("daten.json.gz", "wt") as f:
        json.dump(aus, f, separators=(",", ":"))


main()
