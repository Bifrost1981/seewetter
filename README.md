# Seewetter – Revierbericht aus mehreren Quellen

**Kein Ersatz für amtliche Seewetterberichte und Warnungen.** Die Verantwortung für die Törnplanung liegt beim Schiffsführer.

Web-App für Segler: Wind, Böen und Seegang für 26 Reviere mit rund 200 Teilgebieten aus bis zu zehn Wettermodellen, dazu Großwetterlage, Unsicherheitsband, Sicherheitsstufe und Hinweise (Starkwind, Sturm, Küste, Düsen).

Öffnen: https://bifrost1981.github.io/seewetter/ – am iPhone „Teilen → Zum Home-Bildschirm“. Ohne Netz startet die App weiter und zeigt den zuletzt geladenen Bericht. Für langsame Verbindungen gibt es unter Einstellungen einen Datensparmodus (48 h, ohne Ensemble und Strömung).

Jedes Teilgebiet zeigt, wo vorhanden, die jüngste Messung einer Boje, eines Feuerschiffs oder einer Küsten- bzw. Flughafenstation im Umkreis von 35 km (höchstens 6 h alt). Die Messwerte holt der Workflow (jeder Lauf stößt nach 30 min Wartezeit in der Umgebung `takt` den nächsten an, weil GitHub geplante Läufe oft auslässt; stündlicher Zeitplan als Reserve) `.github/workflows/messwerte.yml` mit `tools/messwerte.py` und legt sie als `messwerte.json` auf den Zweig `daten` (ohne Verlauf, wird jedes Mal überschrieben).

Die Wellenperiode im Bericht ist die Peakperiode aus ECMWF WAM – dieselbe Größe, die Bojen messen. Im Winter (9.–16.12.2026, 15 Bojen) lag sie im Mittel 1,2 s neben der Messung; die bis Version 2.6 gezeigte mittlere Dünungsperiode lag 2,1 s daneben und war meist zu kurz. Die Dünung bekommt eine eigene Periode nur, wenn die Peakperiode zur Windsee gehört.

Seit Version 2.8 nennt jedes Teilgebiet angekündigte Winddrehungen (der Konsens dreht innerhalb von 6 h um mindestens 45° bei mindestens 10 kn), z. B. „Winddrehung SW → NW (rechtsdrehend) gegen So 20.12. 15 Uhr ± 2 h“. Geprüft an den Stationen auf See (Nov./Dez. 2026): 81 % der angekündigten Drehungen traten bei 3–48 h Vorlauf ein, 74 % bei 2–4 Tagen, im Mittel auf 2 h genau; rund die Hälfte aller Drehungen war nicht angekündigt. Fronten (Drehung plus Drucktrog) trafen nur in etwa jedem zweiten Fall zu und werden deshalb nicht angezeigt.

Geprüft in zwei Prüfwochen (November/Dezember 2026) und einer laufenden Winterbeobachtung gegen Bojen, Feuerschiffe, Küsten- und Flughafenstationen. Auf offener See liegt der Konsens im Mittel 2,3–3,0 kn neben der Messung.

## Aufbau des Berichts (seit Version 3.0)

1. **Hinweiskasten** für die nächsten 48 h, einheitlich benannt („Sturm (ab Bft 8) erwartet“, „… möglich“, „Starkwind (Bft 6–7) erwartet“ …), nach Wichtigkeit sortiert und nach Zeitraum gegliedert.
2. **Großwetterlage** mit Karte (Isobaren, Hoch/Tief, Windfiedern).
3. **Überblick Revier**: je Zeitraum eine Wind- und eine Seegangszeile.
4. **Teilgebiete im Vergleich** (Tabelle) und **Teilgebiete** als Kurzzeilen mit Vorhersage, wichtigstem Hinweis und jüngstem Messwert; Antippen klappt die Einzelheiten auf.
5. **Offizielle Seewetterberichte** des Reviers.
6. Revierwissen, verwendete Modelle und Erläuterungen stehen in einem eigenen Blatt (Knopf am Seitenende).

„Vorhersage sicher / recht sicher / unsicher“ beschreibt die Einigkeit der Modelle, keine Gefahrenstufe.

Schonung des Abruflimits von Open-Meteo: Ein vollständiger Bericht jünger als 3 Minuten wird nicht neu geholt, das Druckfeld der Großwetterlage höchstens einmal je Stunde, eine gescheiterte Quelle genau einmal erneut. Scheitert der Abruf, sagt die App warum (kein Netz, Abruflimit, Dienst nicht erreichbar) und zeigt den gespeicherten Bericht mit seinem Alter.

## Gewitterhinweis in zwei Stufen (seit Version 3.1)

- **Gewitter möglich (⚡):** CAPE ab 300 J/kg (Median) und bei mindestens einem Viertel der Modelle Regen ab 0,1 mm/h innerhalb von ± 3 h. Südlich von 24° N bleibt es bei 800 J/kg, dort ist die Regel nicht geprüft.
- **Gewitter mit starken Böen möglich (⚡⚡):** zusätzlich mindestens 35 kn Windunterschied zwischen Boden und 500 hPa (gut 5 km Höhe), aus ICON und GFS. Fehlt der Höhenwind, bleibt es bei der ersten Stufe.
- Gerechnet wird mit ECMWF, ICON und Météo-France, weil nur diese drei geprüft sind.

