# Seewetter – Revierbericht aus mehreren Quellen

**Kein Ersatz für amtliche Seewetterberichte und Warnungen.** Die Verantwortung für die Törnplanung liegt beim Schiffsführer.

Web-App für Segler: Wind, Böen und Seegang für 26 Reviere mit rund 200 Teilgebieten aus bis zu zehn Wettermodellen, dazu Großwetterlage, Unsicherheitsband, Sicherheitsstufe und Hinweise (Starkwind, Sturm, Küste, Düsen).

Öffnen: https://bifrost1981.github.io/seewetter/ – am iPhone „Teilen → Zum Home-Bildschirm“. Ohne Netz startet die App weiter und zeigt den zuletzt geladenen Bericht. Für langsame Verbindungen gibt es unter Einstellungen einen Datensparmodus (48 h, ohne Ensemble und Strömung).

Jedes Teilgebiet zeigt, wo vorhanden, die jüngste Messung einer Boje, eines Feuerschiffs oder einer Küsten- bzw. Flughafenstation im Umkreis von 35 km (höchstens 6 h alt). Die Messwerte holt der Workflow (jeder Lauf stößt nach 30 min Wartezeit in der Umgebung `takt` den nächsten an, weil GitHub geplante Läufe oft auslässt; stündlicher Zeitplan als Reserve) `.github/workflows/messwerte.yml` mit `tools/messwerte.py` und legt sie als `messwerte.json` auf den Zweig `daten` (ohne Verlauf, wird jedes Mal überschrieben).

Die Wellenperiode im Bericht ist die Peakperiode aus ECMWF WAM – dieselbe Größe, die Bojen messen. Im Winter (9.–16.12.2026, 15 Bojen) lag sie im Mittel 1,2 s neben der Messung; die bis Version 2.6 gezeigte mittlere Dünungsperiode lag 2,1 s daneben und war meist zu kurz. Die Dünung bekommt eine eigene Periode nur, wenn die Peakperiode zur Windsee gehört.

Seit Version 2.8 nennt jedes Teilgebiet angekündigte Winddrehungen (der Konsens dreht innerhalb von 6 h um mindestens 45° bei mindestens 10 kn), z. B. „Winddrehung SW → NW (rechtsdrehend) gegen So 20.12. 15 Uhr ± 2 h“. Geprüft an den Stationen auf See (Nov./Dez. 2026): 81 % der angekündigten Drehungen traten bei 3–48 h Vorlauf ein, 74 % bei 2–4 Tagen, im Mittel auf 2 h genau; rund die Hälfte aller Drehungen war nicht angekündigt. Fronten (Drehung plus Drucktrog) trafen nur in etwa jedem zweiten Fall zu und werden deshalb nicht angezeigt.

Geprüft in zwei Prüfwochen (November/Dezember 2026) und einer laufenden Winterbeobachtung gegen Bojen, Feuerschiffe, Küsten- und Flughafenstationen. Auf offener See liegt der Konsens im Mittel 2,3–3,0 kn neben der Messung.

## Daten und Lizenzen

- Wetter-, Wellen-, Strömungs- und Ensembledaten: [Open-Meteo.com](https://open-meteo.com/) (CC BY 4.0) mit Modellen von ECMWF, DWD, NOAA, Météo-France, Met Office, KNMI, DMI, MET Norway, ItaliaMeteo und ECCC. Nur nicht-kommerzielle Nutzung im Rahmen der freien Open-Meteo-Kontingente.
- Küstenlinien: Natural Earth (gemeinfrei), über world-atlas (jsDelivr).
- Kartenauswahl: Leaflet (BSD-2), Esri World Ocean Base, OpenSeaMap (CC BY-SA).
- Messwerte: NOAA National Data Buoy Center, Deutscher Wetterdienst (Open Data), Copernicus Marine In Situ TAC, METAR über aviationweather.gov (NOAA).
