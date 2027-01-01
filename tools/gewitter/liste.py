"""Was liegt im offenen Speicher von Open-Meteo (Zeitreihen, data/)?"""
import re, urllib.parse, urllib.request
B = "https://openmeteo.s3.amazonaws.com/?list-type=2&"
def liste(prefix, trenner=True, n=1000):
    o, t = [], None
    while True:
        q = {"prefix": prefix, "max-keys": n}
        if trenner: q["delimiter"] = "/"
        if t: q["continuation-token"] = t
        x = urllib.request.urlopen(B + urllib.parse.urlencode(q), timeout=60).read().decode()
        o += re.findall(r"<CommonPrefixes><Prefix>(.*?)</Prefix>", x) if trenner else []
        o += [f"{k} {s}" for k, s in re.findall(r"<Key>(.*?)</Key>.*?<Size>(\d+)</Size>", x)]
        m = re.search(r"<NextContinuationToken>(.*?)</Next", x)
        if not m: return o
        t = m[1]
print("Wurzel", liste(""))
M = [p for p in liste("data/") if re.search(r"ecmwf_ifs|icon|gfs|arome_france|arpege|ukmo", p)]
print("Modelle", M)
for m in M:
    v = [x.split("/")[-2] for x in liste(m) if x.endswith("/")]
    w = [x for x in v if re.search(r"^cape|^precip|gust|500hPa|^showers|^wind_[uv]_component_10m|^wind_speed_10m|^wind_direction_10m|^static", x)]
    print("\n", m, len(v), w)
    for x in ("cape", "precipitation", "wind_u_component_500hPa", "wind_speed_500hPa", "static"):
        if x in v:
            f = liste(m + x + "/"); print("   ", x, len(f), f[:2], f[-3:])
print("\nspatial-Felder")
for m in ("ecmwf_ifs", "ecmwf_ifs025", "dwd_icon", "dwd_icon_eu", "ncep_gfs013", "ncep_gfs025"):
    try:
        import json
        j = json.load(urllib.request.urlopen(f"https://openmeteo.s3.amazonaws.com/data_spatial/{m}/latest.json", timeout=60))
        print(m, [x for x in j["variables"] if re.search("cape|precip|shower|500hPa|geopot|lifted|cin|visib|weather", x)])
    except Exception as e: print(m, e)