Geprüft an 33 Küstenflughäfen (Mittelmeer, Kanaren, Nord- und Ostsee, Kanal), Mai 2025 bis Dezember 2026, je Ort und Tag, 1323 Gewittertage:

| Regel | Tage mit Hinweis | angekündigte Gewittertage | Hinweis traf zu |
|---|---|---|---|
| bis 3.0: CAPE ab 800 | 3372 | 45 % | 18 % |
| ab 3.1: CAPE ab 300 und Regen | 3001 | 78 % | 34 % |

An Tagen mit ⚡⚡ wurden in 7,6 % der Fälle Gewitterböen ab 30 kn gemessen, mit ⚡ in 2,8 %. Die Schwellen wurden bis Juni 2026 festgelegt, die Gegenprobe ab Juli 2026 zeigt dasselbe Bild (85 % angekündigt, 35 % zugetroffen; 7,7 gegen 3,1 %). Hohe CAPE-Werte allein sagten starke Böen kaum besser voraus.

Grenzen: Die Prüfung nutzt die jeweils jüngsten Vorhersagestunden, für mehrere Tage im Voraus ist die Güte geringer. Ein Flughafen meldet nur, was er selbst sieht; manches Gewitter in der Nähe fehlt. In der Nordsee, Ostsee und im Kanal war nur etwa jeder fünfte Hinweis richtig. Starke Gewitterböen sind selten (179 Fälle), rund ein Drittel der angekündigten kam bei ⚡. Skripte: `tools/gewitter/`.

## Kaltlufttropfen und Kreuzsee (seit Version 3.2)

**Kaltlufttropfen** (K auf der Karte, Hinweis ab 500 km Abstand): abgeschlossenes Tief in 500 hPa (auf einem Ring von 400 bis 700 km überall mindestens 20 m höher), Kern mindestens 1,5 K kälter als auf dem 700-km-Ring, Bodendruck im Kern weniger als 6 hPa unter dem Ring. Grundlage ist ECMWF 0,25° auf dem Gitter des Druckfelds (3 bis 4° Abstand), im selben Abruf.

Geprüft mit 20 Monaten (Mai 2025 bis Dezember 2026) an 33 Küstenflughäfen auf dem 4°-Gitter:

- Lag ein Kaltlufttropfen näher als 500 km (886 Tage), gab es an 17 % der Tage Gewitter; nach Ort und Monat zu erwarten waren 7 %. Bis Juni 2026 Faktor 2,6, in der Gegenprobe ab Juli 2026 Faktor 2,0.
- Häufigere starke Böen (ab 30 kn) waren in der Nähe von Kaltlufttropfen nicht nachweisbar.
- Gegenüber einem 1°-Gitter findet das grobe Gitter 71 % der Kaltlufttropfen. Nur 8 von 1419 gefundenen Höhentiefs hatten dort keine Entsprechung.
- Geprüft sind kurzfristige Vorhersagen; bei mehreren Tagen Vorlauf ist die Lage unsicherer.

**Kreuzsee**: Windsee und Dünung laufen mindestens 40° auseinander, die kleinere hat mindestens 60 % der Höhe der größeren, zusammen mindestens 2 m (Météo-France, sonst EWAM). Im Vergleichszeitraum traf das im westlichen Mittelmeer an 2 bis 7 % der Tage zu, in der Biskaya an 16 %, vor Irland an 29 %. Die Schwellen sind nach der Fachliteratur gesetzt (Zhang und Li 2017, Toffoli u. a. 2005), nicht an Unfällen oder Messungen geprüft. Météo-France und EWAM sehen Kreuzsee oft nicht am selben Tag.

## Testlauf vor jeder Veröffentlichung

```
pip install playwright && playwright install chromium
python3 tests/pruefen.py            # alle 26 Reviere mit Kunstdaten, dazu die Abläufe (Limit, ohne Netz, Sparmodus …)
python3 tests/pruefen.py --bilder   # zusätzlich Bildschirmfotos nach tests/out/
```

Der Test erzeugt die Wetterdaten selbst und ruft Open-Meteo nicht auf. Er prüft die Darstellung, nicht die Vorhersagegüte.

## Daten und Lizenzen

- Wetter-, Wellen-, Strömungs- und Ensembledaten: [Open-Meteo.com](https://open-meteo.com/) (CC BY 4.0) mit Modellen von ECMWF, DWD, NOAA, Météo-France, Met Office, KNMI, DMI, MET Norway, ItaliaMeteo und ECCC. Nur nicht-kommerzielle Nutzung im Rahmen der freien Open-Meteo-Kontingente.
- Küstenlinien: Natural Earth (gemeinfrei), über world-atlas (jsDelivr).
- Kartenauswahl: Leaflet (BSD-2), Esri World Ocean Base, OpenSeaMap (CC BY-SA).
- Messwerte: NOAA National Data Buoy Center, Deutscher Wetterdienst (Open Data), Copernicus Marine In Situ TAC, METAR über aviationweather.gov (NOAA).
