# Wettervergleich Zürich, Greifensee und Münster

Sammelt täglich die Prognosen mehrerer Anbieter, vergleicht sie mit Messwerten und zeigt alles in `index.html`. Es gibt zwei Seiten:

- **Zürich und Greifensee** (`/`): Messwerte von MeteoSchweiz
- **Münster** (`/muenster/`, leitet auf `/#muenster` weiter): Messwerte vom Deutschen Wetterdienst

## Einrichten

1. Neues Repository auf GitHub anlegen und diese Dateien hochladen, auch den Ordner `.github`. GitHub Pages braucht im Gratiskonto ein öffentliches Repository.
2. **Settings → Pages**: Branch `main`, Ordner `/ (root)`.
3. **Actions → Wetter sammeln → Run workflow** für den ersten Lauf. Er ersetzt die Beispieldaten.
4. Schlüssel nach und nach unter **Settings → Secrets and variables → Actions** eintragen, nie in eine Datei.

MeteoSchweiz, DWD (über Bright Sky), Yr und Open-Meteo (nur nicht kommerziell) laufen ohne Schlüssel. Fehlt ein Schlüssel, wird der Anbieter übersprungen. Ein Schlüssel gilt für alle Orte.

| Anbieter | Anmeldung | Secret | Orte |
|---|---|---|---|
| SRF Meteo | developer.srgssr.ch, Produkt «Freemium» (nur ein Ort pro App) | `SRF_KEY`, `SRF_SECRET` | nur Zürich |
| meteoblue | meteoblue.com, Free Weather API (1 Jahr, nicht kommerziell) | `METEOBLUE_KEY` | alle |
| OpenWeather | openweathermap.org | `OPENWEATHER_KEY` | alle |
| WeatherAPI.com | weatherapi.com | `WEATHERAPI_KEY` | alle |
| Visual Crossing | visualcrossing.com | `VISUALCROSSING_KEY` | alle |

MeteoSchweiz gibt es nur für die Schweiz, DWD nur für Münster.

### Einzelne Wettermodelle (Open-Meteo)

Über Open-Meteo kommen die Rohmodelle der Wetterdienste dazu, jedes als eigener Anbieter. Alle stecken in einer Abfrage pro Ort.

| Modell | Wetterdienst | Orte |
|---|---|---|
| ICON | Deutscher Wetterdienst | alle |
| ICON-CH | MeteoSchweiz | nur Schweiz |
| ECMWF IFS | Europäisches Zentrum für mittelfristige Wettervorhersage | alle |
| GFS | NOAA (USA) | alle |
| UKMO | Met Office (Grossbritannien) | alle |
| ARPEGE/AROME | Météo-France, nur rund 4 Tage | alle |
| Harmonie NL | KNMI (Niederlande), nur rund 2,5 Tage | nur Münster |

### Medien

Die Münster-Seite zeigt, woher Tagesschau, ZDF, Bild und Westfälische Nachrichten ihr Wetter beziehen. Nur für die Tagesschau ist eine Grundlage belegt (ARD-Wetterkompetenzzentrum beim hr, hauptsächlich DWD-Daten). Die Texte stehen in `index.html` unter `MEDIEN`.

## So wird gemessen

- **Abruf:** einmal täglich am frühen Morgen, für alle Anbieter im selben Lauf.
- **Zürich:** Station Zürich/Fluntern (556 m). Die Prognosen werden für genau diesen Punkt abgefragt.
- **Greifensee:** Station Pfäffikon ZH, rund 6 km entfernt und 97 m höher. Die Temperatur wird um 0,6 Grad nach oben korrigiert. Bei Inversion stimmt das nicht genau, und Schauer können örtlich abweichen.
- **Münster:** Prognosen für die Stadtmitte, Messwerte von der DWD-Station Münster/Osnabrück am Flughafen in Greven, rund 20 km nördlich und etwa gleich hoch. Sie ist die einzige aktive Klimastation in der Nähe. Schauer können dort anders ausfallen.
- **Regentag:** ab 1 mm.
- **Vergleichswert:** «Wie beim Abruf» nimmt den letzten Messwert vor dem Abruf als Prognose.
- **Tagesgrenze:** Messwerte gelten ungefähr von 0 bis 24 Uhr UTC, Prognosen nach mitteleuropäischer Zeit. Das verschiebt den Tag um 1 bis 2 Stunden.
- **OpenWeather, Yr und DWD** liefern keine Tageswerte. Sie werden aus 1-, 3- und 6-Stunden-Schritten berechnet. Beim DWD sind es Stundenwerte, Tageshoch und -tief fallen dadurch etwas flacher aus.

Quellen: MeteoSchweiz, Deutscher Wetterdienst (Prognose über Bright Sky), SRF Meteo, meteoblue, MET Norway (Yr), Open-Meteo.com (CC BY 4.0), OpenWeather, WeatherAPI.com, Visual Crossing.
