# Wettervergleich Zürich und Greifensee

Sammelt täglich die Prognosen von acht Anbietern, vergleicht sie mit Messwerten von MeteoSchweiz und zeigt alles in `index.html`.

## Einrichten

1. Neues Repository auf GitHub anlegen und diese Dateien hochladen, auch den Ordner `.github`. GitHub Pages braucht im Gratiskonto ein öffentliches Repository.
2. **Settings → Pages**: Branch `main`, Ordner `/ (root)`.
3. **Actions → Wetter sammeln → Run workflow** für den ersten Lauf. Er ersetzt die Beispieldaten.
4. Schlüssel nach und nach unter **Settings → Secrets and variables → Actions** eintragen, nie in eine Datei.

MeteoSchweiz und Yr laufen ohne Schlüssel. Fehlt ein Schlüssel, wird der Anbieter übersprungen.

| Anbieter | Anmeldung | Secret |
|---|---|---|
| SRF Meteo | developer.srgssr.ch, Produkt «Freemium» (nur ein Ort pro App, darum nur Zürich) | `SRF_KEY`, `SRF_SECRET` |
| meteoblue | meteoblue.com, Free Weather API (1 Jahr, nicht kommerziell) | `METEOBLUE_KEY` |
| wetter.com | wetter.com/api (Meteonomiqs) | `WETTERCOM_KEY` |
| OpenWeather | openweathermap.org | `OPENWEATHER_KEY` |
| WeatherAPI.com | weatherapi.com | `WEATHERAPI_KEY` |
| Visual Crossing | visualcrossing.com | `VISUALCROSSING_KEY` |

## So wird gemessen

- **Abruf:** einmal täglich am frühen Morgen, für alle Anbieter im selben Lauf.
- **Zürich:** Station Zürich/Fluntern (556 m). Die Prognosen werden für genau diesen Punkt abgefragt.
- **Greifensee:** Station Pfäffikon ZH, rund 6 km entfernt und 97 m höher. Die Temperatur wird um 0,6 Grad nach oben korrigiert. Bei Inversion stimmt das nicht genau, und Schauer können örtlich abweichen.
- **Regentag:** ab 1 mm.
- **Vergleichswert:** «Wie beim Abruf» nimmt den letzten Messwert vor dem Abruf als Prognose.
- **Tagesgrenze:** Messwerte gelten von 0 bis 24 Uhr UTC, Prognosen nach Schweizer Zeit. Das verschiebt den Tag um 1 bis 2 Stunden.
- **OpenWeather und Yr** liefern keine Tageswerte. Sie werden aus 1-, 3- und 6-Stunden-Schritten berechnet.

Quellen: MeteoSchweiz, SRF Meteo, meteoblue, MET Norway (Yr), wetter.com, OpenWeather, WeatherAPI.com, Visual Crossing.
